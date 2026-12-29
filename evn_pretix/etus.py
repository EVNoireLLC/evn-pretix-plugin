"""
ElectrifyingTheUS asks for an organization; this creates it in pretix and invites its organizer.
Then it asks for an event in that organization; this creates it with one free ticket.

ETUS keeps the one list of events and of organizations. When an organizer there wants registration or tickets,
ETUS sends a signed request (docs/organizations.md). The same ETUS organization id always gives the same pretix
organization, and the same ETUS event id the same event, so ETUS can safely send a request again after a timeout.
"""
import hashlib
import hmac
import os
import time
import zoneinfo
from datetime import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils.text import slugify
from django_scopes import scopes_disabled
from i18nfield.strings import LazyI18nString

from pretix.base.models import Event, Organizer
from pretix.base.services.mail import mail
from pretix.helpers.urls import mainreverse_absolute

from .models import EtusEvent, EtusOrganization
from .organizers import set_up
from .texts import TEXTS

HOME = "electrifyingtheus"  # sends the invitation, with ETUS's logo and footer
MAX_AGE = 300  # seconds a signature stays good; a repeat inside it gets the same answer anyway
LANGUAGES = ("en", "es")


def secrets():
    """The current key, plus the previous one while ETUS switches over. Nothing set means nobody gets in."""
    return [s.encode() for s in (os.environ.get("ETUS_SIGNING_SECRET", ""), os.environ.get("ETUS_SIGNING_SECRET_PREVIOUS", "")) if s.strip()]


