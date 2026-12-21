from django import template
from django.utils.html import format_html

register = template.Library()


@register.simple_tag
def icon(name):
    return format_html(
        '<svg aria-hidden="true" class="ico"><use href="/static/icons.svg#{}"></use></svg>',
        name,
    )
