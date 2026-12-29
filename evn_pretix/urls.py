from django.urls import re_path

from . import views

# Root addresses on the main ticket site (AGENTS.md).
urlpatterns = [
    re_path(r"^evn/etus/organizations/$", views.organization, name="etus-organization"),
    re_path(r"^evn/etus/events/$", views.event, name="etus-event"),
]
