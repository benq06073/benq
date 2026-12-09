from apps.panel.views.audit import audit_list  # noqa: F401
from apps.panel.views.content import (  # noqa: F401
    banner_create,
    banner_delete,
    banner_edit,
    banner_list,
    banner_toggle,
    site_texts,
)
from apps.panel.views.coupons import coupon_create, coupon_delete, coupon_edit, coupon_list, coupon_toggle  # noqa: F401
from apps.panel.views.dashboard import dashboard  # noqa: F401
from apps.panel.views.inventory import inventory_bulk, inventory_list, inventory_update  # noqa: F401
from apps.panel.views.orders import order_action, order_detail, order_list  # noqa: F401
from apps.panel.views.payments import payment_detail, payment_list, payment_verify  # noqa: F401
from apps.panel.views.products import (  # noqa: F401
    product_action,
    product_create,
    product_delete,
    product_edit,
    product_images,
    product_list,
)
from apps.panel.views.reports import report_export, report_export_excel, report_view  # noqa: F401
from apps.panel.views.reviews import review_action, review_list  # noqa: F401
from apps.panel.views.users import shop_list, shop_status, user_action, user_detail, user_list  # noqa: F401
