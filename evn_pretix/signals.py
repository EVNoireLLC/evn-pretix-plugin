"""
Four things pretix has no setting for:

1. A registrant list two hours before *every* event. pretix can email an export on a schedule, but
   someone has to add that schedule by hand to each event, copying an event leaves it behind, and it
   does not move when the event moves. This keeps pretix's own schedules in step with the event.
2. ElectrifyingTheUS's font and shapes on the public pages (static/evn_pretix/evn.css). Colors and logos are
   ordinary pretix settings per organizer.
3. Switching off the administrator pretix creates with a published password, before any page is served.
4. Moving saved data along when our look changes, at the same moment.
"""
from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.db.models.signals import post_migrate
from django.dispatch import receiver
from django.templatetags.static import static
from django.utils.html import format_html
from django.utils.timezone import now
from django_scopes import scopes_disabled

from pretix.base.models import CachedCombinedTicket, CachedTicket, Event, Organizer, User
from pretix.base.settings import GlobalSettingsObject
from pretix.base.signals import periodic_task
from pretix.presale.signals import global_html_head

from .tickets import LOOK

LEAD_TIME = timedelta(hours=2)
EXPORTS = {
    "checkinlist": (
        "Registrant list (Excel): {event}",
        "Hello,\n\nAttached is the registrant list for {event}, which starts in about two hours.\n\n"
        "The same list is always available in your event under Orders, Export.",
    ),
    "checkinlistpdf": (
        "Door check-in list (PDF): {event}",
        "Hello,\n\nAttached is the printable check-in list for {event}, "
        "in case the venue has no signal.",
    ),
}


@receiver(post_migrate, dispatch_uid="evn_pretix_shipped_admin")
def switch_off_shipped_admin(sender, using, **kwargs):
    # The web container runs "migrate" on every start, also after an update or a restore, and only then serves pages.
    if sender.label == "pretixbase":
        User.objects.using(using).filter(email="admin@localhost", is_active=True).update(
            is_active=False, password=make_password(None)
        )


@receiver(post_migrate, dispatch_uid="evn_pretix_look")
@scopes_disabled()
def follow_look(sender, **kwargs):
    if sender.label != "pretixbase":
        return
    # Fonts we offered before 1.2.0. pretix cannot show a shop whose saved font no longer exists.
    for model in (Organizer, Event):
        for obj in model.objects.filter(_settings_objects__key="primary_font", _settings_objects__value__in=("Inter", "Space Grotesk")):
            obj.settings.delete("primary_font")
    # pretix keeps finished ticket files, so without this old tickets would keep the old look.
    gs = GlobalSettingsObject()
    if gs.settings.get("evn_ticket_look", as_type=int, default=0) != LOOK:
        for made in (CachedTicket, CachedCombinedTicket):
            made.objects.all().delete()
        gs.settings.set("evn_ticket_look", LOOK)


@receiver(global_html_head, dispatch_uid="evn_pretix_css")
def stylesheet(sender, request, **kwargs):
    return format_html('<link rel="stylesheet" href="{}">', static("evn_pretix/evn.css"))


@receiver(periodic_task, dispatch_uid="evn_pretix_lists")
@scopes_disabled()
def schedule_lists(sender, **kwargs):
    # ponytail: event series (has_subevents) are skipped; add per-date schedules if a partner uses them.
    events = Event.objects.filter(live=True, has_subevents=False, date_from__gt=now())
    for event in events.select_related("organizer"):
        if "evn_pretix" in event.get_plugins():
            with transaction.atomic():
                sync(event)


def sync(event):
    door_list = event.checkin_lists.order_by("pk").first()
    if not door_list:
        return
    readers = event.get_users_with_permission("event.orders:read").filter(is_active=True).order_by("pk")
    # One schedule per person, owned by that person: pretix checks the owner's permission again when it sends.
    # It does not check extra recipients, so someone who has left would still get the list.
    recipients = {f"{identifier}:{user.pk}": (identifier, user) for user in readers for identifier in EXPORTS}

    wanted = {
        "event": event.pk,
        "start": event.date_from.isoformat(),
        "list": door_list.pk,
        "questions": sorted(event.questions.values_list("pk", flat=True)),
        "recipients": sorted(recipients),
    }
    saved = event.settings.get("evn_prelist", as_type=dict, default={})
    if saved.get("wanted", {}).get("event") != event.pk:
        saved = {}  # nothing yet, or the settings of the event this one was copied from
    if saved.get("wanted") == wanted:
        return
    moved = saved.get("wanted", {}).get("start") != wanted["start"]
    send_at = event.date_from - LEAD_TIME
    if not moved and send_at <= now():
        return  # already sent for this start time

    # An event published or moved less than two hours before it starts gets its list right away.
    send_at = max(send_at, now()).astimezone(event.timezone)
    ids = saved.get("ids", {})
    gone = [ids.pop(key) for key in set(ids) - set(recipients)]
    event.scheduled_exports.filter(pk__in=gone).delete()
    for key, (identifier, user) in recipients.items():
        subject, body = EXPORTS[identifier]
        if key in ids:
            schedule = event.scheduled_exports.filter(pk=ids[key]).first()
            if not schedule:
                continue  # staff deleted it: respect that
        else:
            schedule = event.scheduled_exports.model(
                event=event, owner=user, export_identifier=identifier, locale="en", mail_subject=subject, mail_template=body,
            )
        schedule.export_form_data = {
            "_format": "xlsx", "list": door_list.pk, "sort": "name", "status": "",
            "secrets": False, "attention_only": False, "questions": wanted["questions"],
        }
        schedule.schedule_rrule = f"DTSTART:{send_at:%Y%m%d}T000000\nRRULE:FREQ=DAILY;COUNT=1"
        schedule.schedule_rrule_time = send_at.time().replace(microsecond=0)
        schedule.schedule_next_run = send_at
        schedule.error_counter = 0
        schedule.save()
        ids[key] = schedule.pk
        event.log_action(
            "pretix.event.export.schedule.changed",
            data={"id": schedule.pk, "export_identifier": identifier, "send_at": send_at.isoformat()},
        )
    event.settings.set("evn_prelist", {"wanted": wanted, "ids": ids})
