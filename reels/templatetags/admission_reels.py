from django import template
from reels.models import Reel
register=template.Library()
@register.inclusion_tag("reels/strip.html")
def reel_strip(kind="home", obj=None):
    items=Reel.objects.filter(published=True,guide_only=False)
    if kind=="home":
        items=items.filter(featured=True).order_by("-upload_date","display_order","-pk")
        heading="Latest Admission Reels"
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
    return {"selected_course":obj if kind=="course" else None,
            "selected_college":obj if kind=="college" else None,
            "strip_reels":items.prefetch_related("courses","colleges")[:10],"heading":heading}


@register.simple_tag
def catalog_url(route, obj):
    from django.urls import NoReverseMatch, reverse
    from django.utils.http import url_has_allowed_host_and_scheme
    try:
        from admissions.named_urls import item_path
    except ImportError:
        item_path = None
    if item_path and route in ("course_detail","college_detail"):
        path = item_path(obj, route.split("_")[0])
        if path and path.startswith("/") and url_has_allowed_host_and_scheme(path, allowed_hosts=set()):
            return path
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


@register.simple_tag(takes_context=True)
def reel_navigation(context):
    # Desktop and mobile navigation may render in separate includes.
    request = context.get("request")
    if request is not None and hasattr(request, "_admission_navigation"):
        return request._admission_navigation
    from django.db.models import Count, Q
    state = Reel.objects.filter(published=True).aggregate(
        videos=Count("pk",filter=Q(guide_only=False)), guides=Count("pk", filter=~Q(article="")))
    if request is not None:
        request._admission_navigation = state
    return state


@register.inclusion_tag("reels/detail_videos.html")
def detail_videos(kind, obj):
    """Standalone course and college documents have their own CSS and enquiry controls."""
    field = {"course": "courses", "college": "colleges"}.get(kind)
    if not field or not getattr(obj, "pk", None):
        return {}
    items = Reel.objects.filter(published=True, guide_only=False, **{field:obj}).order_by(
        "-upload_date", "display_order", "-pk")[:8]
    return {"items":items, "subject":obj.name}
