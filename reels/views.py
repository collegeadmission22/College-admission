import json
from xml.etree.ElementTree import Element, SubElement, tostring, register_namespace
from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, get_object_or_404
from django.views.decorators.http import require_safe
from .models import Reel, ChannelPost

def source_suffix(request):
    channel = request.GET.get("utm_source","").lower()
    return "?utm_source=" + channel if channel in ChannelPost.CHANNELS else ""

def public_entries():
    return Reel.objects.filter(published=True)
def available():
    return public_entries().filter(guide_only=False)
def absolute(path):
    if path.startswith("https://"): return path
    return getattr(settings,"REELS_SITE_ORIGIN","https://collegeadmission.co.in").rstrip("/") + path
def safe_json(value):
    return json.dumps(value, ensure_ascii=True).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")

@require_safe
def index(request):
    category = request.GET.get("category","").strip()[:40]
    q = request.GET.get("q","").strip()[:150]
    reels = available().prefetch_related("courses","colleges")
    if category: reels = reels.filter(category=category)
    if q: reels = reels.filter(Q(title__icontains=q)|Q(description__icontains=q)|Q(courses__name__icontains=q)|Q(colleges__name__icontains=q)).distinct()
    page = Paginator(reels, 36).get_page(request.GET.get("page",1))
    canonical = absolute("/reels/")
    if page.number > 1: canonical += f"?page={page.number}"
    return render(request,"reels/index.html",{"reels":page.object_list,"page_obj":page,"selected_category":category,"q":q,"categories":Reel.CATEGORIES,"canonical":canonical})

@require_safe
def watch(request,slug):
    reel = get_object_or_404(available().prefetch_related("courses","colleges"),slug=slug)
    previous = available().filter(Q(display_order__lt=reel.display_order)|Q(display_order=reel.display_order,upload_date__gt=reel.upload_date)|Q(display_order=reel.display_order,upload_date=reel.upload_date,pk__gt=reel.pk)).order_by("-display_order","upload_date","pk").first()
    next_reel = available().filter(Q(display_order__gt=reel.display_order)|Q(display_order=reel.display_order,upload_date__lt=reel.upload_date)|Q(display_order=reel.display_order,upload_date=reel.upload_date,pk__lt=reel.pk)).first()
    schema = {"@context":"https://schema.org","@type":"VideoObject","name":reel.title,"description":reel.description,
        "thumbnailUrl":[absolute(reel.poster_url)],"uploadDate":reel.upload_date.isoformat(),"duration":reel.duration_iso,
        "url":absolute(reel.get_absolute_url())}
    if reel.video_file:
        schema["contentUrl"] = absolute(reel.media_url)
    else:
        schema["embedUrl"] = reel.embed_url
    return render(request,"reels/watch.html",{"reel":reel,
        "source_suffix":source_suffix(request),
        "links":reel.posts.filter(visible=True).exclude(live_url=""),
        "poster":absolute(reel.poster_url),"previous":previous,"next_reel":next_reel,"schema":safe_json(schema),"canonical":absolute(reel.get_absolute_url())})

@require_safe
def sitemap(request):
    ns="http://www.sitemaps.org/schemas/sitemap/0.9"; vn="http://www.google.com/schemas/sitemap-video/1.1"
    register_namespace("",ns); register_namespace("video",vn)
    root=Element("{"+ns+"}urlset")
    for reel in available().iterator():
        u=SubElement(root,"{"+ns+"}url"); SubElement(u,"{"+ns+"}loc").text=absolute(reel.get_absolute_url())
        v=SubElement(u,"{"+vn+"}video")
        for key,val in {"thumbnail_loc":absolute(reel.poster_url),"title":reel.title,"description":reel.description,("content_loc" if reel.video_file else "player_loc"):(absolute(reel.media_url) if reel.video_file else reel.embed_url),"duration":str(reel.duration_seconds),"publication_date":reel.upload_date.isoformat()}.items():
            SubElement(v,"{"+vn+"}"+key).text=val
    return HttpResponse(tostring(root, encoding="utf-8", xml_declaration=True), content_type="application/xml")


@require_safe
def guides(request):
    return render(request, "reels/guides.html", {
        "items":public_entries().exclude(article=""), "canonical":absolute(request.path)})


@require_safe
def guide(request, slug):
    reel = get_object_or_404(public_entries().exclude(article=""), slug=slug)
    canonical = absolute(request.path)
    poster = "" if reel.guide_only else absolute(reel.poster_url)
    schema = {"@context":"https://schema.org", "@type":"Article",
              "headline":reel.title, "mainEntityOfPage":canonical,
              "publisher":{"@type":"Organization","name":"College Admission"},
              "description":reel.article[:155], "url":canonical}
    if poster: schema["image"]=[poster]
    return render(request,"reels/guide.html",{"reel":reel,"canonical":canonical,
                  "poster":poster,"source_suffix":source_suffix(request),"schema":safe_json(schema)})


@require_safe
def article_sitemap(request):
    from django.urls import reverse
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    root = Element("urlset", xmlns=ns)
    for slug in public_entries().exclude(article="").values_list("slug", flat=True).iterator():
        SubElement(SubElement(root,"url"),"loc").text = absolute(reverse("guides:detail",args=[slug]))
    return HttpResponse(tostring(root, encoding="utf-8",xml_declaration=True),content_type="application/xml")
