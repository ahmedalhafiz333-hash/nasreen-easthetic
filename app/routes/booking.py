import json
import secrets
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import AvailabilitySlot, Booking, ClinicSettings, PricingItem
from app.routes import save_upload
from app.routes.patient import current_patient, normalize_phone

booking_bp = Blueprint("booking", __name__)
@booking_bp.route("/book", methods=["GET", "POST"])
def book():
    patient = current_patient()
    if not patient:
        return redirect(url_for("patient.login", next=url_for("booking.book")))
    if request.method == "POST":
        required = ["visit_type", "slot_id", "preferred_date"]
        if any(not request.form.get(key, "").strip() for key in required):
            flash("يرجى استكمال البيانات المطلوبة قبل إرسال الحجز.", "error")
            return redirect(url_for("booking.book"))
        selected_ids = request.form.getlist("price_item_ids")
        if not selected_ids or len(selected_ids) > 100:
            flash("اختاري خدمة واحدة على الأقل من القائمة.", "error")
            return redirect(url_for("booking.book"))
        try:
            item_ids = [int(value) for value in selected_ids]
        except ValueError:
            item_ids = []
        if not item_ids or len(set(item_ids)) != len(item_ids):
            flash("اختاري خدمات صالحة من القائمة.", "error")
            return redirect(url_for("booking.book"))
        catalog_items = PricingItem.query.filter(
            PricingItem.id.in_(item_ids),
            PricingItem.active.is_(True),
        ).all()
        item_by_id = {item.id: item for item in catalog_items}
        if len(item_by_id) != len(item_ids) or any(item.price is None for item in catalog_items):
            flash("تغيرت قائمة الأسعار. حدّثي الصفحة واختاري الخدمات من جديد.", "error")
            return redirect(url_for("booking.book"))
        selected_items = [item_by_id[item_id] for item_id in item_ids]
        total_price = sum((item.price for item in selected_items), Decimal("0.00"))
        price_snapshot = [
            {
                "id": item.id,
                "name": item.name,
                "type": item.item_type,
                "price": format(item.price, ".2f"),
                "currency": "SAR",
            }
            for item in selected_items
        ]
        try:
            slot_id = int(request.form["slot_id"])
        except ValueError:
            slot_id = 0
        slot = AvailabilitySlot.query.filter_by(id=slot_id, is_open=True).first()
        try:
            requested_date = date.fromisoformat(request.form["preferred_date"])
        except ValueError:
            requested_date = None
        if not slot or slot.slot_date < date.today() or slot.slot_date != requested_date:
            flash("هذا الموعد لم يعد متاحاً. حدّثي قائمة الأوقات واختاري موعداً آخر.", "error")
            return redirect(url_for("booking.book"))
        if request.form["visit_type"] not in {"حضورية في العيادة", "استشارة عن بُعد"}:
            flash("اختاري نوع زيارة متاحاً من القائمة.", "error")
            return redirect(url_for("booking.book"))
        if request.form.get("consent") != "on":
            flash("يرجى الموافقة على استخدام البيانات لإرسال طلب الحجز.", "error")
            return redirect(url_for("booking.book"))
        try:
            attachment = save_upload(request.files.get("attachment"), {"jpg", "jpeg", "png", "webp"}, private=True)
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("booking.book"))
        booking = Booking(
            reference=f"NA-{secrets.token_hex(5).upper()}",
            patient_name=patient.full_name,
            phone=patient.phone,
            age=patient.age,
            gender=patient.gender,
            visit_type=request.form["visit_type"],
            service=(
                selected_items[0].name
                if len(selected_items) == 1
                else f"{selected_items[0].name} +{len(selected_items) - 1}"
            )[:120],
            price_items_json=json.dumps(price_snapshot, ensure_ascii=False),
            total_price=total_price,
            preferred_date=slot.slot_date.isoformat(),
            preferred_time=f"{slot.start_time} – {slot.end_time}",
            allergies=request.form.get("allergies", "").strip()[:500],
            previous_treatment=request.form.get("previous_treatment", "").strip()[:500],
            case_description=request.form.get("case_description", "").strip()[:4000],
            attachment=attachment or "",
            patient_id=patient.id,
            slot_id=slot.id,
        )
        reserved = AvailabilitySlot.query.filter_by(id=slot.id, is_open=True).update(
            {AvailabilitySlot.is_open: False},
            synchronize_session=False,
        )
        if reserved != 1:
            db.session.rollback()
            if attachment:
                try:
                    (Path(current_app.config["PRIVATE_UPLOAD_FOLDER"]) / attachment).unlink(missing_ok=True)
                except OSError:
                    current_app.logger.exception("Failed to remove a private attachment for a rejected booking")
            flash("تم حجز هذا الوقت للتو. اختاري موعداً آخر.", "error")
            return redirect(url_for("booking.book"))
        db.session.add(booking)
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            if attachment:
                try:
                    (Path(current_app.config["PRIVATE_UPLOAD_FOLDER"]) / attachment).unlink(missing_ok=True)
                except OSError:
                    current_app.logger.exception("Failed to remove an orphaned private appointment attachment")
            current_app.logger.exception("Failed to persist a patient appointment")
            flash("تعذر حفظ الحجز الآن. حدّثي المواعيد وحاولي مرة أخرى.", "error")
            return redirect(url_for("booking.book"))
        return redirect(url_for("booking.booking_success", reference=booking.reference))
    pricing_items = PricingItem.query.filter_by(active=True).order_by(
        PricingItem.item_type, PricingItem.name
    ).all()
    return render_template(
        "book.html",
        pricing_items=pricing_items,
        clinic=ClinicSettings.query.first(),
        patient=patient,
    )


