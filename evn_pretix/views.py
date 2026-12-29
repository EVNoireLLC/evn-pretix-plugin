import json
from functools import wraps

from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django_redis import get_redis_connection

from pretix.helpers.http import get_client_ip
from pretix.helpers.urls import mainreverse_absolute
from pretix.multidomain.urlreverse import eventreverse_absolute

from . import etus

PER_MINUTE = 60  # per address. Counted in Redis, also for private addresses, which pretix's own limiter skips.


def too_many(request):
    key = f"evn:etus:{get_client_ip(request) or 'unknown'}"
    pipe = get_redis_connection("redis").pipeline()
    pipe.set(key, 0, nx=True, ex=60)
    pipe.incr(key)
    return pipe.execute()[1] > PER_MINUTE


def signed_request(view):
    """Only ETUS, with a signed JSON body. The view gets that body and returns the answer and its status."""
    @csrf_exempt  # no browser session; the signature is the proof
    @require_POST
    @wraps(view)
    def wrapped(request):
        if too_many(request):
            return JsonResponse({"error": "Too many requests. Try again in a minute."}, status=429)
        if not etus.secrets():
            return JsonResponse({"error": "Not set up: ETUS_SIGNING_SECRET is missing on the server."}, status=503)
        body = request.body
        if not etus.signed(request.headers.get("X-ETUS-Timestamp"), request.headers.get("X-ETUS-Signature"), body):
            return JsonResponse({"error": "Signature missing, wrong or older than 5 minutes."}, status=401)
        try:
            answer, status = view(json.loads(body))
        except ValidationError as e:
            return JsonResponse({"error": "Some fields are wrong.", "fields": e.messages}, status=400)
        except ValueError:  # also UnicodeDecodeError
            return JsonResponse({"error": "The body must be JSON."}, status=400)
        return JsonResponse(answer, status=status)
    return wrapped


@signed_request
def organization(data):
    """ETUS asks for an organization (docs/organizations.md)."""
    organizer, created = etus.create(etus.clean(data))
    return {
        "organizer": organizer.slug,
        "created": created,
        "invited": organizer.etus.invited,
        "admin_url": mainreverse_absolute("control:organizer", kwargs={"organizer": organizer.slug}),
        "shop_url": mainreverse_absolute("presale:organizer.index", kwargs={"organizer": organizer.slug}),
    }, 201 if created else 200


@signed_request
def event(data):
    """ETUS asks for an event in an organization it asked for before (docs/organizations.md)."""
    try:
        ev, created = etus.create_event(etus.clean_event(data))
    except etus.UnknownOrganization:
        return {"error": "Ask for the organization first."}, 409
    slugs = {"organizer": ev.organizer.slug, "event": ev.slug}
    return {
        **slugs,
        "created": created,
        "live": ev.live,
        "admin_url": mainreverse_absolute("control:event.index", kwargs=slugs),
        "shop_url": eventreverse_absolute(ev, "presale:event.index"),
    }, 201 if created else 200
