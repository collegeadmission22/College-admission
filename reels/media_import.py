"""Import only the reviewed 2027 media, ignoring all other ZIP members."""
import hashlib
import io
import os
import tempfile
import zipfile
from pathlib import Path
from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from .models import Reel
from .pack import SIZE, DIGEST, BLOCK, PARTS

COURSES = ('btech','bca','ba-llb','bba-llb','llb','llm','bdesign')
SLUGS = tuple(c+'-2027' for c in COURSES)


def publish(folder):
    data = b''.join((folder / part).read_bytes() for part in PARTS)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError
    root = Path(settings.MEDIA_ROOT) / 'admission_reels'
    root.mkdir(exist_ok=True, mode=0o755)
    if root.is_symlink() or root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o022:
        raise ValueError
    created = []
    try:
        with transaction.atomic(), zipfile.ZipFile(io.BytesIO(data)) as archive:
            rows = list(Reel.objects.select_for_update().filter(slug__in=SLUGS).order_by('pk'))
            if len(rows) != len(SLUGS):
                raise ValueError
            for row in rows:
                if not row.guide_only or not row.published or row.video_file or row.poster_file or row.youtube_url:
                    raise ValueError
                for field, ext in [('video_file','.mp4'), ('poster_file','.jpg')]:
                    dst = root / (row.slug + ext)
                    name = 'admission_reels/' + dst.name
                    content = archive.read('media/' + name)
                    with tempfile.NamedTemporaryFile(dir=root) as tmp:
                        tmp.write(content)
                        tmp.flush()
                        os.fchmod(tmp.fileno(),0o644)
                        os.link(tmp.name,dst)
                        created.append(dst)
                    setattr(row,field,name)
                row.square = True
                row.duration_seconds = 30
                row.upload_date = timezone.localdate()
                row.guide_only = False
                row.full_clean()
                row.save(update_fields=['video_file','poster_file','square','duration_seconds','upload_date','guide_only'])
    except Exception:
        for dst in created:
            dst.unlink(missing_ok=True)
        raise
    for part in PARTS:
        (folder / part).unlink(missing_ok=True)


@staff_member_required
@require_http_methods(['GET','POST'])
@csrf_protect
def upload(request):
    if not request.user.has_perm('reels.change_reel'):
        raise PermissionDenied
    if request.method == 'GET':
        return render(request,'reels/upload.html',dict(size=SIZE,digest=DIGEST,block=BLOCK,
            ready=Reel.objects.filter(slug__in=SLUGS,guide_only=True,published=True).count()==len(SLUGS)))
    folder = Path(tempfile.gettempdir()) / ('college-media-'+DIGEST[:16]+'-'+str(request.user.pk))
    folder.mkdir(mode=0o700,exist_ok=True)
    if folder.is_symlink() or folder.stat().st_uid != os.geteuid() or folder.stat().st_mode & 0o077:
        raise PermissionDenied
    if request.GET.get('action') == 'publish':
        try:
            publish(folder)
        except (ValueError,OSError):
            return JsonResponse({'error':'Check the upload, permissions and existing media.'},status=409)
    else:
        body = request.body
        part = hashlib.sha256(body).hexdigest()
        if len(body)>BLOCK or part not in PARTS:
            return JsonResponse({'error':'Unexpected file. Use the original 2027 ZIP.'},status=400)
        with tempfile.NamedTemporaryFile(dir=folder,delete=False) as tmp:
            tmp.write(body)
        os.replace(tmp.name,folder/part)
    return JsonResponse({'ok':True})
