# Nisreen Aesthetic — نسرين إستيتيك

Arabic-first, responsive dermatology clinic and patient portal for **د. نسرين محمد عثمان — استشارية الأمراض الجلدية والتجميل**. Built with Flask, SQLAlchemy, and SQLite by default; PostgreSQL can be selected with `DATABASE_URL`.

## Project structure

```text
.
├── app/
│   ├── __init__.py              # App factory, configuration, CSRF, error handling, seed startup
│   ├── models.py                # Doctors, appointments, articles, gallery, clinic settings
│   ├── seed.py                  # Arabic educational content and demo appointments
│   ├── routes/
│   │   ├── public.py            # Home, profile, FAQ, articles, media gallery
│   │   ├── booking.py           # Multi-step booking, success, private status tracking
│   │   ├── patient.py           # Patient accounts, chat, follow-up reports, reviews
│   │   └── admin.py             # Doctor login and protected clinic management
│   ├── templates/               # RTL patient portal and admin dashboard
│   └── static/
│       ├── css/style.css        # Responsive brand system and layouts
│       ├── css/reviews.css      # Testimonials and review portal layouts
│       ├── js/                  # Navigation, media lightbox, booking wizard
│       └── img/brand-mark.svg   # Brand fallback; optional clinic logo is auto-detected
├── instance/
│   ├── nisreen_aesthetic.db     # Created automatically for local SQLite runs
│   ├── uploads/                 # Published clinic images and videos
│   └── private_uploads/         # Patient attachments (doctor login required)
├── run.py                       # Local entry point and WSGI app
├── requirements.txt
├── Procfile
└── .env.example
```

## Run locally

Requires Python 3.10 or newer.

1. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   # Windows PowerShell
   .venv\Scripts\Activate.ps1
   # macOS / Linux
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and replace `SECRET_KEY` with a unique random value. Start the app, visit `/admin/setup`, and create the first doctor's username, phone, and password yourself. This route closes automatically once an admin account exists. No default doctor password is created.

4. Start the server:

   ```bash
   python run.py
   ```

   Open `http://127.0.0.1:5000`. The database, upload folders, and first-run Arabic seed content are created automatically. Create the doctor account once at `http://127.0.0.1:5000/admin/setup`; after setup the dashboard is at `/admin`.

## Features

- RTL clinic home page, profile, services, medical articles, FAQ, and image/video gallery, with the clinic's Taif location and phone/WhatsApp contact.
- CSS 3D hero showcase with an animated serum crystal and interactive consultant flip card, plus pointer-safe tilt, scroll reveals, and animated trust counters. No Three.js or additional runtime dependency is required.
- Three client testimonials supplied for the clinic are seeded by stable keys, displayed with their service tags, full quotes, and five-star ratings, and updated without duplicating them on later starts.
- Four-step patient booking form with server-side validation, optional private skin-photo attachment, unique reference, and status tracking requiring both the reference and booking phone number.
- Patient accounts with private appointments, doctor chat, and follow-up reports. Patients can submit a review after a completed appointment; the doctor moderates it, and publication requires the patient's explicit consent.
- Session-authenticated doctor dashboard with appointment intake review, status changes, private notes, WhatsApp links, article publishing/editing, media uploads, clinic profile settings, and editable doctor username, phone, and password.
- Monthly booking analytics rank requested services with booking counts and percentage shares on the doctor dashboard and services page, falling back to all non-cancelled bookings when the current month is empty.
- First-doctor registration is available only while no doctor account exists. Patient password recovery sends a 30-minute temporary password through the WhatsApp Cloud API and forces a change at the next login.
- CSRF checks on all POST requests, hashed admin passwords, HTTP-only/SameSite session cookies, secure upload names, extension and image/video signature validation, 16 MB request limit, and private patient attachments that require doctor login.
- First launch seeds fictional Arabic articles, gallery samples, the supplied client testimonials, and clearly identified demo appointments. Remove demo bookings and review seeded media before opening the site to patients.

## Clinic logo and portrait
The supplied clinic logo and Dr. Nisreen portrait are included as `app/static/img/logo.jpg` and `app/static/img/doctor.jpg`. The logo appears in the public header/footer and admin login/sidebar; the portrait appears on the home and doctor profile pages. PNG, JPG, JPEG, WEBP, and SVG logo files can replace `logo.jpg`. A custom orchid SVG remains as the fallback.

## Production deployment

The included `Procfile` runs `gunicorn run:app`, suitable for Render, Railway, and other WSGI hosts. Install dependencies with `pip install -r requirements.txt`, then start with `gunicorn run:app`.

Set these environment variables in the hosting dashboard:

```dotenv
APP_ENV=production
SECRET_KEY=<long-random-secret>
DATABASE_URL=<managed-postgresql-connection-url>
WHATSAPP_ACCESS_TOKEN=<Meta-WhatsApp-Cloud-API-token>
WHATSAPP_PHONE_NUMBER_ID=<WhatsApp-business-phone-number-id>
WHATSAPP_API_VERSION=v23.0
WHATSAPP_RESET_TEMPLATE=nisreen_password_reset
WHATSAPP_RESET_TEMPLATE_LANGUAGE=ar
```

Production mode requires a unique `SECRET_KEY` and sets secure session cookies. Configure the WhatsApp values and create/approve a Meta message template named by `WHATSAPP_RESET_TEMPLATE` (Arabic language, one body placeholder such as `{{1}}` for the temporary password) to enable password recovery. Complete `/admin/setup` only for a new database. PostgreSQL URLs using either `postgres://` or `postgresql://` are normalized for Psycopg 3. Use a persistent database and persistent storage for `instance/uploads` and `instance/private_uploads`; ephemeral containers can lose uploaded media and local files between deployments. Back up the database and uploaded patient files, restrict access to backups, and configure HTTPS at the hosting provider.

## Operational notes

- Seeded patient rows are demo data only. They are inserted once when the bookings table is empty; remove them from the admin panel before going live.
- Article/gallery sample images load from Unsplash and a demonstration video is embedded from YouTube. Replace all sample media with clinic-approved, consented material before publication.
- The default clinic location is **مجمع الوسام الطبي، الطائف، المملكة العربية السعودية**, with phone/WhatsApp **+966538252576**. Location, opening hours, bio, clinic WhatsApp number, doctor's account phone, username, and password can be updated from **إعدادات العيادة** after login.
- Patient accounts use password hashing and private sessions. Phone-number ownership is not verified by SMS; configure a suitable verification provider before using accounts for real medical records.
- This application supports clinic administration and patient booking; it does not provide diagnosis or emergency care. Configure clinical policies, consent text, privacy notices, retention, and regional healthcare compliance before production use.
