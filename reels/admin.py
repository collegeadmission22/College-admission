from .campaigns import campaign_url

from django.contrib import admin

from .models import Answer, ChannelPost, Reel


class AnswerInline(admin.StackedInline):
    model = Answer
    extra = 0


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
    list_display = ("title","category","upload_date","guide_only","published","featured","display_order")
    list_filter = ("category","published","featured")
    search_fields = ("title","youtube_url","courses__name","colleges__name")
    prepopulated_fields = {"slug":("title",)}
    raw_id_fields = ("courses","colleges")
    list_per_page = 50
    inlines = [AnswerInline, ChannelInline]
