import re
from urllib.parse import urlsplit, parse_qs
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

def youtube_id(value):
    """Extract a video ID only from a supported HTTPS YouTube link or bare ID."""
    value = (value or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value
    try:
        url = urlsplit(value)
        if url.scheme != "https" or url.username or url.password or url.port not in (None,443):
            raise ValueError
        host = url.hostname
        parts = url.path.strip("/").split("/")
        if host == "youtu.be" and len(parts) == 1:
            candidate = parts[0]
        elif host in {"youtube.com","www.youtube.com","m.youtube.com","www.youtube-nocookie.com"}:
            if url.path == "/watch":
                candidate = parse_qs(url.query).get("v", [""])[0]
            elif len(parts) == 2 and parts[0] in {"shorts","embed","live"}:
                candidate = parts[1]
            else:
                candidate = ""
        else:
            candidate = ""
        if re.fullmatch(r"[A-Za-z0-9_-]{11}",candidate):
            return candidate
    except ValueError:
        pass
    raise ValidationError("Enter a valid YouTube Shorts/watch URL or 11-character video ID.")

class Reel(models.Model):
    CATEGORIES = [(c,c) for c in (
        "Engineering","Management","Computer Applications","Medical","Law","Design","Media",
        "Pharmacy","Commerce","Education","Entrance Exams","Distance / Online","Diploma","Referral","Other")]
    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    category = models.CharField(max_length=40, choices=CATEGORIES)
    courses = models.ManyToManyField("admissions.Course", blank=True, related_name="admission_reels")
    colleges = models.ManyToManyField("admissions.College", blank=True, related_name="admission_reels")
    description = models.TextField(max_length=2000)
    transcript = models.TextField(blank=True)
    video_file = models.CharField(max_length=300, blank=True, help_text="Existing MP4 path relative to media storage, e.g. admission_reels/bca-2027.mp4")
    poster_file = models.CharField(max_length=300, blank=True, help_text="Existing poster path in media storage.")
    article = models.TextField(blank=True, help_text="Original guidance for the linked course guide. Plain text.")
    square = models.BooleanField(default=False)
    youtube_url = models.CharField(blank=True, max_length=500, validators=[youtube_id], help_text="Paste an actual YouTube Shorts or watch URL, or the video ID.")
    thumbnail_url = models.URLField(max_length=500, blank=True, help_text="Optional HTTPS thumbnail. Default: YouTube HQ thumbnail.")
    upload_date = models.DateField(help_text="The video's original upload date.")
    duration_seconds = models.PositiveIntegerField(validators=[MinValueValidator(1),MaxValueValidator(28800)])
    guide_only = models.BooleanField(default=False, help_text="Show the article without a video until a verified MP4 or YouTube link is ready.")
    published = models.BooleanField(default=False, db_index=True)
    featured = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveIntegerField(default=0)
    class Meta:
        ordering = ["display_order","-upload_date","-pk"]
    def __str__(self): return self.title
    def clean(self):
        if self.guide_only and not self.article.strip():
            raise ValidationError("A guide needs article text.")
        if not self.guide_only and not self.youtube_url and not self.video_file:
            raise ValidationError("Choose a YouTube video or a stored MP4.")
        for field, ext in (("video_file", "mp4"), ("poster_file", "jpg|png|webp")):
            value = getattr(self, field)
            if value and not re.fullmatch(r"admission_reels/[A-Za-z0-9_-]+[.](?:" + ext + ")", value):
                raise ValidationError({field: "Use a plain filename inside admission_reels/."})
        if self.video_file and not (self.poster_file or self.thumbnail_url):
            raise ValidationError("Add a thumbnail for local playback.")
        if self.upload_date and self.upload_date > timezone.localdate():
            raise ValidationError({"upload_date":"Use the actual upload date, not a future date."})
        if self.thumbnail_url and not self.thumbnail_url.startswith("https://"):
            raise ValidationError({"thumbnail_url":"Use an HTTPS thumbnail URL."})
    @property
    def campaign_path(self):
        return reverse("guides:detail", args=[self.slug]) if self.guide_only else self.get_absolute_url()
    @property
    def video_id(self): return youtube_id(self.youtube_url)
    @property
    def embed_url(self): return "https://www.youtube-nocookie.com/embed/" + self.video_id
    @property
    def media_url(self):
        from django.core.files.storage import default_storage
        return default_storage.url(self.video_file) if self.video_file else ""
    @property
    def poster_url(self):
        from django.core.files.storage import default_storage
        if self.poster_file:
            return default_storage.url(self.poster_file)
        return self.thumbnail_url or "https://i.ytimg.com/vi/" + self.video_id + "/hqdefault.jpg"
    def get_absolute_url(self): return reverse("reels:watch", args=[self.slug])
    @property
    def duration_iso(self):
        h, rem = divmod(self.duration_seconds,3600)
        m, s = divmod(rem,60)
        return "PT" + (f"{h}H" if h else "") + (f"{m}M" if m else "") + (f"{s}S" if s or not(h or m) else "")
    @property
    def minutes_label(self):
        m,s=divmod(self.duration_seconds,60)
        return f"{m}:{s:02d}"


class Answer(models.Model):
    reel = models.ForeignKey(Reel, related_name="answers", on_delete=models.CASCADE)
    question = models.CharField(max_length=220)
    answer = models.TextField()
    reference = models.URLField(blank=True)

    def __str__(self):
        return self.question


class ChannelPost(models.Model):
    CHANNELS = {"youtube":"YouTube", "facebook":"Facebook", "instagram":"Instagram",
                "linkedin":"LinkedIn", "blogger":"Blogger", "google":"Google Business"}
    reel = models.ForeignKey(Reel, related_name="posts", on_delete=models.CASCADE)
    channel = models.CharField(max_length=20, choices=CHANNELS)
    caption = models.TextField()
    planned_for = models.DateTimeField(blank=True, null=True, help_text="Editorial reminder only. Does not publish.")
    live_url = models.URLField(max_length=500, blank=True, help_text="Public post URL after manual publication")
    visible = models.BooleanField(default=False, help_text="Show this link on the public reel page")

    def clean(self):
        hosts = {"youtube":("youtube.com","youtu.be"), "facebook":("facebook.com","fb.watch"),
                 "instagram":("instagram.com",), "linkedin":("linkedin.com",),
                 "blogger":("blogspot.com","blogger.com"), "google":("google.com","g.page","share.google")}
        if self.visible and not self.live_url:
            raise ValidationError({"live_url":"Paste the public post link first."})
        if self.live_url:
            try:
                u = urlsplit(self.live_url)
                ok = u.scheme == "https" and u.hostname and not u.username and not u.password and any(
                    u.hostname == h or u.hostname.endswith("." + h) for h in hosts.get(self.channel, ()))
            except ValueError:
                ok = False
            if not ok:
                raise ValidationError({"live_url":"Use the matching platform HTTPS link."})
        if self.channel == "google" and len(self.caption) > 1500:
            raise ValidationError({"caption":"Use at most 1500 characters."})

    def __str__(self):
        return f"{self.get_channel_display()} · {self.reel.title}"
