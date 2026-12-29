from .media_import import upload
from django.views.decorators.cache import never_cache
from .campaigns import studio
from django.urls import path
from . import views
app_name="reels"
urlpatterns=[
    path("staff/media/",never_cache(upload),name="media_import"),
    path("staff/campaigns/",never_cache(studio),name="studio"),
    path("", views.index, name="index"),
    path("video-sitemap.xml", views.sitemap, name="sitemap"),
    path("<slug:slug>/",views.watch,name="watch"),
]