@booking_bp.get("/booking/success/<reference>")
def booking_success(reference):
    patient = current_patient()
    if not patient:
        return redirect(url_for("patient.login", next=request.path))
    booking = Booking.query.filter_by(reference=reference, patient_id=patient.id).first_or_404()
    return render_template("booking_success.html", booking=booking, clinic=ClinicSettings.query.first())


@booking_bp.get("/api/availability")
def available_slots():
    requested_date = request.args.get("date", "")
    try:
        slot_date = date.fromisoformat(requested_date)
    except ValueError:
        return {"slots": []}, 400
    slots = AvailabilitySlot.query.filter_by(slot_date=slot_date, is_open=True).order_by(AvailabilitySlot.start_time).all()
    return {
        "slots": [
            {"id": slot.id, "label": f"{slot.start_time} – {slot.end_time}"}
            for slot in slots
        ]
    }


@booking_bp.route("/track", methods=["GET", "POST"])
def track():
    booking = None
    if request.method == "POST":
        reference = re.sub(r"\s+", "", request.form.get("reference", "")).upper().lstrip("#")
        phone = normalize_phone(request.form.get("phone"))
        phone_candidates = {phone}
        if phone.startswith("+966") and len(phone) == 13:
            local = "0" + phone[-9:]
            phone_candidates.update({phone[1:], local, phone})
        elif phone.startswith("966") and len(phone) == 12:
            phone_candidates.update({"+" + phone, "0" + phone[-9:], phone})
        elif phone.startswith("05") and len(phone) == 10:
            phone_candidates.update({"+966" + phone[1:], phone[1:], phone})
        if not phone:
            flash("أدخلي رقم هاتف صحيحاً بالصيغة الدولية، مثل 966538252576 أو +966538252576.", "error")
        else:
            for candidate in phone_candidates:
                booking = Booking.query.filter_by(reference=reference, phone=candidate).first()
                if booking:
                    break
        if not booking:
            flash("لم نعثر على الحجز. تأكدي أن رقم الهاتف مطابق تماماً للرقم المسجل عند الحجز ورمز دولته، وأن رقم المرجع مكتوب بدون مسافات أو علامة #.", "error")
    return render_template("track.html", booking=booking, clinic=ClinicSettings.query.first())
