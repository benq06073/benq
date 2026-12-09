from django.db.models import Avg, Count

from apps.orders.forms import ReviewForm
from apps.orders.models import SellerReview


def seller_rating_summary(seller):
    """Average rating and review count for one seller. Average is None without reviews."""
    data = SellerReview.objects.filter(seller=seller, is_visible=True).aggregate(avg=Avg("rating"), count=Count("id"))
    average = data["avg"]
    return {
        "average": average,
        # Pre-formatted so the template only converts digits and never depends on locale decimals.
        "average_text": f"{average:.1f}" if average is not None else "",
        "count": data["count"],
    }


def recent_seller_reviews(seller, limit=5):
    """Latest reviews that have a written comment. Buyer identity is never exposed."""
    return list(SellerReview.objects.filter(seller=seller, is_visible=True).exclude(comment="")[:limit])


def order_seller_rows(order):
    """Group a paid order's items by seller, with each seller's review or an empty form."""
    reviews = {review.seller_id: review for review in order.reviews.all()}
    rows = {}
    for item in order.items.all():
        if item.seller_id is None:
            continue
        row = rows.setdefault(
            item.seller_id,
            {"seller": item.seller, "items": [], "review": reviews.get(item.seller_id)},
        )
        row["items"].append(item)
    result = []
    for row in rows.values():
        shop = row["seller"].owned_shop()
        row["label"] = shop.name if shop else "فروشنده شخصی"
        row["form"] = None if row["review"] else ReviewForm()
        result.append(row)
    return result
