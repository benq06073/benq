from apps.orders.models import CartItem


def cart_summary(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"cart_count": 0}
    return {"cart_count": CartItem.objects.filter(user=user).count()}
