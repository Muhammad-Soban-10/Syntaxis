from django.urls import path
from django.conf import settings
from django.contrib.auth.views import PasswordChangeView
from . import views as v

urlpatterns = [
    path("", v.home, name="home"),
    path("login/", v.signin, name="login"),
    path("logout/", v.signout, name="logout"),
    path("incidents/", v.incidents, name="incidents"),
    path("incidents/new/", v.report, name="report"),
    path("incidents/<int:pk>/", v.detail, name="case"),
    path("incidents/<int:pk>/export/", v.export, name="export"),
    path("evidence/<int:pk>/", v.download, name="download"),
    path("activity/", v.history, name="activity"),
    path("estimates/", v.estimates, name="estimates"),
    path("team/", v.team, name="team"),
]

if not settings.DEMO:
    urlpatterns.append(
        path(
            "password/",
            PasswordChangeView.as_view(template_name="password.html", success_url="/"),
            name="password",
        )
    )
