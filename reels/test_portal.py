"""Exercise the upgraded portal paths with isolated fixtures, without a network or AWS account."""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import StringIO
from datetime import date
from xml.etree import ElementTree
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.template import engines
from django.urls import reverse
from admissions.models import Course
from .models import Answer, ChannelPost, Reel
from .management.commands.import_admission_reels import DATA


class PortalRehearsal(TestCase):
    def test_portal_templates_and_legacy_metadata(self):
        from prepare_portal_reels import transform
        with TemporaryDirectory() as d:
            root = Path(d)
            source = {
                "templates/base.html": """{% load static %}<head>{% include 'admissions/_unified_quick_enquiry.html' %}{% include 'admissions/_seo_head.html' %}</head>
                    <a href="{% url 'contact' %}">Contact</a>
                    {% block content %}{% endblock %}
                    <div data-auto-open="{{ portal_settings.auto_open_popup|yesno:'true,false' }}"></div>""",
                "templates/admissions/_app_navigation.html": """<a href="{% url 'contact' %}">Contact</a>""",
                "templates/admissions/home.html": """{% extends 'base.html' %}{% block content %}<section id="courses"></section><section class="hp-soft"><div class="container hp-block" id="colleges"></div></section>{% endblock %}""",
                "templates/admissions/_unified_quick_enquiry.html": '<script src="/test.js?v=20261029a"></script>',
                "config/urls.py": 'urlpatterns=[path("", include("admissions.urls"))]',
                "admissions/unified_quick_enquiry.py": "def test():\n    if consent:\n        lead = _save_public_lead(form, 'Website')",
                "static/js/unified-quick-enquiry.js": "var data=new FormData(form);",
            }
            for kind, standard in [('course','course_detail_before_cse7_final'),('college','college_detail_standard')]:
                source["templates/admissions/"+kind+"_detail.html"]="{% include 'admissions/"+standard+".html' %}"
                source["templates/admissions/"+standard+".html"]="{% include 'admissions/_seo_answers.html' %}"
            for name, text in source.items():
                path=root/name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(text)
            changes=transform(root)
            for name in changes:
                self.assertEqual((root/name).read_text(),source[name])
            templates = {k[len("templates/"):]:v for k,v in changes.items() if k.endswith(".html")}
            templates["admissions/_seo_head.html"]="<title>Existing website title</title>"
            templates["admissions/_seo_answers.html"]="<div>Existing answers</div>"
            with override_settings(TEMPLATES=[{"BACKEND":"django.template.backends.django.DjangoTemplates",
                     "OPTIONS":{"context_processors":["django.template.context_processors.request"],
                     "loaders":[("django.template.loaders.locmem.Loader",templates),
                                "django.template.loaders.app_directories.Loader"]}}]):
                for name in templates:
                    engines["django"].get_template(name)
                home=engines["django"].get_template("admissions/home.html").render({})
                self.assertIn("Existing website title",home)
                self.assertNotIn("Latest Admission Reels",home)
                for url in ["/reels/","/blog/"]:
                    page=self.client.get(url)
                    self.assertContains(page,"<title>",count=1)
                    self.assertContains(page,'rel="canonical"',count=1)
                    self.assertNotContains(page,"Existing website title")
                    self.assertContains(page,'unified.js')
            (root/'templates/base.html').write_text('unexpected')
            with self.assertRaises(ValueError):
                transform(root)

    def test_full_draft_to_public_journey(self):
        with TemporaryDirectory() as d, override_settings(MEDIA_ROOT=d):
            path=Path(d)/'admission_reels'
            path.mkdir()
            for key,name,category,*_ in DATA:
                Course.objects.create(name=name, category=category)
                for ext in ('jpg','mp4'):
                    (path/f'{key}-2027.{ext}').touch()
            for _ in range(2):
                call_command('import_admission_reels','--upload-date',date.today().isoformat(),stdout=StringIO())
            self.assertEqual((Reel.objects.count(),Answer.objects.count(),ChannelPost.objects.count()),(8,24,48))
            self.assertEqual(Reel.objects.filter(courses=None).count(),0)
            for post in ChannelPost.objects.all():
                post.full_clean()
            self.assertFalse(Reel.objects.filter(published=True).exists())
            for reel in Reel.objects.all():
                self.assertEqual(self.client.get(reel.get_absolute_url()).status_code,404)
            Reel.objects.update(published=True)
            for reel in Reel.objects.all():
                self.assertContains(self.client.get(reel.get_absolute_url()),reel.media_url)
                self.assertContains(self.client.get(reverse('guides:detail',args=[reel.slug])),reel.title)
                course_page=self.client.get(reverse('course_detail',args=[reel.courses.get().pk]))
                self.assertContains(course_page,reel.get_absolute_url())
            for path in ['/reels/video-sitemap.xml','/blog/sitemap.xml']:
                self.assertEqual(len(ElementTree.fromstring(self.client.get(path).content)),8)

    def test_guides_without_media(self):
        from .campaigns import campaign_url
        call_command("import_admission_reels","--guides-only","--upload-date",date.today().isoformat(),stdout=StringIO())
        self.assertEqual(Reel.objects.filter(guide_only=True,published=False).count(),8)
        Reel.objects.update(published=True)
        home=self.client.get("/")
        self.assertNotContains(home,"Latest Admission Reels")
        self.assertContains(home,'href="/blog/">Blog</a>')
        self.assertNotContains(home,'href="/reels/">Reels</a>')
        self.assertEqual(len(ElementTree.fromstring(self.client.get("/reels/video-sitemap.xml").content)),0)
        self.assertEqual(len(ElementTree.fromstring(self.client.get("/blog/sitemap.xml").content)),8)
        for obj in Reel.objects.all():
            self.assertEqual(self.client.get(obj.get_absolute_url()).status_code,404)
            page=self.client.get(obj.campaign_path)
            self.assertContains(page, "data-ca-cost")
            self.assertNotContains(page, "Watch the reel")
            self.assertNotContains(page, "og:image")
            self.assertIn(obj.campaign_path,campaign_url(obj.posts.first()))
