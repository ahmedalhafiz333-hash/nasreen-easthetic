from datetime import datetime
import json

from app import db


class AdminUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(30))
    setup_slot = db.Column(db.Integer, default=1)
    __table_args__ = (db.Index("uq_admin_user_setup_slot", "setup_slot", unique=True),)


class PatientUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), unique=True, nullable=False, index=True)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    force_password_change = db.Column(db.Boolean, default=False, nullable=False)
    password_reset_expires_at = db.Column(db.DateTime)
    password_reset_requested_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class AvailabilitySlot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    slot_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.String(5), nullable=False)
    end_time = db.Column(db.String(5), nullable=False)
    is_open = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    __table_args__ = (
        db.UniqueConstraint("slot_date", "start_time", name="uq_slot_date_start_time"),
    )
    booking = db.relationship("Booking", back_populates="slot", uselist=False)


class PricingItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    item_type = db.Column(db.String(20), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(24), unique=True, nullable=False, index=True)
    patient_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(20), nullable=False)
    visit_type = db.Column(db.String(40), nullable=False)
    service = db.Column(db.String(120), nullable=False)
    price_items_json = db.Column(db.Text, nullable=False, default="[]")
    total_price = db.Column(db.Numeric(10, 2), nullable=True)
    preferred_date = db.Column(db.String(20), nullable=False)
    preferred_time = db.Column(db.String(40), nullable=False)
    allergies = db.Column(db.String(500), default="")
    previous_treatment = db.Column(db.String(500), default="")
    case_description = db.Column(db.Text, default="")
    attachment = db.Column(db.String(255), default="")
    status = db.Column(db.String(20), default="جديدة", nullable=False)
    private_notes = db.Column(db.Text, default="")
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_user.id"), nullable=True, index=True)
    slot_id = db.Column(db.Integer, db.ForeignKey("availability_slot.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    patient = db.relationship("PatientUser", backref=db.backref("bookings", lazy=True))
    slot = db.relationship("AvailabilitySlot", back_populates="booking")

    @property
    def price_snapshot(self):
        try:
            items = json.loads(self.price_items_json or "[]")
        except (TypeError, ValueError):
            return []
        return items if isinstance(items, list) else []


class FollowUpReport(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_user.id"), nullable=False, index=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("booking.id"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    summary = db.Column(db.Text, nullable=False)
    treatment_plan = db.Column(db.Text, default="")
    next_followup_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    patient = db.relationship("PatientUser", backref=db.backref("reports", lazy=True))
    booking = db.relationship("Booking", backref=db.backref("reports", lazy=True))


class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_user.id"), nullable=False, index=True)
    sender_role = db.Column(db.String(12), nullable=False)
    body = db.Column(db.String(3000), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    read_at = db.Column(db.DateTime, nullable=True)
    patient = db.relationship("PatientUser", backref=db.backref("messages", lazy=True))


class Testimonial(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_user.id"), nullable=False, index=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("booking.id"), nullable=False, unique=True)
    rating = db.Column(db.Integer, nullable=False)
    message = db.Column(db.String(1000), nullable=False)
    consent_public = db.Column(db.Boolean, default=False, nullable=False)
    published = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    patient = db.relationship("PatientUser", backref=db.backref("testimonials", lazy=True))
    booking = db.relationship("Booking", backref=db.backref("testimonial", uselist=False))


class ClinicTestimonial(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), unique=True, nullable=False, index=True)
    display_name = db.Column(db.String(80), nullable=False)
    service_tag = db.Column(db.String(120), nullable=False)
    rating = db.Column(db.Integer, nullable=False, default=5)
    message = db.Column(db.Text, nullable=False)
    published = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Article(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(180), unique=True, nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(60), nullable=False)
    excerpt = db.Column(db.String(400), nullable=False)
    body = db.Column(db.Text, nullable=False)
    cover = db.Column(db.String(500), default="")
    featured = db.Column(db.Boolean, default=False, nullable=False)
    published = db.Column(db.Boolean, default=True, nullable=False)
    reading_minutes = db.Column(db.Integer, default=3, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Media(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.String(500), default="")
    category = db.Column(db.String(60), nullable=False)
    media_type = db.Column(db.String(20), nullable=False)
    source = db.Column(db.String(500), nullable=False)
    published = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class ClinicSettings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    bio = db.Column(db.Text, nullable=False)
    credentials = db.Column(db.String(250), nullable=False)
    working_hours = db.Column(db.String(250), nullable=False)
    location = db.Column(db.String(250), nullable=False)
    whatsapp = db.Column(db.String(30), nullable=False)
    availability_seeded = db.Column(db.Boolean, default=False, nullable=False)
    demo_articles_seeded = db.Column(db.Boolean, default=False, nullable=False)
    demo_media_seeded = db.Column(db.Boolean, default=False, nullable=False)
    demo_bookings_seeded = db.Column(db.Boolean, default=False, nullable=False)
    contact_defaults_applied = db.Column(db.Boolean, default=False, nullable=False)
