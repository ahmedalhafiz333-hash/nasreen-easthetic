from flask import Blueprint, redirect, render_template, request, url_for

from app.analytics import monthly_booking_analytics
from app.models import Article, ClinicSettings, ClinicTestimonial, Media, Testimonial

public_bp = Blueprint("public", __name__)


def clinic():
    return ClinicSettings.query.first()


def visible_testimonials():
    curated = ClinicTestimonial.query.filter_by(published=True).order_by(ClinicTestimonial.id.asc()).all()
    patient_reviews = Testimonial.query.filter_by(
        published=True,
        consent_public=True,
    ).order_by(Testimonial.created_at.desc()).all()
    reviews = [
        {
            "display_name": item.display_name,
            "service_tag": item.service_tag,
            "rating": item.rating,
            "message": item.message,
            "created_at": item.created_at,
        }
        for item in curated
    ]
    reviews.extend(
        {
            "display_name": "عميلة بالعيادة",
            "service_tag": item.booking.service if item.booking else "تجربة عناية",
            "rating": item.rating,
            "message": item.message,
            "created_at": item.created_at,
        }
        for item in patient_reviews
    )
    return reviews


@public_bp.get("/")
def home():
    testimonials = visible_testimonials()
    testimonial_count = len(testimonials)
    review_average = (
        round(sum(review["rating"] for review in testimonials) / testimonial_count, 1)
        if testimonial_count
        else 0
    )
    return render_template(
        "home.html",
        clinic=clinic(),
        testimonials=testimonials,
        testimonial_count=testimonial_count,
        review_average=review_average,
        service_count=6,
        article_count=Article.query.filter_by(published=True).count(),
    )


@public_bp.get("/articles")
def articles():
    category = request.args.get("category", "")
    query = Article.query.filter_by(published=True)
    if category:
        query = query.filter_by(category=category)
    return render_template(
        "articles.html",
        articles=query.order_by(Article.featured.desc(), Article.created_at.desc()).all(),
        category=category,
        categories=["العناية بالبشرة", "التجميل غير الجراحي", "الشعر", "الوقاية من الشمس"],
        clinic=clinic(),
    )


@public_bp.get("/tips")
def tips():
    categories = ["العناية بالبشرة", "التجميل غير الجراحي", "الشعر", "الوقاية من الشمس"]
    category = request.args.get("category", "")
    query = Article.query.filter_by(published=True)
    if category:
        query = query.filter_by(category=category)
    return render_template(
        "tips.html",
        articles=query.order_by(Article.featured.desc(), Article.created_at.desc()).all(),
        category=category,
        categories=categories,
        clinic=clinic(),
    )


@public_bp.get("/services")
def services():
    return render_template("services.html", clinic=clinic(), **monthly_booking_analytics())


@public_bp.get("/reviews")
def reviews():
    return redirect(url_for("public.testimonials"), code=301)


@public_bp.get("/testimonials")
def testimonials():
    testimonials = visible_testimonials()
    return render_template(
        "testimonials.html",
        testimonials=testimonials,
        testimonial_count=len(testimonials),
        clinic=clinic(),
    )


@public_bp.get("/articles/<slug>")
def article_detail(slug):
    article = Article.query.filter_by(slug=slug, published=True).first_or_404()
    return render_template("article.html", article=article, clinic=clinic())


@public_bp.get("/media")
def media_gallery():
    category = request.args.get("category", "")
    query = Media.query.filter_by(published=True)
    if category:
        query = query.filter_by(category=category)
    return render_template(
        "media.html",
        items=query.order_by(Media.created_at.desc()).all(),
        category=category,
        categories=["نصائح طبية", "من العيادة", "العناية بالبشرة", "التجميل"],
        clinic=clinic(),
    )


@public_bp.get("/about")
def about():
    return render_template("about.html", clinic=clinic())


@public_bp.get("/faq")
def faq():
    return render_template("faq.html", clinic=clinic())


@public_bp.get("/uploads/<path:filename>")
def uploaded_file(filename):
    from flask import current_app, send_from_directory

    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename, as_attachment=False)


