import re
import secrets
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError
from slugify import slugify
from werkzeug.security import check_password_hash, generate_password_hash

from app import db
from app.analytics import monthly_booking_analytics
from app.models import (
    AdminUser,
    Article,
    AvailabilitySlot,
    Booking,
    ChatMessage,
    ClinicSettings,
    FollowUpReport,
    Media,
    PatientUser,
    PricingItem,
    Testimonial,
)
from app.routes.patient import normalize_phone
from app.routes import clear_session_preserving_language, doctor_required, save_upload

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")
STATUSES = ["جديدة", "مؤكدة", "مكتملة", "مؤجلة"]
PRICING_TYPES = {"consultation", "service"}


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if not AdminUser.query.first():
        return redirect(url_for("admin.setup"))
    if session.get("doctor_id"):
        return redirect(url_for("admin.dashboard"))
    if request.method == "POST":
        user = AdminUser.query.filter_by(username=request.form.get("username", "").strip()).first()
        if user and check_password_hash(user.password_hash, request.form.get("password", "")):
            clear_session_preserving_language()
            session["doctor_id"] = user.id
            flash("مرحباً د. نسرين، تم تسجيل الدخول بنجاح.", "success")
            return redirect(url_for("admin.dashboard"))
        flash("اسم المستخدم أو كلمة المرور غير صحيحة.", "error")
    return render_template("admin/login.html")


