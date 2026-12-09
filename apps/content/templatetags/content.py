from django import template

from apps.content.texts import get_text

register = template.Library()


@register.simple_tag
def site_text(key):
    """Editable text for `key`; plain text, escaped by the template engine."""
    return get_text(key)
