"""
The ticket shop and the ticket itself in each organization's look (15 Dec design). Kept apart from signals.py so the
look can change without touching the registrant lists.

1. shop.css on every public page, after evn.css. It reads pretix's own color variables, so each organization's color
   (Organizer settings, "Primary color") shows without any CSS per organization.
2. The order page shows each ticket as a card with its QR code, and buttons for Google Calendar and .ics, as soon as
   pretix allows the ticket to be downloaded. The QR code holds the same secret as the PDF and pretix's check-in.
3. The PDF ticket: as long as staff have not designed their own layout in pretix, a layout with the shop's color and
   logo (ElectrifyingTheUS's, setup/brand.py) and the host organization's name.
   A layout staff make in pretix's editor always wins.
"""
import hashlib
import json
from io import BytesIO
from urllib.parse import urlencode

import qrcode
import qrcode.image.svg
from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.dispatch import receiver
from django.templatetags.static import static
from django.utils.formats import time_format
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from django.utils.timezone import localtime
from django.utils.translation import get_language

from pretix.multidomain.urlreverse import build_absolute_uri
from pretix.plugins.ticketoutputpdf.models import DEFAULT_TICKET_LAYOUT, TicketLayout
from pretix.plugins.ticketoutputpdf.signals import override_layout
from pretix.presale.signals import global_html_head, order_info_top

from .brand import PDF_FONT

# Raise it when the PDF ticket changes: ticket files pretix already made are then made again (signals.py).
LOOK = 4

WORDS = {
    "en": {
        "ticket": "Ticket", "qr": "QR code for ticket", "show": "Show this at the door", "name": "Name", "date": "Date", "place": "Place",
        "calendar": "Add to calendar", "google": "Google Calendar", "ics": "Apple, Outlook or other (.ics)",
        "door": "Show this ticket at the door, on your phone or on paper. It is also attached to your email.",
        "tickets": "Your tickets",
    },
    "es": {
        "ticket": "Boleto", "qr": "Código QR del boleto", "show": "Muéstrelo en la entrada", "name": "Nombre", "date": "Fecha", "place": "Lugar",
        "calendar": "Agregar al calendario", "google": "Google Calendar", "ics": "Apple, Outlook u otro (.ics)",
        "door": "Muestre este boleto en la entrada, en su teléfono o impreso. También va adjunto a su correo.",
        "tickets": "Sus boletos",
    },
}


def words():
    return WORDS["es" if (get_language() or "").startswith("es") else "en"]


@receiver(global_html_head, dispatch_uid="evn_pretix_shop_css")
def shop_stylesheet(sender, request, **kwargs):
    return format_html('<link rel="stylesheet" href="{}"><script src="{}" data-lang="{}"></script>',
                       static("evn_pretix/shop.css"), static("evn_pretix/a11y.js"), get_language() or "en")


def qr_svg(secret, label):
    """Black on white with a quiet zone, whatever the organization's colors: scanners need the contrast.
    Screen readers announce it as the ticket's QR code (label), since it is the ticket itself."""
    image = qrcode.make(secret, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=2,
                        error_correction=qrcode.constants.ERROR_CORRECT_M)
    svg = image.to_string(encoding="unicode")
    svg = svg[svg.index("<svg"):]  # no XML declaration inside HTML
    # Only our own markup around a secret of letters and digits, so it is safe to put in the page as it is.
    return mark_safe(svg.replace("<svg ", format_html('<svg role="img" aria-label="{}" focusable="false" ', label), 1))


def google_calendar_url(event):
    start = event.date_from.strftime("%Y%m%dT%H%M%SZ")
    end = (event.date_to or event.date_from).strftime("%Y%m%dT%H%M%SZ")
    return "https://calendar.google.com/calendar/render?" + urlencode({
        "action": "TEMPLATE", "text": str(event.name), "dates": f"{start}/{end}",
        "location": str(event.location or ""), "ctz": event.settings.timezone,
    })


def ticket_positions(event, order):
    """The admission tickets whose QR code may show: never earlier than pretix's own download would allow
    (download date, confirmed email when required, other plugins' say, products without tickets)."""
    if not order.ticket_download_available:
        return []
    if (event.settings.ticket_download_require_validated_email and order.sales_channel.type == "web"
            and not order.email_known_to_work):
        return []
    return [p for p in order.positions_with_tickets if p.item.admission]


@receiver(order_info_top, dispatch_uid="evn_pretix_ticket_cards")
def ticket_cards(sender, order, request, **kwargs):
    event = sender
    positions = ticket_positions(event, order)
    if not positions:
        return ""
    w = words()
    start = localtime(event.date_from, event.timezone)
    when = f"{event.get_date_range_display()}, {time_format(start)}"
    cards = format_html_join("", """
      <li class="evn-ticket">
        <div class="evn-ticket-main">
          <p class="evn-ticket-event">{}</p>
          <dl>
            <div><dt>{}</dt><dd>{}</dd></div>
            <div><dt>{}</dt><dd>{}</dd></div>
            <div><dt>{}</dt><dd>{}</dd></div>
          </dl>
        </div>
        <div class="evn-ticket-code">
          <div class="evn-qr">{}</div>
          <p class="evn-ticket-ref">{}-{}</p>
          <p class="evn-ticket-hint">{}</p>
        </div>
      </li>""", ((
        str(event.name),
        w["name"], p.attendee_name or order.email, w["date"], when, w["place"], str(event.location or "").replace("\n", ", "),
        qr_svg(p.secret, f'{w["qr"]} {order.code}-{p.positionid}'), order.code, p.positionid, w["show"],
    ) for p in positions))
    ical = build_absolute_uri(event, "presale:event.ical.download")
    return format_html("""
      <section class="evn-tickets" aria-labelledby="evn-tickets-h">
        <h2 id="evn-tickets-h">{}</h2>
        <p>{}</p>
        <ul>{}</ul>
        <h3>{}</h3>
        <p class="evn-calendar">
          <a class="btn btn-default" href="{}" target="_blank" rel="noopener">{}</a>
          <a class="btn btn-default" href="{}">{}</a>
        </p>
      </section>""", w["tickets"], w["door"], cards, w["calendar"], google_calendar_url(event), w["google"], ical, w["ics"])