@admin_bp.route("/setup", methods=["GET", "POST"])
def setup():
    if AdminUser.query.first():
        return redirect(url_for("admin.login"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        phone = normalize_phone(request.form.get("phone"))
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,80}", username):
            flash("استخدمي اسم مستخدم من 3 إلى 80 حرفاً إنجليزياً أو رقماً أو . _ -.", "error")
        elif not phone:
            flash("أدخلي رقم هاتف دولياً صحيحاً للطبيبة.", "error")
        elif len(password) < 12:
            flash("اختاري كلمة مرور من 12 حرفاً على الأقل.", "error")
        elif password != confirm_password:
            flash("تأكيد كلمة المرور غير مطابق.", "error")
        else:
            user = AdminUser(
                username=username,
                phone=phone,
                password_hash=generate_password_hash(password),
                setup_slot=1,
            )
            db.session.add(user)
            try:
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
                flash("تعذر إنشاء الحساب. قد يكون اسم المستخدم مستخدماً؛ جرّبي اسماً آخر.", "error")
            else:
                flash("تم إنشاء حساب الطبيبة. سجلي الدخول للبدء.", "success")
                return redirect(url_for("admin.login"))
    return render_template("admin/setup.html")


@admin_bp.route("/logout", methods=["GET", "POST"])
@doctor_required
def logout():
    clear_session_preserving_language()
    flash("تم تسجيل الخروج بأمان.", "success")
    return redirect(url_for("admin.login"))


@admin_bp.get("/private-uploads/<path:filename>")
@doctor_required
def private_upload(filename):
    from flask import current_app, send_from_directory

    return send_from_directory(current_app.config["PRIVATE_UPLOAD_FOLDER"], filename, as_attachment=False)


@admin_bp.route("/pricing", methods=["GET", "POST"])
@doctor_required
def manage_pricing():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        item_type = request.form.get("item_type", "")
        price_text = request.form.get("price", "").strip()
        if not name or len(name) > 120:
            flash("أدخلي اسماً للخدمة لا يتجاوز 120 حرفاً.", "error")
        elif item_type not in PRICING_TYPES:
            flash("اختاري نوع البند: استشارة أو خدمة.", "error")
        elif not re.fullmatch(r"\d{1,8}(?:\.\d{1,2})?", price_text):
            flash("أدخلي سعراً صحيحاً بالريال، وبحد أقصى منزلتين عشريتين.", "error")
        else:
            item = PricingItem(
                name=name,
                item_type=item_type,
                price=Decimal(price_text),
            )
            db.session.add(item)
            try:
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
                current_app.logger.exception("Failed to create a clinic pricing item")
                flash("تعذر حفظ السعر الآن. حاولي مرة أخرى.", "error")
            else:
                flash("تمت إضافة السعر إلى قائمة الحجز.", "success")
                return redirect(url_for("admin.manage_pricing"))
    items = PricingItem.query.order_by(PricingItem.item_type, PricingItem.name).all()
    return render_template("admin/pricing.html", pricing_items=items)


@admin_bp.post("/pricing/<int:item_id>/edit")
@doctor_required
def edit_pricing_item(item_id):
    item = PricingItem.query.get_or_404(item_id)
    name = request.form.get("name", "").strip()
    item_type = request.form.get("item_type", "")
    price_text = request.form.get("price", "").strip()
    if not name or len(name) > 120:
        flash("أدخلي اسماً للخدمة لا يتجاوز 120 حرفاً.", "error")
    elif item_type not in PRICING_TYPES:
        flash("اختاري نوع البند: استشارة أو خدمة.", "error")
    elif not re.fullmatch(r"\d{1,8}(?:\.\d{1,2})?", price_text):
        flash("أدخلي سعراً صحيحاً بالريال، وبحد أقصى منزلتين عشريتين.", "error")
    else:
        try:
            item.name = name
            item.item_type = item_type
            item.price = Decimal(price_text)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Failed to update a clinic pricing item")
            flash("تعذر تحديث السعر الآن. حاولي مرة أخرى.", "error")
        else:
            flash("تم تحديث السعر. الحجوزات السابقة تحتفظ بسعرها وقت الحجز.", "success")
            return redirect(url_for("admin.manage_pricing"))
    return redirect(url_for("admin.manage_pricing"))


@admin_bp.post("/pricing/<int:item_id>/delete")
@doctor_required
def delete_pricing_item(item_id):
    item = PricingItem.query.get_or_404(item_id)
    try:
        db.session.delete(item)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Failed to delete a clinic pricing item")
        flash("تعذر حذف البند الآن. حاولي مرة أخرى.", "error")
    else:
        flash("تم حذف البند من قائمة الحجز. لا تتأثر أسعار الحجوزات السابقة.", "success")
    return redirect(url_for("admin.manage_pricing"))


@admin_bp.get("/")
@doctor_required
def dashboard():
    today = date.today().isoformat()
    today_bookings = Booking.query.filter_by(preferred_date=today).order_by(Booking.preferred_time).all()
    return render_template(
        "admin/dashboard.html",
        **monthly_booking_analytics(),
        today_count=len(today_bookings),
        pending_count=Booking.query.filter_by(status="جديدة").count(),
        patient_count=PatientUser.query.count(),
        article_count=Article.query.filter_by(published=True).count(),
        media_count=Media.query.filter_by(published=True).count(),
        unread_chat_count=ChatMessage.query.filter_by(sender_role="patient", read_at=None).count(),
        pending_review_count=Testimonial.query.filter_by(published=False).count(),
        report_count=FollowUpReport.query.count(),
        bookings=today_bookings,
        recent=Booking.query.order_by(Booking.created_at.desc()).limit(5).all(),
    )


@admin_bp.get("/appointments")
@doctor_required
def appointments():
    status = request.args.get("status", "")
    query = Booking.query
    if status in STATUSES:
        query = query.filter_by(status=status)
    bookings = query.order_by(Booking.created_at.desc()).all()
    today = date.today().isoformat()
    ended_ids = {
        booking.id
        for booking in bookings
        if booking.status == "مكتملة" or (booking.preferred_date and booking.preferred_date < today)
    }
    ended_count = Booking.query.filter(
        (Booking.status == "مكتملة") | (Booking.preferred_date < today)
    ).count()
    return render_template(
        "admin/appointments.html",
        bookings=bookings,
        statuses=STATUSES,
        status=status,
        ended_ids=ended_ids,
        ended_count=ended_count,
    )


def delete_booking_completely(booking):
    FollowUpReport.query.filter_by(booking_id=booking.id).delete(synchronize_session=False)
    Testimonial.query.filter_by(booking_id=booking.id).delete(synchronize_session=False)
    if booking.attachment:
        attachment_path = Path(current_app.config["PRIVATE_UPLOAD_FOLDER"]) / Path(booking.attachment).name
        if attachment_path.is_file():
            attachment_path.unlink()
    if booking.slot:
        booking.slot.is_open = True
    db.session.delete(booking)


@admin_bp.post("/appointments/<int:booking_id>/delete")
@doctor_required
def delete_appointment(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    today = date.today().isoformat()
    is_finished = booking.status == "مكتملة" or (
        booking.preferred_date and booking.preferred_date < today
    )
    if not is_finished:
        flash("لا يمكن حذف موعد نشط أو مستقبلي. استخدمي الحذف بعد اكتماله.", "error")
        return redirect(url_for("admin.appointments"))
    delete_booking_completely(booking)
    db.session.commit()
    flash("تم حذف الموعد المنتهي نهائياً مع بياناته المرتبطة.", "success")
    return redirect(url_for("admin.appointments"))


@admin_bp.post("/appointments/finished/delete")
@doctor_required
def delete_finished_appointments():
    today = date.today().isoformat()
    bookings = Booking.query.filter(
        (Booking.status == "مكتملة") | (Booking.preferred_date < today)
    ).all()
    if not bookings:
        flash("لا توجد مواعيد منتهية للحذف.", "success")
        return redirect(url_for("admin.appointments"))
    for booking in bookings:
        delete_booking_completely(booking)
    db.session.commit()
    flash(f"تم حذف {len(bookings)} موعد منتهي نهائياً.", "success")
    return redirect(url_for("admin.appointments"))


@admin_bp.get("/reviews")
@doctor_required
def manage_reviews():
    reviews = Testimonial.query.order_by(Testimonial.published.asc(), Testimonial.created_at.desc()).all()
    return render_template("admin/reviews.html", reviews=reviews)


@admin_bp.post("/reviews/<int:review_id>/toggle")
@doctor_required
def toggle_review(review_id):
    review = Testimonial.query.get_or_404(review_id)
    if not review.consent_public:
        flash("لا يمكن نشر هذا الرأي دون موافقة صاحبته.", "error")
    else:
        review.published = not review.published
        db.session.commit()
        flash("تم تحديث حالة ظهور الرأي.", "success")
    return redirect(url_for("admin.manage_reviews"))


@admin_bp.post("/reviews/<int:review_id>/delete")
@doctor_required
def delete_review(review_id):
    review = Testimonial.query.get_or_404(review_id)
    db.session.delete(review)
    db.session.commit()
    flash("تم حذف الرأي.", "success")
    return redirect(url_for("admin.manage_reviews"))


@admin_bp.route("/schedule", methods=["GET", "POST"])
@doctor_required
def schedule():
    if request.method == "POST":
        action = request.form.get("action", "add")
        if action == "delete":
            slot = AvailabilitySlot.query.get_or_404(request.form.get("slot_id", type=int))
            if not slot.is_open:
                flash("لا يمكن حذف وقت محجوز. حدّثي حالة الحجز أولاً.", "error")
            else:
                db.session.delete(slot)
                db.session.commit()
                flash("تم حذف الوقت المتاح.", "success")
            return redirect(url_for("admin.schedule"))
        try:
            slot_date = date.fromisoformat(request.form.get("slot_date", ""))
            start_time = request.form.get("start_time", "")
            end_time = request.form.get("end_time", "")
            start = datetime.strptime(start_time, "%H:%M").time()
            end = datetime.strptime(end_time, "%H:%M").time()
        except ValueError:
            flash("أدخلي تاريخاً ووقتاً صحيحين.", "error")
            return redirect(url_for("admin.schedule"))
        if slot_date < date.today() or end <= start:
            flash("اختاري تاريخاً قادماً ووقت نهاية بعد وقت البداية.", "error")
            return redirect(url_for("admin.schedule"))
        overlap = AvailabilitySlot.query.filter(
            AvailabilitySlot.slot_date == slot_date,
            AvailabilitySlot.start_time < end_time,
            AvailabilitySlot.end_time > start_time,
        ).first()
        if overlap:
            flash("يتعارض هذا الوقت مع فترة أخرى في اليوم نفسه.", "error")
            return redirect(url_for("admin.schedule"))
        db.session.add(AvailabilitySlot(
            slot_date=slot_date,
            start_time=start_time,
            end_time=end_time,
        ))
        try:
            db.session.commit()
            flash("تم فتح الموعد للحجز.", "success")
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Failed to add a clinic availability slot")
            flash("تعذر حفظ الموعد. حدّثي الجدول وحاولي مرة أخرى.", "error")
        return redirect(url_for("admin.schedule"))
    slots = AvailabilitySlot.query.filter(
        AvailabilitySlot.slot_date >= date.today()
    ).order_by(AvailabilitySlot.slot_date, AvailabilitySlot.start_time).all()
    bookings_by_slot = {
        booking.slot_id: booking
        for booking in Booking.query.filter(Booking.slot_id.isnot(None)).all()
    }
    return render_template("admin/schedule.html", slots=slots, bookings_by_slot=bookings_by_slot)


@admin_bp.post("/appointments/<int:booking_id>")
@doctor_required
def update_appointment(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    status = request.form.get("status", "")
    if status not in STATUSES:
        abort(400)
    booking.status = status
    booking.private_notes = request.form.get("private_notes", "").strip()[:4000]
    db.session.commit()
    flash("تم تحديث ملف المريضة بنجاح.", "success")
    return redirect(url_for("admin.appointments"))


@admin_bp.post("/appointments/<int:booking_id>/reports")
@doctor_required
def create_followup_report(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if not booking.patient_id:
        flash("يجب ربط المريضة بحسابها قبل إرسال تقرير متابعة من البوابة.", "error")
        return redirect(url_for("admin.appointments"))
    title = request.form.get("title", "").strip()
    summary = request.form.get("summary", "").strip()
    if not title or not summary:
        flash("عنوان التقرير وملخص المتابعة مطلوبان.", "error")
        return redirect(url_for("admin.appointments"))
    followup_date = None
    requested_date = request.form.get("next_followup_date", "").strip()
    if requested_date:
        try:
            followup_date = date.fromisoformat(requested_date)
        except ValueError:
            flash("تحققي من تاريخ المتابعة التالي.", "error")
            return redirect(url_for("admin.appointments"))
    db.session.add(FollowUpReport(
        patient_id=booking.patient_id,
        booking_id=booking.id,
        title=title[:160],
        summary=summary[:5000],
        treatment_plan=request.form.get("treatment_plan", "").strip()[:5000],
        next_followup_date=followup_date,
    ))
    db.session.commit()
    flash("تم حفظ تقرير المتابعة في حساب المريضة.", "success")
    return redirect(url_for("admin.appointments"))


@admin_bp.route("/chat", methods=["GET", "POST"])
@doctor_required
def chat_inbox():
    if request.method == "POST":
        patient_id = request.form.get("patient_id", type=int)
        body = request.form.get("body", "").strip()
        patient = db.session.get(PatientUser, patient_id) if patient_id else None
        if not patient or not body or len(body) > 3000:
            flash("اختاري مريضة مسجلة واكتبي رسالة لا تتجاوز 3000 حرف.", "error")
        else:
            db.session.add(ChatMessage(patient_id=patient.id, sender_role="doctor", body=body))
            db.session.commit()
            return redirect(url_for("admin.chat_inbox", patient_id=patient.id))
    selected_id = request.args.get("patient_id", type=int)
    patients = PatientUser.query.order_by(PatientUser.full_name).all()
    selected = db.session.get(PatientUser, selected_id) if selected_id else None
    messages = []
    if selected:
        ChatMessage.query.filter_by(
            patient_id=selected.id,
            sender_role="patient",
            read_at=None,
        ).update({ChatMessage.read_at: db.func.now()}, synchronize_session=False)
        db.session.commit()
        messages = ChatMessage.query.filter_by(patient_id=selected.id).order_by(ChatMessage.created_at.asc()).all()
    unread_by_patient = {
        patient.id: ChatMessage.query.filter_by(
            patient_id=patient.id,
            sender_role="patient",
            read_at=None,
        ).count()
        for patient in patients
    }
    return render_template(
        "admin/chat.html",
        patients=patients,
        selected=selected,
        messages=messages,
        unread_by_patient=unread_by_patient,
    )


@admin_bp.post("/chat/messages/delete")
@doctor_required
def delete_chat_messages():
    patient_id = request.form.get("patient_id", type=int)
    selected = db.session.get(PatientUser, patient_id) if patient_id else None
    if not selected:
        abort(404)
    message_ids = [
        int(value)
        for value in request.form.getlist("message_ids")
        if value.isdigit()
    ]
    deleted = 0
    if message_ids:
        deleted = ChatMessage.query.filter(
            ChatMessage.patient_id == selected.id,
            ChatMessage.id.in_(message_ids),
        ).delete(synchronize_session=False)
        db.session.commit()
    flash(f"تم حذف {deleted} رسالة نهائياً.", "success" if deleted else "error")
    return redirect(url_for("admin.chat_inbox", patient_id=selected.id))


@admin_bp.post("/chat/messages/<int:message_id>/delete")
@doctor_required
def delete_chat_message(message_id):
    message = ChatMessage.query.get_or_404(message_id)
    patient_id = message.patient_id
    db.session.delete(message)
    db.session.commit()
    flash("تم حذف الرسالة نهائياً.", "success")
    return redirect(url_for("admin.chat_inbox", patient_id=patient_id))


@admin_bp.post("/chat/<int:patient_id>/delete")
@doctor_required
def delete_chat_conversation(patient_id):
    patient = db.session.get(PatientUser, patient_id)
    if not patient:
        abort(404)
    deleted = ChatMessage.query.filter_by(patient_id=patient.id).delete(synchronize_session=False)
    db.session.commit()
    flash(f"تم حذف المحادثة كاملة نهائياً ({deleted} رسالة).", "success")
    return redirect(url_for("admin.chat_inbox"))


@admin_bp.route("/articles", methods=["GET", "POST"])
@doctor_required
def manage_articles():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        category = request.form.get("category", "").strip()
        excerpt = request.form.get("excerpt", "").strip()
        if not all([title, body, category, excerpt]):
            flash("يرجى تعبئة عنوان المقال والتصنيف والملخص والمحتوى.", "error")
            return redirect(url_for("admin.manage_articles"))
        try:
            cover = save_upload(request.files.get("cover"), {"jpg", "jpeg", "png", "webp"})
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("admin.manage_articles"))
        slug = slugify(title, allow_unicode=True)[:170] or f"article-{secrets.token_hex(4)}"
        if Article.query.filter_by(slug=slug).first():
            slug = f"{slug[:160]}-{secrets.token_hex(4)}"
        cover_url = request.form.get("cover_url", "").strip()
        parsed_cover = urlparse(cover_url)
        if cover_url and (parsed_cover.scheme not in {"http", "https"} or not parsed_cover.hostname):
            flash("رابط صورة الغلاف يجب أن يبدأ بـ https:// أو http://.", "error")
            return redirect(url_for("admin.manage_articles"))
        article = Article(
            title=title[:180],
            slug=slug,
            category=category[:60],
            excerpt=excerpt[:400],
            body=body,
            featured=bool(request.form.get("featured")),
            published=bool(request.form.get("published")),
            reading_minutes=max(1, (len(body.split()) + 179) // 180),
            cover=f"/uploads/{cover}" if cover else cover_url[:500],
        )
        db.session.add(article)
        db.session.commit()
        flash("تم نشر المقال وحفظه.", "success")
        return redirect(url_for("admin.manage_articles"))
    return render_template("admin/articles.html", articles=Article.query.order_by(Article.created_at.desc()).all())


@admin_bp.route("/articles/<int:article_id>/edit", methods=["GET", "POST"])
@doctor_required
def edit_article(article_id):
    article = Article.query.get_or_404(article_id)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if not title or not body:
            flash("العنوان والمحتوى مطلوبان.", "error")
            return redirect(url_for("admin.edit_article", article_id=article.id))
        try:
            cover = save_upload(request.files.get("cover"), {"jpg", "jpeg", "png", "webp"})
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("admin.edit_article", article_id=article.id))
        article.title = title[:180]
        article.category = request.form.get("category", article.category)[:60]
        article.excerpt = request.form.get("excerpt", "").strip()[:400]
        article.body = body
        article.reading_minutes = max(1, (len(body.split()) + 179) // 180)
        article.featured = bool(request.form.get("featured"))
        article.published = bool(request.form.get("published"))
        if cover:
            article.cover = f"/uploads/{cover}"
        elif request.form.get("cover_url", "").strip():
            cover_url = request.form["cover_url"].strip()
            parsed_cover = urlparse(cover_url)
            if parsed_cover.scheme not in {"http", "https"} or not parsed_cover.hostname:
                flash("رابط الصورة يجب أن يبدأ بـ https:// أو http://.", "error")
                return redirect(url_for("admin.edit_article", article_id=article.id))
            article.cover = cover_url[:500]
        db.session.commit()
        flash("تم تحديث المقال.", "success")
        return redirect(url_for("admin.manage_articles"))
    return render_template("admin/edit_article.html", article=article)


@admin_bp.post("/articles/<int:article_id>/toggle")
@doctor_required
def toggle_article(article_id):
    article = Article.query.get_or_404(article_id)
    article.published = not article.published
    db.session.commit()
    flash("تم تحديث حالة ظهور المقال.", "success")
    return redirect(url_for("admin.manage_articles"))


@admin_bp.post("/articles/<int:article_id>/feature")
@doctor_required
def feature_article(article_id):
    article = Article.query.get_or_404(article_id)
    article.featured = not article.featured
    db.session.commit()
    flash("تم تحديث المقالات المميزة.", "success")
    return redirect(url_for("admin.manage_articles"))


@admin_bp.post("/articles/<int:article_id>/delete")
@doctor_required
def delete_article(article_id):
    article = Article.query.get_or_404(article_id)
    db.session.delete(article)
    db.session.commit()
    flash("تم حذف المقال.", "success")
    return redirect(url_for("admin.manage_articles"))


@admin_bp.route("/media", methods=["GET", "POST"])
@doctor_required
def manage_media():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("أضيفي عنواناً للمادة قبل حفظها.", "error")
            return redirect(url_for("admin.manage_media"))
        file_storage = request.files.get("file")
        media_url = request.form.get("source_url", "").strip()
        try:
            filename = save_upload(file_storage, {"jpg", "jpeg", "png", "webp", "mp4", "webm", "mov"})
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for("admin.manage_media"))
        if not filename and not media_url:
            flash("ارفعي ملفاً أو أضيفي رابط فيديو.", "error")
            return redirect(url_for("admin.manage_media"))
        if filename:
            source = f"/uploads/{filename}"
            media_type = "video" if filename.rsplit(".", 1)[-1] in {"mp4", "webm", "mov"} else "image"
        else:
            parsed = urlparse(media_url)
            host = (parsed.hostname or "").lower()
            if parsed.scheme != "https" or host not in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.instagram.com", "instagram.com"}:
                flash("استخدمي رابطاً آمناً من YouTube أو Instagram Reels.", "error")
                return redirect(url_for("admin.manage_media"))
            if host.endswith("youtube.com") or host == "youtu.be":
                video_id = parse_qs(parsed.query).get("v", [""])[0] if host.endswith("youtube.com") else parsed.path.strip("/")
                if not video_id:
                    for segment in ("embed", "shorts", "live"):
                        if f"/{segment}/" in parsed.path:
                            video_id = parsed.path.split(f"/{segment}/", 1)[1].split("/", 1)[0]
                            break
                if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
                    flash("تعذر استخراج معرف فيديو YouTube من الرابط.", "error")
                    return redirect(url_for("admin.manage_media"))
                source = f"https://www.youtube-nocookie.com/embed/{video_id}"
            else:
                source = media_url[:500]
            media_type = "video"
        db.session.add(Media(
            title=title[:160],
            description=request.form.get("description", "").strip()[:500],
            category=request.form.get("category", "نصائح طبية")[:60],
            media_type=media_type,
            source=source,
            published=bool(request.form.get("published")),
        ))
        db.session.commit()
        flash("تمت إضافة المادة إلى المعرض.", "success")
        return redirect(url_for("admin.manage_media"))
    return render_template("admin/media.html", items=Media.query.order_by(Media.created_at.desc()).all())


@admin_bp.post("/media/<int:media_id>/toggle")
@doctor_required
def toggle_media(media_id):
    item = Media.query.get_or_404(media_id)
    item.published = not item.published
    db.session.commit()
    flash("تم تحديث حالة ظهور المادة.", "success")
    return redirect(url_for("admin.manage_media"))


@admin_bp.post("/media/<int:media_id>/delete")
@doctor_required
def delete_media(media_id):
    item = Media.query.get_or_404(media_id)
    db.session.delete(item)
    db.session.commit()
    flash("تم حذف المادة.", "success")
    return redirect(url_for("admin.manage_media"))


@admin_bp.route("/settings", methods=["GET", "POST"])
@doctor_required
def settings():
    profile = ClinicSettings.query.first()
    user = db.session.get(AdminUser, session["doctor_id"])
    if request.method == "POST":
        if request.form.get("form_type") == "account":
            username = request.form.get("username", "").strip()
            phone = normalize_phone(request.form.get("phone"))
            if not re.fullmatch(r"[A-Za-z0-9_.-]{3,80}", username):
                flash("استخدمي اسم مستخدم من 3 إلى 80 حرفاً إنجليزياً أو رقماً أو . _ -.", "error")
            elif not phone:
                flash("أدخلي رقم هاتف دولياً صحيحاً.", "error")
            elif AdminUser.query.filter(AdminUser.username == username, AdminUser.id != user.id).first():
                flash("اسم المستخدم مستخدم بالفعل.", "error")
            else:
                user.username = username
                user.phone = phone
                db.session.commit()
                flash("تم تحديث اسم المستخدم ورقم هاتف الحساب.", "success")
            return redirect(url_for("admin.settings"))
        if request.form.get("form_type") == "password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")
            if not check_password_hash(user.password_hash, current_password):
                flash("كلمة المرور الحالية غير صحيحة.", "error")
            elif len(new_password) < 12:
                flash("اختاري كلمة مرور جديدة من 12 حرفاً على الأقل.", "error")
            elif new_password != confirm_password:
                flash("تأكيد كلمة المرور غير مطابق.", "error")
            elif check_password_hash(user.password_hash, new_password):
                flash("اختاري كلمة مرور مختلفة عن الحالية.", "error")
            else:
                user.password_hash = generate_password_hash(new_password)
                db.session.commit()
                flash("تم تحديث كلمة المرور.", "success")
            return redirect(url_for("admin.settings"))
        profile.bio = request.form.get("bio", "").strip()[:1500]
        profile.credentials = request.form.get("credentials", "").strip()[:250]
        profile.working_hours = request.form.get("working_hours", "").strip()[:250]
        profile.location = request.form.get("location", "").strip()[:250]
        whatsapp = re.sub(r"\D", "", request.form.get("whatsapp", ""))[:18]
        if not 8 <= len(whatsapp) <= 18:
            flash("أدخلي رقم هاتف دولياً صحيحاً لاستخدامه للاتصال وواتساب.", "error")
            return redirect(url_for("admin.settings"))
        profile.whatsapp = whatsapp
        db.session.commit()
        flash("تم حفظ إعدادات العيادة.", "success")
        return redirect(url_for("admin.settings"))
    return render_template("admin/settings.html", profile=profile, user=user)


