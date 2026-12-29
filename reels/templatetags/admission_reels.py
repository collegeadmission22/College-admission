from django import template
from reels.models import Reel
register=template.Library()
@register.inclusion_tag("reels/strip.html")
def reel_strip(kind="home", obj=None):
    items=Reel.objects.filter(published=True)
    if kind=="home":
        items=items.filter(featured=True)
        heading="Featured Admission Reels"
    elif kind=="course" and obj is not None:
        items=items.filter(courses=obj)
        heading=f"{obj.name} Reels"
    elif kind=="college" and obj is not None:
        items=items.filter(colleges=obj)
        heading=f"{obj.name} Videos"
    elif kind=="category" and obj:
        items=items.filter(category__iexact=obj)
        heading=f"{obj} Reels"
    else:
        items=items.none()
        heading="Admission Reels"
    return {"strip_reels":items.prefetch_related("courses","colleges")[:10],"heading":heading}


@register.simple_tag
def catalog_url(route, obj):
    from django.urls import NoReverseMatch, reverse
    from django.utils.http import url_has_allowed_host_and_scheme
    getter = getattr(obj, "get_absolute_url", None)
    if callable(getter):
        try:
            path = getter()
            if path and path.startswith("/") and url_has_allowed_host_and_scheme(path, allowed_hosts=set()):
                return path
        except NoReverseMatch:
            pass
    for arg in (getattr(obj, "seo_slug", None), getattr(obj, "slug", None), obj.pk):
        if arg:
            try:
                return reverse(route, args=[arg])
            except NoReverseMatch:
                continue
    return reverse("reels:index")
