# evn-pretix-plugin

EVNOIRE's plugin for [pretix](https://pretix.eu), used on the ticket pages of [ElectrifyingTheUS](https://electrifyingtheus.com).
It is published here so that everyone who uses those pages can get its source code.

This is our own plugin for pretix.
It is not pretix, and it is not made, approved or supported by the makers of pretix.
pretix itself runs unchanged and is available at <https://github.com/pretix/pretix>.

## What it does

- Emails a registrant list to the event's staff two hours before each event.
- Gives the shop, the staff pages, emails, error pages and the PDF ticket ElectrifyingTheUS's look.
- Shows each ticket with its QR code on the order page.
- Creates an organization or an event when ElectrifyingTheUS asks with a signed request.
- Fixes a few names and labels for screen readers.

The credit to pretix and the link to the source code stay at the bottom of every web page, as pretix's license asks.

## Install

Tested with pretix 2026.10.2.

```sh
pip install git+https://github.com/EVNoireLLC/evn-pretix-plugin@v1.2.0
```

The look, texts and logos are ElectrifyingTheUS's.
To use the plugin for something else, replace them first.

## License

Copyright EVNOIRE.
The code is under the GNU Affero General Public License, version 3 (`LICENSE`).

Not under that license:

- The ElectrifyingTheUS name and logos (`evn_pretix/static/evn_pretix/brand/`, `evn_pretix/static_first/`) belong to ElectrifyingTheUS. They are here because the running site uses them. Do not use them for anything else.
- Liberation Sans (`evn_pretix/static/evn_pretix/fonts/`) is under the SIL Open Font License, next to the font files.

pretix is a trademark of its owner.
We use the name only to say what this plugin works with.
