from urllib.parse import urlencode

from django.contrib import admin
from django.conf import settings
from .models import Answer, ChannelPost, Reel


class AnswerInline(admin.StackedInline):
    model = Answer
    extra = 0


def campaign_url(post):
    if not post.reel_id or not post.channel:
        return ""
    origin = getattr(settings, "REELS_SITE_ORIGIN", "https://collegeadmission.co.in")
    return origin.rstrip("/") + post.reel.get_absolute_url() + "?" + urlencode({
        "utm_source":post.channel, "utm_medium":"organic_social", "utm_campaign":post.reel.slug})


class ChannelInline(admin.StackedInline):
    model = ChannelPost
    extra = 0
    readonly_fields = ("campaign_url",)
    campaign_url = staticmethod(campaign_url)


@admin.register(ChannelPost)
class ChannelAdmin(admin.ModelAdmin):
    list_display = ("reel", "channel", "planned_for", "visible")
    list_filter = ("channel", "visible", "planned_for")
    search_fields = ("reel__title", "caption")
    readonly_fields = ("campaign_url",)
    campaign_url = staticmethod(campaign_url)


@admin.register(Reel)
class ReelAdmin(admin.ModelAdmin):
    list_display = ("title","category","upload_date","published","featured","display_order")
    list_filter = ("category","published","featured")
    search_fields = ("title","youtube_url","courses__name","colleges__name")
    prepopulated_fields = {"slug":("title",)}
    raw_id_fields = ("courses","colleges")
    list_per_page = 50
    inlines = [AnswerInline, ChannelInline]
