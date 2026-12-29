"""
ElectrifyingTheUS's look where pretix has no setting for it. Everything pretix can set itself (colors, logo, favicon,
email style, font, site name) is set in setup/brand.py and compose.demo.yaml, not here.

1. Arial everywhere. Web pages and emails name it and use the reader's own copy, so nothing is downloaded. A PDF has
   to carry its font, and Arial's license does not allow that here, so tickets use Liberation Sans, which has the same
   letter widths and nearly the same shapes (fonts/ holds it with its SIL Open Font License).
2. The staff pages: static/evn_pretix/admin.css on every page, and on the sign-in pages through overrides/, which only
   add that stylesheet to pretix's own templates. The browser tab icon is in static_first/ (apps.py).
3. An email style: pretix's "Simple with logo" in ETUS colours (templates/evn_pretix/email/etus.html extends
   pretix's template through its style hook), with the logo inside the email. pretix itself downloads the logo from
   its own public address while sending, which fails when the server cannot reach that address (as in the demo).
   The wording and the ETUS footer are pretix email settings, set in setup/brand.json.
4. Error pages and the last line of every email: overrides/error.html and overrides/pretixbase/email/email_footer.html.
The "based on pretix" and "source code" links at the bottom of every web page are a condition of pretix's license.
Never hide them. Emails and PDF tickets are not web pages, so they carry only our name (docs/branding.md).
"""
import base64
import mimetypes
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.core.files.storage import default_storage
from django.dispatch import receiver
from django.templatetags.static import static
from django.utils.html import format_html
from django.utils.translation import get_language

from pretix.base.email import UnembellishedMailRenderer
from pretix.base.signals import global_email_filter, register_html_mail_renderers
from pretix.control.signals import html_page_start
from pretix.presale.style import register_fonts

PDF_FONT = "Liberation Sans"


@receiver(register_fonts, dispatch_uid="evn_pretix_fonts")
def fonts(sender, **kwargs):
    # Paths below the static root. "pdf_only" keeps it out of the web shop's font menu, where it would be a download.
    styles = {"regular": "Regular", "bold": "Bold", "italic": "Italic", "bolditalic": "BoldItalic"}
    return {PDF_FONT: {"pdf_only": True, **{
        style: {"truetype": f"evn_pretix/fonts/LiberationSans-{file}.ttf"} for style, file in styles.items()}}}


@receiver(global_email_filter, dispatch_uid="evn_pretix_mailer_name")
def mailer_name(sender, message, **kwargs):
    message.extra_headers["X-Mailer"] = "ElectrifyingTheUS"  # pretix writes its own name here
    return message


def admin_stylesheet():
    return format_html('<link rel="stylesheet" href="{}"><script src="{}" data-lang="{}"></script>',
                       static("evn_pretix/admin.css"), static("evn_pretix/a11y.js"), get_language() or "en")


@receiver(html_page_start, dispatch_uid="evn_pretix_admin_css")
def admin_css(sender, **kwargs):
    return admin_stylesheet()


class LogoInsideMailRenderer(UnembellishedMailRenderer):
    verbose_name = "ElectrifyingTheUS (simple with logo, logo inside the email)"
    identifier = "evn_simple_logo"
    template_name = "evn_pretix/email/etus.html"

    # pretix reads these parameter names to decide what to pass, so they are spelled out.
    def render(self, plain_body, plain_signature, subject, order, position, context):
        html = super().render(plain_body, plain_signature, subject, order, position, context)
        # pretix's email page has no language, so screen readers guess it; pretix renders each email in its language.
        html = html.replace("<html ", f'<html lang="{get_language() or "en"}" ', 1)
        # A block for Outlook only, which pretix's template places after our styles.
        html = html.replace('"Open Sans", "OpenSans", "Helvetica Neue", Helvetica, Arial, sans-serif', "Arial, Helvetica, sans-serif")
        return re.sub(r'(<img\b[^>]*\bsrc=")([^"]+)"', lambda m: m.group(1) + inline(m.group(2)) + '"', html)


def inline(src):
    """A picture from pretix's own files as a data: address, which pretix attaches to the email as it is."""
    path = urlsplit(src).path
    if not path.startswith(settings.MEDIA_URL):
        return src
    name = path[len(settings.MEDIA_URL):]
    kind = mimetypes.guess_type(name)[0] or ""
    if not kind.startswith("image/") or not default_storage.exists(name):
        return src
    with default_storage.open(name, "rb") as f:
        return f"data:{kind};base64,{base64.b64encode(f.read()).decode()}"


@receiver(register_html_mail_renderers, dispatch_uid="evn_pretix_mail_renderer")
def mail_renderers(sender, **kwargs):
    return [LogoInsideMailRenderer]
