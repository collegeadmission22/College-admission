"""Editorial workflow. No provider tokens, posting or student records."""
import csv
from urllib.parse import urlencode
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe
from .models import ChannelPost


def campaign_url(post):
    if not post.reel_id or not post.channel:
        return ""
    origin = getattr(settings, "REELS_SITE_ORIGIN", "https://collegeadmission.co.in")
    return origin.rstrip("/") + post.reel.get_absolute_url() + "?" + urlencode({
        "utm_source": post.channel, "utm_medium": "organic_social",
        "utm_campaign": post.reel.slug, "utm_content": f"post-{post.pk or 'draft'}"})


def cell(value):
    value = str(value or "")
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\r","\n","\t")) else value


@require_safe
def studio(request):
    if not request.user.is_staff or not request.user.has_perms(
            ["reels.view_channelpost", "reels.view_reel"]):
        raise PermissionDenied
    posts = ChannelPost.objects.select_related("reel").order_by("planned_for","reel_id","channel","pk")
    channel = request.GET.get("channel", "")
    if channel in ChannelPost.CHANNELS:
        posts = posts.filter(channel=channel)
    else:
        channel = ""
    q = request.GET.get("q","").strip()[:100]
    if q:
        posts = posts.filter(reel__title__icontains=q)
    now = timezone.now()
    groups = {
        "draft": posts.filter(live_url="", planned_for=None),
        "planned": posts.filter(live_url="", planned_for__gt=now),
        "due": posts.filter(live_url="", planned_for__lte=now),
        "linked": posts.exclude(live_url=""),
    }
    stage = request.GET.get("stage","")
    selected = groups.get(stage,posts)
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="admission-campaigns.csv"'
        response.write("\ufeff")
        out = csv.writer(response)
        out.writerow(["Course","Platform","Planned (ISO)","Caption","Website published","Campaign link","Recorded post"])
        for p in selected.iterator():
            out.writerow([cell(p.reel.title),p.get_channel_display(),
                p.planned_for.isoformat() if p.planned_for else "",cell(p.caption),
                p.reel.published,campaign_url(p) if p.reel.published else "",cell(p.live_url)])
        return response
    page = Paginator(selected, 12).get_page(request.GET.get("page"))
    for p in page:
        p.campaign = campaign_url(p) if p.reel.published else ""
    return render(request,"reels/studio.html",{
        "page":page,"channels":ChannelPost.CHANNELS.items(),"channel":channel,
        "stage":stage,"q":q,"totals":[(k,v.count()) for k,v in groups.items()],
        "query":urlencode({"q":q,"channel":channel,"stage":stage})})
