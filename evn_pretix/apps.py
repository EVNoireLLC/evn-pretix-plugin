from pathlib import Path

from pretix.base.plugins import PluginConfig


class EvnPretixApp(PluginConfig):
    name = "evn_pretix"
    verbose_name = "EVNOIRE events"

    class PretixPluginMeta:
        name = "EVNOIRE: registrant list before the event"
        author = "EVHybridNoire"
        version = "1.2.0"
        category = "FEATURE"
        description = (
            "Schedules pretix's own registrant exports (Excel and PDF) to be emailed "
            "to the organizer's staff two hours before each event. Creates an organization and invites its "
            "organizer when ElectrifyingTheUS asks with a signed request."
        )

    def ready(self):
        from . import brand, signals, tickets  # NOQA

        # Our sign-in, error and email footer templates (brand.py) come before pretix's own. pretix puts its data
        # folder's templates first in the same way; Django builds its template engine only at the first page, after this.
        from django.conf import settings
        here = Path(__file__).parent
        settings.TEMPLATES[0]["DIRS"].insert(0, str(here / "overrides"))
        # The same for the browser tab icon on staff pages: collectstatic then publishes ours under pretix's names.
        settings.STATICFILES_DIRS.insert(0, str(here / "static_first"))
