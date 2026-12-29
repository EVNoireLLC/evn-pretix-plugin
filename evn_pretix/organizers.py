"""
One way to set up an organization, used by setup/platform.py and by a signed request from ElectrifyingTheUS (etus.py).
Safe to run again: it adds what is missing and never overwrites what staff changed in the admin pages.
"""
from i18nfield.strings import LazyI18nString

from pretix.base.models import Team


def both(en, es):
    return LazyI18nString({"en": en, "es": es})


# Every event an organization creates inherits these. Staff can change any of them per event.
DEFAULTS = {
    "locales": ["en", "es"],
    "locale": "en",
    "region": "US",
    # look (logo and main color come from organizers.json)
    "theme_color_success": "#197e31",
    "theme_color_danger": "#b42318",
    "theme_round_borders": True,
    "organizer_logo_image_inherit": True,
    "event_list_type": "list",
    # who is coming
    "name_scheme": "given_family",
    "attendee_names_asked": True,
    "attendee_names_required": True,
    "invoice_address_asked": False,
    "max_items_per_order": 6,
    "redirect_to_checkout_directly": True,  # free events then say "Register" instead of "Add to cart"
    # tickets: PDF with QR code, attached to the email, plus a calendar file
    "ticket_download": True,
    "ticketoutput_pdf__enabled": True,
    "mail_attach_tickets": True,
    "mail_attach_ical": True,
    "mail_days_download_reminder": 1,
    # full events
    "show_quota_left": True,
    "waiting_list_enabled": True,
    "waiting_list_auto": True,
    "waiting_list_hours": 24,
    # people can cancel a free registration themselves; paid refunds go through staff
    "cancel_allow_user": True,
    "cancel_allow_user_paid": False,
    # U.S. style: price, then sales tax added on top
    "display_net_prices": True,
    "tax_rounding": "sum_by_net",
    "mail_subject_order_free": both("You're registered: {event}", "Su registro está confirmado: {event}"),
    "mail_text_order_free": both(
        "Hello,\n\nYou're registered for {event}. Your ticket with its QR code is attached. "
        "Show it at the door on your phone or on paper.\n\n"
        "See, change or cancel your registration here:\n{url}\n\nSee you there!",
        "Hola:\n\nSu registro para {event} está confirmado. Adjuntamos su boleto con el código QR. "
        "Muéstrelo en la entrada en su teléfono o impreso.\n\n"
        "Aquí puede ver, cambiar o cancelar su registro:\n{url}\n\n¡Nos vemos allí!",
    ),
    # The other attendee emails, in the same plain, friendly ElectrifyingTheUS voice. Placeholders are pretix's.
    "mail_subject_order_placed": both("Almost done: pay for {event}", "Casi listo: pague {event}"),
    "mail_text_order_placed": both(
        "Hello,\n\nThanks for signing up for {event}. Your total is {total_with_currency}. "
        "Please pay by {expire_date} to keep your spot.\n\n{payment_info}\n\n"
        "See or change your order here:\n{url}",
        "Hola:\n\nGracias por inscribirse en {event}. Su total es {total_with_currency}. "
        "Pague antes del {expire_date} para guardar su lugar.\n\n{payment_info}\n\n"
        "Aquí puede ver o cambiar su pedido:\n{url}",
    ),
    "mail_subject_order_paid": both("Payment received, you're in: {event}", "Pago recibido, ya está inscrito: {event}"),
    "mail_text_order_paid": both(
        "Hello,\n\nWe got your payment. You're in for {event}! Your ticket with its QR code is attached. "
        "Show it at the door on your phone or on paper.\n\n{payment_info}\n\n"
        "See or change your order here:\n{url}\n\nSee you there!",
        "Hola:\n\nRecibimos su pago. ¡Ya está inscrito en {event}! Adjuntamos su boleto con el código QR. "
        "Muéstrelo en la entrada en su teléfono o impreso.\n\n{payment_info}\n\n"
        "Aquí puede ver o cambiar su pedido:\n{url}\n\n¡Nos vemos allí!",
    ),
    "mail_subject_waiting_list": both("A spot opened up: {event}", "Se abrió un lugar: {event}"),
    "mail_text_waiting_list": both(
        "Hello,\n\nGood news: a spot for {event} ({product}) is free, and it's yours for the next {hours} hours.\n\n"
        "Claim it here:\n{url}\n\nOr enter this code in the ticket shop: {code}\n\n"
        "After {hours} hours the spot goes to the next person on the list. "
        "Don't need it any more? Let us know so someone else can go:\n{url_remove}",
        "Hola:\n\nBuenas noticias: hay un lugar libre en {event} ({product}) y es suyo durante {hours} horas.\n\n"
        "Resérvelo aquí:\n{url}\n\nO escriba este código en la tienda: {code}\n\n"
        "Después de {hours} horas el lugar pasa a la siguiente persona. "
        "¿Ya no lo necesita? Avísenos para que otra persona pueda ir:\n{url_remove}",
    ),
    "mail_subject_download_reminder": both("Coming up: {event}", "Se acerca: {event}"),
    "mail_text_download_reminder": both(
        "Hello,\n\n{event} is coming up. Your ticket with its QR code is here:\n{url}\n\n"
        "Show it at the door on your phone or on paper. See you there!",
        "Hola:\n\n{event} se acerca. Su boleto con el código QR está aquí:\n{url}\n\n"
        "Muéstrelo en la entrada en su teléfono o impreso. ¡Nos vemos allí!",
    ),
    # The ETUS footer.
    "mail_text_signature": both(
        "Listed on ElectrifyingTheUS, the place to learn about electric vehicles.\n"
        "More events: https://electrifyingtheus.com/events",
        "Publicado en ElectrifyingTheUS, el lugar para aprender sobre vehículos eléctricos.\n"
        "Más eventos: https://electrifyingtheus.com/events",
    ),
}

TEAMS = {
    # Runs the organization: events, orders, staff, devices, settings.
    "Organization admins": {"all_event_permissions": True, "all_organizer_permissions": True},
    # Creates and runs events, but not staff, devices or payment accounts.
    "Event staff": {
        "limit_event_permissions": {p: True for p in (
            "event.settings.general:write", "event.items:write",
            "event.orders:read", "event.orders:write", "event.orders:checkin",
            "event.vouchers:read", "event.vouchers:write",
        )},
        "limit_organizer_permissions": {"organizer.events:create": True},
    },
    # Checks people in. Cannot open or export the registrant list.
    "Door check-in": {"limit_event_permissions": {"event.orders:checkin": True}},
}


def set_missing(settings, values):
    stored = settings._cache()
    for key, value in values.items():
        if key not in stored:
            settings.set(key, value)


def set_up(organizer, *, timezone, color, intro):
    """Defaults and the three staff teams, each with two-step sign-in required."""
    set_missing(organizer.settings, {
        **DEFAULTS,
        "timezone": timezone,
        "primary_color": color,
        "organizer_homepage_text": LazyI18nString(intro),
    })
    for name, permissions in TEAMS.items():
        Team.objects.get_or_create(
            organizer=organizer, name=name, defaults={"all_events": True, "require_2fa": True, **permissions})
    organizer.teams.filter(require_2fa=False).update(require_2fa=True)
