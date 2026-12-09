from django import template
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

# Stroke icons (24x24) for the sidebar. Constants only; no user data is interpolated here.
ICONS = {
    "grid": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
    "box": '<path d="M21 8 12 3 3 8v8l9 5 9-5V8Z"/><path d="m3 8 9 5 9-5"/><path d="M12 13v8"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/>',
    "chart": '<path d="M3 3v18h18"/><path d="M8 17v-5"/><path d="M13 17V8"/><path d="M18 17v-8"/>',
    "tag": '<path d="M12.6 2.6 21.4 11.4a2 2 0 0 1 0 2.8l-7.2 7.2a2 2 0 0 1-2.8 0L2.6 12.6A2 2 0 0 1 2 11.2V4a2 2 0 0 1 2-2h7.2a2 2 0 0 1 1.4.6Z"/><circle cx="7.5" cy="7.5" r="1.2"/>',
    "phone": '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M12 18h.01"/>',
    "stack": '<path d="m12 2 10 5-10 5L2 7l10-5Z"/><path d="m2 17 10 5 10-5"/><path d="m2 12 10 5 10-5"/>',
    "star": '<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21 7 14.2 2 9.3l6.9-1L12 2Z"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.9"/><path d="M16 3.1a4 4 0 0 1 0 7.8"/>',
    "store": '<path d="M3 9.5 4.6 3h14.8L21 9.5"/><path d="M3 9.5h18"/><path d="M5 9.5V21h14V9.5"/><path d="M9 21v-6h6v6"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/>',
    "text": '<path d="M4 6h16"/><path d="M4 12h16"/><path d="M4 18h10"/>',
    "list": '<path d="M8 6h13"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M3.5 6h.01"/><path d="M3.5 12h.01"/><path d="M3.5 18h.01"/>',
}


@register.simple_tag(takes_context=True)
def nav_link(context, url_name, label, names="", icon=""):
    """Sidebar link, highlighted when the current URL name is the target or one of `names` (comma separated)."""
    request = context["request"]
    current = request.resolver_match.url_name if request.resolver_match else ""
    own = url_name.split(":", 1)[-1]
    active = current == own or current in {name.strip() for name in names.split(",") if name.strip()}
    svg = ""
    if icon in ICONS:
        svg = format_html(
            '<svg class="pn-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{}</svg>',
            mark_safe(ICONS[icon]),
        )
    return format_html(
        '<a class="{}" href="{}"{} title="{}">{}<span class="pn-nav-label">{}</span></a>',
        "is-active" if active else "",
        reverse(url_name),
        format_html(' aria-current="page"') if active else "",
        label,
        svg,
        label,
    )


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None
