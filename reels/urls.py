from django.urls import path
from . import views
app_name="reels"
urlpatterns=[
    path("", views.index, name="index"),
    path("video-sitemap.xml", views.sitemap, name="sitemap"),
    path("<slug:slug>/",views.watch,name="watch"),
]
