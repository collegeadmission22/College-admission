"""Attach campaign context to an existing consented enquiry, never create a second lead."""
from django.db import DatabaseError, transaction
from .models import Reel, ChannelPost


def record_reel(lead, data):
    slug = data.get("reel_slug", "")[:180]
    if not slug:
        return
    from admissions.models import LeadActivity
    source = data.get("reel_channel", "").lower()
    if source not in ChannelPost.CHANNELS:
        source = "website"
    intent = "Business partner" if data.get("reel_intent") == "Referral" else "Admission counselling"
    try:
        with transaction.atomic():
            reel = Reel.objects.filter(slug=slug, published=True).only("title").first()
            if reel:
                LeadActivity.objects.create(lead=lead, activity_type="Note",
                    description=f"Website reel: {reel.title} ({slug}); channel: {source}; intent: {intent}.")
    except DatabaseError:
        import logging
        logging.getLogger(__name__).warning("Reel context unavailable. Preserving the original enquiry.")
