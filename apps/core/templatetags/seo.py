from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from apps.core.seo import json_ld_dumps

register = template.Library()


@register.simple_tag(takes_context=True)
def json_ld(context, data):
    """
    Render a Python dict/list as a single JSON-LD script tag.

    JSON is escaped so '</script>' cannot break out of the tag. Nonce is applied
    when CSP middleware provides one so enforcement mode can allow the tag.
    """
    if not data:
        return ""
    nonce = context.get("csp_nonce") or ""
    if not nonce:
        request = context.get("request")
        nonce = getattr(request, "csp_nonce", "") if request is not None else ""
    body = json_ld_dumps(data)
    if nonce:
        return mark_safe(
            f'<script type="application/ld+json" nonce="{escape(nonce)}">{body}</script>'
        )
    return mark_safe(f'<script type="application/ld+json">{body}</script>')


@register.simple_tag
def absolute_static(path):
    from apps.core.seo import absolute_url
    from django.templatetags.static import static

    return absolute_url(static(path))