def sign(secret, timestamp, body):
    return "v1=" + hmac.new(secret, f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()


def signed(timestamp, signature, body, now=None):
    try:
        if abs((now or time.time()) - int(timestamp)) > MAX_AGE:
            return False
    except (TypeError, ValueError):
        return False
    return any(hmac.compare_digest(sign(s, timestamp, body), signature or "") for s in secrets())


def clean(data):
    """The fields we use, checked. Raises ValidationError with one message per problem."""
    if not isinstance(data, dict):
        raise ValidationError("The body must be a JSON object.")
    contact = data.get("contact") if isinstance(data.get("contact"), dict) else {}
    out = {
        "etus_id": str(data.get("etus_organization_id") or "").strip(),
        "name": " ".join(str(data.get("name") or "").split()),
        "contact_name": " ".join(str(contact.get("name") or "").split()),
        "email": str(contact.get("email") or "").strip().lower(),
        "language": data.get("language") or "en",
        "timezone": data.get("timezone") or "America/New_York",
    }
    problems = []
    if not out["etus_id"] or len(out["etus_id"]) > 100:
        problems.append("etus_organization_id: required, at most 100 characters.")
    if not out["name"] or len(out["name"]) > 190:
        problems.append("name: required, at most 190 characters.")
    if not out["contact_name"] or len(out["contact_name"]) > 190:
        problems.append("contact.name: required, at most 190 characters.")
    try:
        validate_email(out["email"])
    except ValidationError:
        problems.append("contact.email: a valid email address is required.")
    if out["language"] not in LANGUAGES:
        problems.append("language: en or es.")
    if out["timezone"] not in zoneinfo.available_timezones():
        problems.append("timezone: an IANA time zone such as America/Chicago.")
    if problems:
        raise ValidationError(problems)
    return out


def free_slug(name, model=Organizer, taken=None, fallback="organization"):
    """A short name for the addresses, from the organization's or event's name: charge-forward-ohio, then -2, -3 ..."""
    base = slugify(name)[:40].strip("-") or fallback
    validators = model._meta.get_field("slug").validators
    taken = Organizer.objects.all() if taken is None else taken
    for n in range(1, 1000):
        slug = base if n == 1 else f"{base}-{n}"
        try:
            for validator in validators:
                validator(slug)
        except ValidationError:
            continue  # a name pretix keeps for itself, such as "control"
        if not taken.filter(slug__iexact=slug).exists():
            return slug
    raise ValidationError("No free short name.")


def create(data):
    """Returns (organizer, created). Creates the organization and invites its organizer, once per ETUS id."""
    with scopes_disabled():
        for _ in range(3):  # two requests at once: the same id waits for the first, another name takes the next slug
            known = EtusOrganization.objects.filter(etus_id=data["etus_id"]).select_related("organizer").first()
            if known:
                return known.organizer, False
            try:
                return add(data), True
            except IntegrityError:
                continue
        raise IntegrityError("Could not create the organization; ask again.")


def add(data):
    with transaction.atomic():
        o = Organizer.objects.create(slug=free_slug(data["name"]), name=data["name"])
        EtusOrganization.objects.create(etus_id=data["etus_id"], organizer=o, invited=data["email"])
        set_up(o, timezone=data["timezone"], color="#0d4ab2",
               intro={"en": f"Events from {data['name']}.", "es": f"Eventos de {data['name']}."})
        o.settings.set("contact_mail", data["email"])
        o.log_action("evn_pretix.etus.organization_created", data={"etus_id": data["etus_id"]})
        team = o.teams.get(name="Organization admins")
        invite = team.invites.create(email=data["email"])
        team.log_action("pretix.team.invite.created", data={"email": data["email"]})
        url = mainreverse_absolute("control:auth.invite", kwargs={"token": invite.token})
        transaction.on_commit(lambda: mail(
            data["email"], TEXTS["invite.subject"][data["language"]], LazyI18nString(TEXTS["invite.body"]),
            {"name": data["contact_name"], "organization": data["name"], "url": url},
            organizer=Organizer.objects.get(slug=HOME), locale=data["language"]))
    return o


# --- events ---

class UnknownOrganization(Exception):
    pass


def clean_event(data):
    """The fields we use for an event, checked. Raises ValidationError with one message per problem."""
    if not isinstance(data, dict):
        raise ValidationError("The body must be a JSON object.")
    problems = []

    def words(field, longest, required=False):
        """{"en": ..., "es": ...}; Spanish may be missing, and pretix then shows the English."""
        value = data.get(field) if isinstance(data.get(field), dict) else {}
        out = {lang: str(value.get(lang) or "").strip() for lang in LANGUAGES}
        if (required and not out["en"]) or any(len(v) > longest for v in out.values()):
            problems.append(f"{field}: {'en is required, ' if required else ''}at most {longest} characters each.")
        return LazyI18nString({lang: v for lang, v in out.items() if v})

    out = {
        "etus_id": str(data.get("etus_event_id") or "").strip(),
        "etus_organization_id": str(data.get("etus_organization_id") or "").strip(),
        "name": words("name", 200, required=True),
        "description": words("description", 10000),
        "location": str(data.get("location") or "").strip(),
        "timezone": data.get("timezone"),
        "open": data.get("open", True),
    }
    for key in ("etus_event_id", "etus_organization_id"):
        if not 0 < len(str(data.get(key) or "").strip()) <= 100:
            problems.append(f"{key}: required, at most 100 characters.")
    if len(out["location"]) > 500:
        problems.append("location: at most 500 characters.")
    if out["timezone"] not in zoneinfo.available_timezones():
        problems.append("timezone: an IANA time zone such as America/Chicago.")
    if not isinstance(out["open"], bool):
        problems.append("open: true or false.")

    def moment(field):
        try:
            at = datetime.fromisoformat(data[field])
        except (KeyError, TypeError, ValueError):
            at = None
        if at is None or at.tzinfo:
            problems.append(f"{field}: local date and time such as 2027-03-06T10:00, without an offset.")
            return None
        return at

    start = moment("starts_at")
    end = moment("ends_at") if data.get("ends_at") else None
    if start and end and end <= start:
        problems.append("ends_at: must be after starts_at.")
    if problems:
        raise ValidationError(problems)
    zone = zoneinfo.ZoneInfo(out["timezone"])
    return {**out, "starts_at": start.replace(tzinfo=zone), "ends_at": end and end.replace(tzinfo=zone)}


def create_event(data):
    """Returns (event, created). One pretix event per ETUS event id. Later requests change nothing in it."""
    with scopes_disabled():
        for _ in range(3):  # two requests at once: see create()
            known = EtusEvent.objects.filter(etus_id=data["etus_id"]).select_related("event__organizer").first()
            if known:
                return known.event, False
            organization = EtusOrganization.objects.filter(etus_id=data["etus_organization_id"]).select_related("organizer").first()
            if not organization:
                raise UnknownOrganization()
            try:
                return add_event(organization.organizer, data), True
            except IntegrityError:
                continue
        raise IntegrityError("Could not create the event; ask again.")


def add_event(organizer, data):
    with transaction.atomic():
        name = data["name"].localize("en")
        event = Event.objects.create(
            organizer=organizer, name=data["name"], slug=free_slug(name, Event, organizer.events.all(), "event"),
            currency="USD", date_from=data["starts_at"], date_to=data["ends_at"], location=data["location"],
            is_public=True, live=False, testmode=False,
        )
        EtusEvent.objects.create(etus_id=data["etus_id"], event=event)
        event.set_active_plugins(settings.PRETIX_PLUGINS_DEFAULT.split(","))
        event.save(update_fields=["plugins"])
        event.set_defaults()
        event.settings.set("timezone", data["timezone"])
        event.settings.set("frontpage_text", data["description"])
        # One free ticket without a limit. Staff change tickets, prices and capacity in the admin pages.
        item = event.items.create(name=LazyI18nString(TEXTS["ticket.free"]), default_price=0, admission=True, personalized=True)
        event.quotas.create(name="Capacity", size=None).items.add(item)
        event.checkin_lists.create(name="Main entrance", all_products=True)
        event.log_action("pretix.event.added", data={"etus_id": data["etus_id"]})
        if data["open"]:
            event.live = True
            event.save(update_fields=["live"])
            event.log_action("pretix.event.live.activated", data={"etus_id": data["etus_id"]})
    return event
