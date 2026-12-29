from django.urls import path
from . import views

app_name = "guides"
urlpatterns = [
    path("sitemap.xml", views.article_sitemap, name="sitemap"),
    path("", views.guides, name="index"),
    path("<slug:slug>/", views.guide, name="detail"),
]
