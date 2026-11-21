from datetime import datetime

from sqlalchemy import func

from app.models import Booking


CANCELLED_STATUSES = ("ملغية", "ملغي", "ملغاة", "ملغى", "cancelled", "canceled")


def monthly_booking_analytics(now=None):
    now = now or datetime.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if month_start.month == 12:
        next_month = month_start.replace(year=month_start.year + 1, month=1)
    else:
        next_month = month_start.replace(month=month_start.month + 1)

    active_bookings = Booking.query.filter(
        func.lower(Booking.status).notin_(CANCELLED_STATUSES)
    )
    monthly_rows = (
        active_bookings.filter(
            Booking.created_at >= month_start,
            Booking.created_at < next_month,
        )
        .with_entities(Booking.service, func.count(Booking.id).label("booking_count"))
        .group_by(Booking.service)
        .order_by(func.count(Booking.id).desc(), Booking.service.asc())
        .all()
    )
    using_monthly_data = bool(monthly_rows)
    rows = monthly_rows or (
        active_bookings.with_entities(Booking.service, func.count(Booking.id).label("booking_count"))
        .group_by(Booking.service)
        .order_by(func.count(Booking.id).desc(), Booking.service.asc())
        .all()
    )
    total_bookings = sum(count for _, count in rows)
    monthly_top_services = [
        {
            "name": service or "خدمة غير محددة",
            "count": count,
            "percentage": round((count / total_bookings) * 100, 1) if total_bookings else 0,
        }
        for service, count in rows
    ]
    return {
        "monthly_top_services": monthly_top_services,
        "top_monthly_service": monthly_top_services[0] if monthly_top_services else None,
        "monthly_analytics_uses_current_month": using_monthly_data,
        "monthly_analytics_period": (
            f"{month_start.year:04d}-{month_start.month:02d}"
            if using_monthly_data
            else "الإجمالي"
        ),
    }
