from datetime import date
import json,re
from django.test import TestCase,Client
from django.core.exceptions import ValidationError
from django.urls import reverse
from admissions.models import Course,College,Lead,LeadActivity
from .models import Reel,youtube_id
class ReelIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.course=Course.objects.create(name="Test B.Tech",category="Engineering")
        cls.college=College.objects.create(name="Test College",active=True)
        cls.reel=Reel.objects.create(title="Engineering admissions test",slug="engineering-test",category="Engineering",description="Recorded example </script>",youtube_url="https://www.youtube.com/shorts/Abc123Def45",upload_date=date(2026,1,1),duration_seconds=30,published=True,featured=True)
        cls.reel.courses.add(cls.course);cls.reel.colleges.add(cls.college)
        Reel.objects.create(title="Draft video test",slug="draft",category="Law",description="Draft",youtube_url="Abc123Def45",upload_date=date(2026,1,1),duration_seconds=30)
    def test_url_validation(self):
        self.assertEqual(youtube_id("https://youtu.be/Abc123Def45"),"Abc123Def45")
        for url in ["https://youtube.com.evil.test/shorts/Abc123Def45","https://youtube.com@evil.test/watch?v=Abc123Def45","javascript:alert(1)","https://youtube.com/watch?v=bad"]:
            with self.assertRaises(ValidationError):youtube_id(url)
    def test_index_filters_and_hidden_drafts(self):
        response=self.client.get("/reels/")
        self.assertContains(response,self.reel.title)
        self.assertNotContains(response,"Draft video test")
        self.assertNotContains(self.client.get("/reels/?category=Law"),self.reel.title)
        self.assertContains(self.client.get("/reels/?q=Test+B.Tech"),self.reel.title)
        self.assertEqual(self.client.get("/reels/draft/").status_code,404)
    def test_existing_home_course_and_college(self):
        for path in ["/",reverse("course_detail",args=[self.course.pk]),reverse("college_detail",args=[self.college.pk])]:
            response=self.client.get(path)
            self.assertContains(response,self.reel.title)
            self.assertContains(response,'data-reel-slug="engineering-test"')
    def test_existing_crm_and_referral(self):
        payload={"name":"Example User","phone":"9876543210","course":self.course.pk,"consent":"on","lead_source":"YouTube","reel_slug":self.reel.slug}
        url=reverse("quick_apply")
        self.assertEqual(self.client.post(url,payload).status_code,302)
        lead=Lead.objects.get(phone="9876543210")
        self.assertEqual(lead.course_id,self.course.pk)
        self.assertEqual(lead.source,"YouTube")
        self.assertTrue(LeadActivity.objects.filter(lead=lead,description__contains=self.reel.slug).exists())
        self.client.post(url,{**payload,"lead_source":"Referral"})
        lead.refresh_from_db()
        self.assertEqual(Lead.objects.count(),1)
        self.assertEqual(lead.source,"Referral")
        self.assertTrue(LeadActivity.objects.filter(lead=lead,description__contains="Business partner").exists())
        self.assertEqual(Client(enforce_csrf_checks=True).post(url,payload).status_code,403)
    def test_watch_seo(self):
        response=self.client.get(self.reel.get_absolute_url())
        self.assertContains(response,self.reel.embed_url)
        schema=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',response.content.decode()).group(1))
        self.assertEqual(schema["description"],"Recorded example </script>")
        self.assertEqual(schema["duration"],"PT30S")
        sitemap=self.client.get("/reels/video-sitemap.xml")
        self.assertContains(sitemap,"video:player_loc")
        self.assertNotContains(sitemap,"/reels/draft/")

    def test_offsite_post_link_validation(self):
        from .models import ChannelPost
        p = ChannelPost(reel=self.reel, channel="instagram", caption="Test", visible=True)
        for value in ["", "https://instagram.com.evil.test/x", "http://instagram.com/x"]:
            p.live_url=value
            with self.assertRaises(ValidationError):
                p.full_clean()
        p.live_url="https://www.instagram.com/reel/example/"
        p.full_clean()
        p.save()
        self.assertContains(self.client.get(self.reel.get_absolute_url()),p.live_url)
        p.visible=False
        p.save()
        self.assertNotContains(self.client.get(self.reel.get_absolute_url()),p.live_url)

    def test_media_and_guide(self):
        from .models import Answer
        r=self.reel
        r.video_file="admission_reels/test.mp4"
        r.poster_file="admission_reels/test.jpg"
        r.article="Review your course choices"
        r.youtube_url=""
        r.full_clean()
        r.save()
        Answer.objects.create(reel=r,question="Eligibility?",answer="Check the official notice.")
        response=self.client.get(r.get_absolute_url())
        self.assertContains(response,'<video controls')
        self.assertContains(response,'contentUrl')
        self.assertContains(response,'Check the official notice.')
        self.assertContains(self.client.get("/reels/video-sitemap.xml"),"video:content_loc")
        self.assertContains(self.client.get("/blog/engineering-test/"),r.article)
        r.published=False
        r.save()
        self.assertEqual(self.client.get("/blog/engineering-test/").status_code,404)
        self.assertNotContains(self.client.get("/blog/"),r.title)
        r.video_file="../x.mp4"
        with self.assertRaises(ValidationError):r.full_clean()

    def test_crm_channel(self):
        payload={"name":"Example User","phone":"9876543210","course":self.course.pk,
                 "consent":"on","lead_source":"Website","reel_slug":self.reel.slug,"reel_channel":"instagram"}
        self.client.post(reverse("quick_apply"),payload)
        self.assertEqual(Lead.objects.get().source,"Instagram")
        self.assertTrue(LeadActivity.objects.filter(description__contains="channel: instagram").exists())

    def test_import_is_idempotent(self):
        from unittest.mock import patch
        from django.core.management import call_command
        from io import StringIO
        from .models import ChannelPost
        with patch("reels.management.commands.import_admission_reels.default_storage.exists",return_value=True):
            for _ in range(2):
                call_command("import_admission_reels","--upload-date","2026-01-01",stdout=StringIO())
        self.assertEqual(ChannelPost.objects.count(),48)
        self.assertEqual(Reel.objects.filter(published=True).count(),1)

    def test_editor(self):
        from django.contrib.auth import get_user_model
        user=get_user_model().objects.create_superuser(username="editor",email="editor@example.com")
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse("admin:reels_reel_change",args=[self.reel.pk])),"Channel posts")

    def test_studio_permissions(self):
        from django.contrib.auth import get_user_model
        url = reverse("reels:studio") + "?export=csv"
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(get_user_model().objects.create_user(username="staff",is_staff=True))
        self.assertEqual(self.client.get(url).status_code,403)

    def test_studio_export(self):
        from django.contrib.auth import get_user_model
        from .models import ChannelPost
        self.client.force_login(get_user_model().objects.create_superuser(username="ed"))
        url = reverse("reels:studio")
        p = ChannelPost.objects.create(reel=self.reel,channel="instagram",caption="=1+1")
        ChannelPost.objects.create(reel=Reel.objects.get(slug="draft"),channel="google",caption="private copy")
        r = self.client.get(url)
        self.assertContains(r,"Link available after publication")
        self.assertIn("no-store",r["Cache-Control"])
        csv = self.client.get(url,{"export":"csv","channel":"instagram","stage":"draft"})
        self.assertContains(csv,"'=1+1")
        self.assertContains(csv,f"utm_content=post-{p.pk}")
        self.assertNotContains(csv,"private copy")
        self.assertNotContains(self.client.get(url,{"export":"csv"}),"/reels/draft/")

    def test_guide_traffic_and_search(self):
        self.reel.article="How to compare fees </script>"
        self.reel.save()
        url=reverse("guides:detail",args=[self.reel.slug])
        r=self.client.get(url+"?utm_source=instagram&phone=private")
        self.assertContains(r,'href="/reels/engineering-test/?utm_source=instagram"')
        self.assertContains(r,'data-ca-cost')
        self.assertNotContains(r,'phone=private')
        self.assertContains(self.client.get(self.reel.get_absolute_url()+"?utm_source=google"),url+"?utm_source=google")
        self.assertNotContains(self.client.get(url+"?utm_source=bad"),"utm_source=bad")
        schema=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',r.content.decode()).group(1))
        self.assertEqual(schema["@type"],"Article")
        self.assertEqual(schema["description"],self.reel.article)
        data=self.client.get(reverse("guides:sitemap"))
        self.assertContains(data,url)
        self.assertNotContains(data,"/draft/")

    def test_home_order_and_draft_visibility(self):
        home = self.client.get("/").content.decode()
        self.assertLess(home.index('id="courses"'), home.index("Latest Admission Reels"))
        self.assertLess(home.index("Latest Admission Reels"), home.index('id="colleges"'))
        self.assertIn('href="/reels/">Reels</a>', home)
        self.assertNotIn('href="/blog/">Blog</a>', home)
        self.reel.article = "Reviewed guide"
        self.reel.save()
        self.assertContains(self.client.get("/"), 'href="/blog/">Blog</a>')
        self.reel.published = False
        self.reel.save()
        hidden = self.client.get("/")
        self.assertNotContains(hidden, "Latest Admission Reels")
        self.assertNotContains(hidden, 'href="/reels/">Reels</a>')
        self.assertNotContains(hidden, 'href="/blog/">Blog</a>')

    def test_unified_attribution(self):
        from .attribution import record_reel
        payload={"name":"Test","phone":"9999999911","consent":"on","course":self.course.pk}
        self.client.post(reverse("quick_apply"),payload)
        lead=Lead.objects.get(phone=payload["phone"])
        count=LeadActivity.objects.count()
        record_reel(lead,{"reel_slug":"draft"})
        record_reel(lead,{})
        self.assertEqual(count,LeadActivity.objects.count())
        record_reel(lead,{"reel_slug":self.reel.slug,"reel_channel":"instagram","reel_intent":"Referral"})
        self.assertEqual(Lead.objects.count(),1)
        self.assertTrue(LeadActivity.objects.filter(lead=lead,description__contains="channel: instagram; intent: Business partner").exists())

    def test_catalogue_named_routes(self):
        from unittest.mock import patch,Mock
        from .templatetags.admission_reels import catalog_url
        routes=Mock()
        routes.item_path.return_value="/courses/engineering-1/"
        with patch.dict("sys.modules",{"admissions.named_urls":routes}):
            self.assertEqual(catalog_url("course_detail",self.course),"/courses/engineering-1/")
            routes.item_path.return_value="//foreign.example/"
            self.assertEqual(catalog_url("course_detail",self.course),reverse("course_detail",args=[self.course.pk]))

    def test_detail_adapter_keeps_popup_and_script_intact(self):
        from prepare_portal_reels import detail_changes
        from django.template import Template,Context
        files = {}
        prefix="templates/admissions/"
        standard = "{% include 'admissions/_seo_answers.html' %}"
        for kind,last in [('course','course_detail_before_cse7_final'),('college','college_detail_standard')]:
            files[prefix+kind+"_detail.html"]="".join(
                "{% include 'admissions/"+part+".html' %}" for part in (last,kind+"_standalone",kind+"_popup_shell"))
            files[prefix+kind+"_standalone.html"]='{% verbatim %}<body><div id="root"></div><script>let x="{{ literal }}"</script></body>{% endverbatim %}'
            files[prefix+last+".html"]=standard
        updated=detail_changes(files.__getitem__)
        self.assertEqual(len(updated),4)
        for kind,obj in [("course",self.course),("college",self.college)]:
            page=Template(updated[prefix+kind+"_standalone.html"]).render(Context({kind:obj}))
            self.assertIn('let x="{{ literal }}"',page)
            self.assertEqual(page.count('class="ca-related-media"'),1)
            self.assertIn(self.reel.get_absolute_url(),page)
            self.assertNotIn("data-open-apply",page)
            self.assertLess(page.index('id="root"'),page.index('class="ca-related-media"'))
        self.assertIn("reel_strip 'college' college",updated[prefix+"college_detail_standard.html"])
        self.assertIn("reel_strip 'course' course",updated[prefix+"course_detail_before_cse7_final.html"])

    def test_mapped_detail_and_selection(self):
        from django.template import Template,Context
        course=Course.objects.create(name="Second course",category="Engineering")
        college=College.objects.create(name="Second college",active=True)
        for kind,obj in [("course",course),("college",college)]:
            detail=Template("{% load admission_reels %}{% detail_videos '"+kind+"' obj %}")
            context=Context({"obj":obj})
            links=getattr(self.reel,kind+"s")
            getattr(Reel.objects.get(slug="draft"),kind+"s").add(obj)
            self.assertFalse(detail.render(context).strip())
            links.add(obj)
            markup=detail.render(context)
            self.assertIn(self.reel.title,markup)
            self.assertNotIn("Draft video test",markup)
            self.assertNotIn("<video",markup)
            strip=Template("{% load admission_reels %}{% reel_strip '"+kind+"' obj %}").render(context)
            self.assertIn(f'data-{kind}="{obj.pk}"',strip)
