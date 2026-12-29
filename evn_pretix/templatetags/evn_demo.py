"""
LOCAL DEMO ONLY: the staff sign-in page signs the demo's platform admin in at once (demo/etus-site, DEMO_ONE_CLICK).
On only when EVN_DEMO_SIGNIN is set (compose.demo.yaml passes DEMO_SIGNIN from a local demo's settings file; a real
server uses compose.yaml alone, which never sets it) and the page itself is opened at localhost. Add ?manual to the
sign-in address to get pretix's normal form.
"""
import os
import re
from urllib.parse import quote

from django import template
from django.utils.html import format_html

register = template.Library()
URL = re.compile(r"^https://localhost:\d+/__demo/pretix\?as=[\w.%@+-]+$")


@register.simple_tag(takes_context=True)
def evn_demo_signin(context):
    url, request = os.environ.get("EVN_DEMO_SIGNIN", ""), context.get("request")
    if not URL.match(url) or request is None or not request.get_host().startswith("localhost:") or "manual" in request.GET:
        return ""
    # A redirect, not a script: pretix's content security policy blocks inline scripts.
    nxt = request.GET.get("next", "/control/")
    if not nxt.startswith("/") or nxt.startswith("//"):
        nxt = "/control/"
    return format_html('<meta http-equiv="refresh" content="0;url={}">', f"{url}&next={quote(nxt, safe='')}")
