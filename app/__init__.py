import os
import hmac
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Index, inspect, text
from app.translations import translate_html

db = SQLAlchemy()


def create_app():
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    production = os.getenv("APP_ENV", os.getenv("FLASK_ENV", "")).lower() == "production"
    database_url = os.getenv("DATABASE_URL", "sqlite:///nisreen_aesthetic.db")
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY", "local-development-key-change-before-deploying"),
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=16 * 1024 * 1024,
        UPLOAD_FOLDER=str(Path(app.instance_path) / "uploads"),
        PRIVATE_UPLOAD_FOLDER=str(Path(app.instance_path) / "private_uploads"),
        WHATSAPP_ACCESS_TOKEN=os.getenv("WHATSAPP_ACCESS_TOKEN", ""),
        WHATSAPP_PHONE_NUMBER_ID=os.getenv("WHATSAPP_PHONE_NUMBER_ID", ""),
        WHATSAPP_API_VERSION=os.getenv("WHATSAPP_API_VERSION", "v23.0"),
        WHATSAPP_RESET_TEMPLATE=os.getenv("WHATSAPP_RESET_TEMPLATE", "nisreen_password_reset"),
        WHATSAPP_RESET_TEMPLATE_LANGUAGE=os.getenv("WHATSAPP_RESET_TEMPLATE_LANGUAGE", "ar"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=production,
    )
    secret_key = app.config["SECRET_KEY"].strip()
    if production and (
        len(secret_key) < 32
        or secret_key == "local-development-key-change-before-deploying"
        or any(marker in secret_key.lower() for marker in ("replace-with", "your-secret", "<"))
    ):
        raise RuntimeError("Set a unique SECRET_KEY before production deployment.")

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["PRIVATE_UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    logo_folder = Path(app.static_folder) / "img"
    brand_logo = next(
        (
            f"img/logo.{extension}"
            for extension in ("png", "jpg", "jpeg", "webp", "svg")
            if (logo_folder / f"logo.{extension}").is_file()
        ),
        "img/brand-mark.svg",
    )
    doctor_photo = next(
        (
            f"img/{filename}"
            for filename in ("doctor.jpg", "doctor.png", "dr-nisreen.jpg", "dr-nisreen.png", "profile.jpg")
            if (logo_folder / filename).is_file()
        ),
        "",
    )
    db.init_app(app)

    from app.routes.admin import admin_bp
    from app.routes.booking import booking_bp
    from app.routes.patient import patient_bp
    from app.routes.public import public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(patient_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_template_values():
        return {
            "csrf_token": session.setdefault("_csrf_token", os.urandom(24).hex()),
            "brand_name": "نسرين إستيتيك",
            "current_year": date.today().year,
            "current_date": date.today().isoformat(),
            "current_date_ar": date.today().strftime("%d / %m / %Y").translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")),
            "brand_logo": brand_logo,
            "brand_logo_url": url_for("static", filename=brand_logo),
            "doctor_photo": (
                url_for("static", filename=doctor_photo) if doctor_photo else ""
            ),
            "current_language": session.get("language", "ar"),
            "is_english": session.get("language", "ar") == "en",
        }

    @app.get("/language/<language>")
    def set_language(language):
        if language not in {"ar", "en"}:
            return redirect(url_for("public.home"))
        session["language"] = language
        destination = request.args.get("next", "")
        parsed = urlsplit(destination)
        if not destination.startswith("/") or destination.startswith("//") or parsed.netloc:
            destination = request.referrer or url_for("public.home")
            parsed = urlsplit(destination)
            if parsed.netloc and parsed.netloc != request.host:
                destination = url_for("public.home")
        return redirect(destination)

    @app.before_request
    def protect_posts():
        if request.method == "POST":
            submitted = request.form.get("_csrf_token", "")
            expected = session.get("_csrf_token", "")
            if not expected or not hmac.compare_digest(submitted, expected):
                from flask import abort
                abort(400, description="انتهت صلاحية النموذج. يرجى تحديث الصفحة والمحاولة مجدداً.")

    @app.errorhandler(401)
    def doctor_login_required(_error):
        return redirect(url_for("admin.login"))

    @app.errorhandler(400)
    def bad_request(error):
        return render_template("error.html", message=getattr(error, "description", "تعذر التحقق من الطلب.")), 400

    @app.errorhandler(413)
    def file_too_large(_error):
        return render_template("error.html", message="حجم الملف أكبر من الحد المسموح (16 ميغابايت)."), 413

    @app.after_request
    def set_security_headers(response):
        if (
            session.get("language") == "en"
            and response.mimetype == "text/html"
            and not response.is_streamed
        ):
            response.set_data(translate_html(response.get_data(as_text=True)))
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response

    with app.app_context():
        from app.seed import seed_database

        db.create_all()
        _migrate_existing_database()
        seed_database(app)

    return app


def _migrate_existing_database():
    inspector = inspect(db.engine)
    for table_name, definitions in {
        "admin_user": {
            "phone": "VARCHAR(30)",
            "setup_slot": "INTEGER",
        },
        "patient_user": {
            "force_password_change": "BOOLEAN NOT NULL DEFAULT FALSE",
            "password_reset_expires_at": "DATETIME",
            "password_reset_requested_at": "DATETIME",
        },
    }.items():
        if inspector.has_table(table_name):
            columns = {column["name"] for column in inspector.get_columns(table_name)}
            with db.engine.begin() as connection:
                for column_name, definition in definitions.items():
                    if column_name not in columns:
                        connection.execute(text(
                            f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
                        ))
    if inspector.has_table("booking"):
        columns = {column["name"] for column in inspector.get_columns("booking")}
        with db.engine.begin() as connection:
            if "patient_id" not in columns:
                connection.execute(text(
                    "ALTER TABLE booking ADD COLUMN patient_id INTEGER REFERENCES patient_user(id)"
                ))
            if "slot_id" not in columns:
                connection.execute(text(
                    "ALTER TABLE booking ADD COLUMN slot_id INTEGER REFERENCES availability_slot(id)"
                ))
            if "price_items_json" not in columns:
                connection.execute(text(
                    "ALTER TABLE booking ADD COLUMN price_items_json TEXT NOT NULL DEFAULT '[]'"
                ))
            if "total_price" not in columns:
                connection.execute(text(
                    "ALTER TABLE booking ADD COLUMN total_price NUMERIC(10, 2)"
                ))
    if inspector.has_table("admin_user"):
        Index(
            "uq_admin_user_setup_slot",
            db.Model.metadata.tables["admin_user"].c.setup_slot,
            unique=True,
        ).create(bind=db.engine, checkfirst=True)
    if inspector.has_table("clinic_settings"):
        columns = {column["name"] for column in inspector.get_columns("clinic_settings")}
        missing_seed_flags = {
            "availability_seeded": "availability_seeded",
            "demo_articles_seeded": "demo_articles_seeded",
            "demo_media_seeded": "demo_media_seeded",
            "demo_bookings_seeded": "demo_bookings_seeded",
            "contact_defaults_applied": "contact_defaults_applied",
        }
        with db.engine.begin() as connection:
            for column_name in missing_seed_flags:
                if column_name not in columns:
                    connection.execute(text(
                        f"ALTER TABLE clinic_settings ADD COLUMN {column_name} BOOLEAN NOT NULL DEFAULT FALSE"
                    ))
    Index("ix_booking_patient_id", db.Model.metadata.tables["booking"].c.patient_id).create(
        bind=db.engine,
        checkfirst=True,
    )
    Index("uq_booking_slot_id", db.Model.metadata.tables["booking"].c.slot_id, unique=True).create(
        bind=db.engine,
        checkfirst=True,
    )
