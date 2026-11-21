import json
import re
import secrets
from datetime import date, datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.request import Request as URLRequest, urlopen

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from app import db
from app.models import Booking, ChatMessage, ClinicSettings, FollowUpReport, PatientUser, Testimonial
from app.routes import clear_session_preserving_language

patient_bp = Blueprint("patient", __name__, url_prefix="/patient")


def normalize_phone(value):
    value = (value or "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    value = re.sub(r"[\s().-]", "", value)
    if not re.fullmatch(r"\+?[0-9]{8,15}", value):
        return ""
    if value.startswith("00966"):
        value = "+" + value[2:]
    elif value.startswith("966") and len(value) == 12:
        value = "+" + value
    elif re.fullmatch(r"0?5[0-9]{8}", value):
        value = "+966" + value[-9:]
    return value


def current_patient():
    patient_id = session.get("patient_id")
    return db.session.get(PatientUser, patient_id) if patient_id else None


def patient_required(view):
    from functools import wraps

    @wraps(view)
    def wrapped(*args, **kwargs):
        patient = current_patient()
        if not patient:
            return redirect(url_for("patient.login", next=request.full_path.rstrip("?")))
        if patient.force_password_change:
            if patient.password_reset_expires_at and patient.password_reset_expires_at <= datetime.utcnow():
                clear_session_preserving_language()
                flash("انتهت صلاحية كلمة المرور المؤقتة. اطلبي كلمة مرور جديدة عبر واتساب.", "error")
                return redirect(url_for("patient.forgot_password"))
            if request.endpoint not in {"patient.change_password", "patient.logout"}:
                flash("غيّري كلمة المرور المؤقتة قبل متابعة استخدام حسابك.", "error")
                return redirect(url_for("patient.change_password"))
        return view(*args, **kwargs)

    return wrapped


def safe_next_path(value):
    allowed_paths = {"/book", "/patient/dashboard", "/patient/chat", "/patient/reports", "/patient/reviews"}
    return value if value in allowed_paths else url_for("patient.dashboard")


def send_whatsapp_temporary_password(phone, temporary_password):
    access_token = current_app.config["WHATSAPP_ACCESS_TOKEN"]
    phone_number_id = current_app.config["WHATSAPP_PHONE_NUMBER_ID"]
    api_version = current_app.config["WHATSAPP_API_VERSION"]
    template = current_app.config["WHATSAPP_RESET_TEMPLATE"]
    language = current_app.config["WHATSAPP_RESET_TEMPLATE_LANGUAGE"]
    if not access_token or not phone_number_id or not re.fullmatch(r"v[0-9]+\.[0-9]+", api_version):
        current_app.logger.error("WhatsApp password reset is not configured.")
        return False
    if not re.fullmatch(r"[a-z0-9_]{1,512}", template) or not re.fullmatch(r"[a-z]{2}(?:_[A-Z]{2})?", language):
        current_app.logger.error("WhatsApp password reset template configuration is invalid.")
        return False

    payload = {
        "messaging_product": "whatsapp",
        "to": phone.lstrip("+"),
        "type": "template",
        "template": {
            "name": template,
            "language": {"code": language},
            "components": [{
                "type": "body",
                "parameters": [{"type": "text", "text": temporary_password}],
            }],
        },
    }
    outbound = URLRequest(
        f"https://graph.facebook.com/{api_version}/{phone_number_id}/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(outbound, timeout=10) as response:
            return 200 <= response.status < 300
    except HTTPError as error:
        current_app.logger.error("WhatsApp password reset delivery failed with HTTP %s.", error.code)
    except (URLError, TimeoutError, OSError) as error:
        current_app.logger.error(
            "WhatsApp password reset delivery failed (%s).",
            type(error).__name__,
        )
    return False


@patient_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if current_patient():
        return redirect(url_for("patient.dashboard"))
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        phone = normalize_phone(request.form.get("phone"))
        password = request.form.get("password", "")
        try:
            age = int(request.form.get("age", ""))
        except ValueError:
            age = 0
        gender = request.form.get("gender", "")
        if len(name) < 3 or len(name) > 120 or not phone or not 1 <= age <= 120 or gender not in {"أنثى", "ذكر"}:
            flash("راجعي الاسم ورقم الهاتف والعمر والبيانات المطلوبة.", "error")
        elif len(password) < 12:
            flash("كلمة المرور يجب ألا تقل عن 12 حرفاً.", "error")
        elif PatientUser.query.filter_by(phone=phone).first():
            flash("هذا الرقم مسجل بالفعل. سجلي الدخول أو استخدمي رقم هاتف آخر.", "error")
        else:
            patient = PatientUser(
                full_name=name,
                phone=phone,
                age=age,
                gender=gender,
                password_hash=generate_password_hash(password),
            )
            db.session.add(patient)
            db.session.flush()
            db.session.commit()
            clear_session_preserving_language()
            session["patient_id"] = patient.id
            flash("تم إنشاء حسابك بنجاح. يمكنك الآن حجز موعد ومتابعة رعايتك.", "success")
            return redirect(url_for("patient.dashboard"))
    return render_template("patient/signup.html", clinic=ClinicSettings.query.first())


@patient_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_patient():
        return redirect(url_for("patient.dashboard"))
    next_path = safe_next_path(request.args.get("next", ""))
    if request.method == "POST":
        phone = normalize_phone(request.form.get("phone"))
        patient = PatientUser.query.filter_by(phone=phone).first() if phone else None
        if patient and check_password_hash(patient.password_hash, request.form.get("password", "")):
            if patient.force_password_change and patient.password_reset_expires_at and patient.password_reset_expires_at <= datetime.utcnow():
                flash("انتهت صلاحية كلمة المرور المؤقتة. اطلبي كلمة مرور جديدة عبر واتساب.", "error")
                return redirect(url_for("patient.forgot_password"))
            clear_session_preserving_language()
            session["patient_id"] = patient.id
            if patient.force_password_change:
                return redirect(url_for("patient.change_password"))
            return redirect(safe_next_path(request.form.get("next", "")))
        flash("رقم الهاتف أو كلمة المرور غير صحيحة.", "error")
    return render_template("patient/login.html", clinic=ClinicSettings.query.first(), next_path=next_path)


@patient_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_patient():
        return redirect(url_for("patient.dashboard"))
    if request.method == "POST":
        phone = normalize_phone(request.form.get("phone"))
        patient = PatientUser.query.filter_by(phone=phone).first() if phone else None
        now = datetime.utcnow()
        if patient and (
            not patient.password_reset_requested_at
            or now - patient.password_reset_requested_at >= timedelta(seconds=60)
        ):
            previous = (
                patient.password_hash,
                patient.force_password_change,
                patient.password_reset_expires_at,
                patient.password_reset_requested_at,
            )
            temporary_password = secrets.token_urlsafe(12)
            patient.password_hash = generate_password_hash(temporary_password)
            patient.force_password_change = True
            patient.password_reset_expires_at = now + timedelta(minutes=30)
            patient.password_reset_requested_at = now
            try:
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
                current_app.logger.exception("Could not save a patient password reset.")
            else:
                if not send_whatsapp_temporary_password(patient.phone, temporary_password):
                    patient.password_hash = previous[0]
                    patient.force_password_change = previous[1]
                    patient.password_reset_expires_at = previous[2]
                    patient.password_reset_requested_at = previous[3]
                    db.session.commit()
        flash(
            "إذا كان الرقم مسجلاً، فستصلك كلمة مرور مؤقتة عبر واتساب خلال دقائق. "
            "ستحتاجين إلى تغييرها فور تسجيل الدخول.",
            "success",
        )
        return redirect(url_for("patient.login"))
    return render_template("patient/forgot_password.html", clinic=ClinicSettings.query.first())


@patient_bp.route("/change-password", methods=["GET", "POST"])
@patient_required
def change_password():
    patient = current_patient()
    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")
        if not check_password_hash(patient.password_hash, current_password):
            flash("كلمة المرور الحالية غير صحيحة.", "error")
        elif len(new_password) < 12:
            flash("اختاري كلمة مرور جديدة من 12 حرفاً على الأقل.", "error")
        elif new_password != confirm_password:
            flash("تأكيد كلمة المرور غير مطابق.", "error")
        elif check_password_hash(patient.password_hash, new_password):
            flash("اختاري كلمة مرور مختلفة عن الحالية.", "error")
        else:
            patient.password_hash = generate_password_hash(new_password)
            patient.force_password_change = False
            patient.password_reset_expires_at = None
            db.session.commit()
            flash("تم تحديث كلمة المرور بنجاح.", "success")
            return redirect(url_for("patient.dashboard"))
    return render_template(
        "patient/change_password.html",
        clinic=ClinicSettings.query.first(),
        patient=patient,
    )


@patient_bp.post("/logout")
@patient_required
def logout():
    clear_session_preserving_language()
    flash("تم تسجيل الخروج من حسابك.", "success")
    return redirect(url_for("public.home"))


@patient_bp.get("/dashboard")
@patient_required
def dashboard():
    patient = current_patient()
    bookings = Booking.query.filter_by(patient_id=patient.id).order_by(Booking.created_at.desc()).all()
    reports = FollowUpReport.query.filter_by(patient_id=patient.id).order_by(FollowUpReport.created_at.desc()).limit(3).all()
    latest_messages = ChatMessage.query.filter_by(patient_id=patient.id).order_by(ChatMessage.created_at.desc()).limit(4).all()
    return render_template(
        "patient/dashboard.html",
        clinic=ClinicSettings.query.first(),
        patient=patient,
        bookings=bookings,
        reports=reports,
        latest_messages=list(reversed(latest_messages)),
        unread_count=ChatMessage.query.filter_by(patient_id=patient.id, sender_role="doctor", read_at=None).count(),
        upcoming_count=sum(
            1 for booking in bookings
            if booking.preferred_date >= date.today().isoformat() and booking.status != "مكتملة"
        ),
        today=date.today(),
    )


@patient_bp.route("/chat", methods=["GET", "POST"])
@patient_required
def chat():
    patient = current_patient()
    if request.method == "POST":
        body = request.form.get("body", "").strip()
        if not body or len(body) > 3000:
            flash("اكتبي رسالة لا تتجاوز 3000 حرف.", "error")
        else:
            db.session.add(ChatMessage(patient_id=patient.id, sender_role="patient", body=body))
            db.session.commit()
            return redirect(url_for("patient.chat"))
    ChatMessage.query.filter_by(patient_id=patient.id, sender_role="doctor", read_at=None).update(
        {ChatMessage.read_at: db.func.now()},
        synchronize_session=False,
    )
    db.session.commit()
    messages = ChatMessage.query.filter_by(patient_id=patient.id).order_by(ChatMessage.created_at.asc()).all()
    return render_template("patient/chat.html", clinic=ClinicSettings.query.first(), patient=patient, messages=messages)


@patient_bp.get("/reports")
@patient_required
def reports():
    patient = current_patient()
    reports = FollowUpReport.query.filter_by(patient_id=patient.id).order_by(FollowUpReport.created_at.desc()).all()
    return render_template("patient/reports.html", clinic=ClinicSettings.query.first(), patient=patient, reports=reports)


@patient_bp.route("/reviews", methods=["GET", "POST"])
@patient_required
def reviews():
    patient = current_patient()
    completed_bookings = Booking.query.filter_by(patient_id=patient.id, status="مكتملة").order_by(
        Booking.created_at.desc()
    ).all()
    reviewed_booking_ids = {
        row[0] for row in Testimonial.query.with_entities(Testimonial.booking_id).filter(
            Testimonial.patient_id == patient.id
        ).all()
    }
    available_bookings = [booking for booking in completed_bookings if booking.id not in reviewed_booking_ids]

    if request.method == "POST":
        booking_id = request.form.get("booking_id", type=int)
        booking = next((item for item in available_bookings if item.id == booking_id), None)
        message = request.form.get("message", "").strip()
        rating = request.form.get("rating", type=int)
        if not booking or rating not in {1, 2, 3, 4, 5} or len(message) < 15 or len(message) > 1000:
            flash("اختاري جلسة مكتملة، واكتبي رأياً من 15 إلى 1000 حرف مع تقييم من نجمة إلى خمس.", "error")
        elif not request.form.get("consent_public"):
            flash("وافقي على نشر رأيك بعد مراجعته حتى نتمكن من استلامه.", "error")
        else:
            db.session.add(Testimonial(
                patient_id=patient.id,
                booking_id=booking.id,
                rating=rating,
                message=message,
                consent_public=True,
            ))
            db.session.commit()
            flash("وصلنا رأيك، وسيظهر بعد مراجعته من فريق العيادة.", "success")
            return redirect(url_for("patient.reviews"))

    own_reviews = Testimonial.query.filter_by(patient_id=patient.id).order_by(Testimonial.created_at.desc()).all()
    return render_template(
        "patient/reviews.html",
        clinic=ClinicSettings.query.first(),
        patient=patient,
        reviews=own_reviews,
        available_bookings=available_bookings,
        has_completed_booking=bool(completed_bookings),
    )


@patient_bp.post("/reviews/<int:review_id>/delete")
@patient_required
def delete_review(review_id):
    review = Testimonial.query.filter_by(
        id=review_id,
        patient_id=current_patient().id,
    ).first_or_404()
    db.session.delete(review)
    db.session.commit()
    flash("تم حذف رأيك من الموقع.", "success")
    return redirect(url_for("patient.reviews"))