# --- PDF ticket -------------------------------------------------------------------------------------------------
# pretix measures layouts in millimetres from the bottom left of an A4 page. Colors are [r, g, b, alpha].
DARK, GRAY = [11, 18, 32, 1], [59, 71, 87, 1]


def text(content, left, bottom, width, height, size, bold=False, color=DARK, **extra):
    return {
        "type": "textcontainer", "page": 1, "locale": "", "left": f"{left:.2f}", "bottom": f"{bottom:.2f}",
        "width": f"{width:.2f}", "height": f"{height:.2f}", "fontsize": f"{size:.1f}", "lineheight": "1.15",
        "color": color, "fontfamily": PDF_FONT, "bold": bold, "italic": False, "align": "left",
        "verticalalign": "top", "autoresize": True, "content": content, "text": "", "text_i18n": {}, **extra,
    }


def label(en, es, left, bottom):
    return text("other_i18n", left, bottom, 100, 5, 9, color=GRAY, text_i18n={"en": en, "es": es})


LAYOUT = [
    text("event_name", 15, 196, 190, 24, 22, bold=True),
    label("Date and time", "Fecha y hora", 15, 184), text("event_begin", 15, 176, 110, 8, 13),
    label("Place", "Lugar", 15, 166), text("event_location", 15, 148, 110, 18, 12),
    label("Name", "Nombre", 15, 136), text("attendee_name", 15, 127, 110, 9, 15, bold=True),
    label("Ticket", "Boleto", 15, 117), text("item", 15, 109, 110, 8, 12),
    label("Order", "Pedido", 15, 99), text("order", 15, 91, 110, 8, 12),
    {"type": "barcodearea", "page": 1, "left": "130.00", "bottom": "112.00", "size": "65.00", "content": "secret",
     "text": "", "text_i18n": {}, "nowhitespace": False, "color": [0, 0, 0, 1]},
    text("other_i18n", 130, 100, 65, 10, 9, color=GRAY, align="center", text_i18n={
        "en": "Show this at the door, on your phone or on paper.",
        "es": "Muéstrelo en la entrada, en su teléfono o impreso.",
    }),
]


def background(event):
    """A4 with a band in the shop's color and logo, and the host's name. Made once per look, then reused."""
    organizer = event.organizer
    color = event.settings.primary_color or "#0d4ab2"
    logo = event.settings.get("logo_image", as_type=str, default="") or organizer.settings.get(
        "organizer_logo_image", as_type=str, default="") or ""
    logo = logo[7:] if logo.startswith("file://") else ""
    site = settings.PRETIX_INSTANCE_NAME
    key = hashlib.sha256(json.dumps([color, logo, organizer.name, site, LOOK]).encode()).hexdigest()[:16]
    name = f"pub/{organizer.slug}/evn-ticket-{key}.pdf"
    if default_storage.exists(name):
        return name

    from reportlab.lib.colors import HexColor, white
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    for font, file in (("EVN Heading", "LiberationSans-Bold"), ("EVN Text", "LiberationSans-Regular")):
        if font not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(font, finders.find(f"evn_pretix/fonts/{file}.ttf")))

    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    c.setFillColor(HexColor(color))
    c.rect(0, height - 62 * mm, width, 62 * mm, stroke=0, fill=1)
    if logo and default_storage.exists(logo):
        c.setFillColor(white)
        c.roundRect(15 * mm, height - 50 * mm, 38 * mm, 38 * mm, 5 * mm, stroke=0, fill=1)
        with default_storage.open(logo, "rb") as f:
            c.drawImage(ImageReader(f), 17 * mm, height - 48 * mm, 34 * mm, 34 * mm, preserveAspectRatio=True, mask="auto")
    c.setFillColor(white)  # ETUS blue, and the organizers.json colors, reach 4.5:1 with white
    c.setFont("EVN Heading", 22)
    c.drawString(60 * mm, height - 30 * mm, organizer.name)
    c.setFont("EVN Text", 13)
    c.drawString(60 * mm, height - 38 * mm, f"Ticket / Boleto  \u00b7  {site}")
    # A dashed line where people may fold or cut.
    c.setStrokeColor(HexColor("#c5ccd6"))
    c.setDash(3, 3)
    c.line(15 * mm, 82 * mm, width - 15 * mm, 82 * mm)
    c.showPage()
    c.save()
    return default_storage.save(name, ContentFile(buffer.getvalue()))


def untouched(layout):
    """pretix saves a "Default layout" for every event. Ours replaces it only while nobody has changed it."""
    if layout is None or not layout.pk:
        return True
    return layout.default and not layout.background and json.loads(layout.layout) == json.loads(DEFAULT_TICKET_LAYOUT)


@receiver(override_layout, dispatch_uid="evn_pretix_ticket_layout")
def branded_layout(sender, layout, orderposition, **kwargs):
    if not untouched(layout):
        return layout  # staff designed their own: keep it
    return TicketLayout(event=sender, name="EVN", layout=json.dumps(LAYOUT), background=background(sender))
