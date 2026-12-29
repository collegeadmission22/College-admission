import tempfile
from pathlib import Path
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.urls import reverse
from .media_import import SLUGS, Reel, SIZE, BLOCK, PARTS
from unittest.mock import patch

class PackTest(TestCase):
    def test_upload(self):
        url=reverse('reels:media_import')
        self.assertEqual(self.client.get(url).status_code,302)
        staff=get_user_model().objects.create(username='editor',is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(url).status_code,403)
        staff.is_superuser=True
        staff.save()
        for slug in (*SLUGS,'bba-2027'):
            Reel.objects.create(slug=slug,title=slug,category='Law',description='Test',article='Guide',
                published=True,guide_only=True,duration_seconds=30,upload_date=timezone.localdate())
        self.assertContains(self.client.get(url),'Upload and publish')
        def send(content,q=''):
            return self.client.post(url+q,content,content_type='application/octet-stream').status_code
        with tempfile.TemporaryDirectory() as d, self.settings(MEDIA_ROOT=d),patch('reels.media_import.tempfile.gettempdir',return_value=d):
            self.assertEqual(send(b'bad'),400)
            self.assertEqual(send(b'','?action=publish'),409)
            src=Path('../CollegeAdmission_Reels_2027.zip')
            if src.is_file():
                data=src.read_bytes()
                self.assertEqual(len(data),SIZE)
                for i in range(0,SIZE,BLOCK):
                    self.assertEqual(send(data[i:i+BLOCK]),200)
                self.assertEqual(send(b'','?action=publish'),200)
                self.assertEqual(Reel.objects.filter(guide_only=False).count(),7)
                self.assertTrue(Reel.objects.get(slug='bba-2027').guide_only)
                self.assertEqual(len(list((Path(d)/'admission_reels').iterdir())),14)
                self.assertEqual(send(b'','?action=publish'),409)
