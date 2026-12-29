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
