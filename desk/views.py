from datetime import timedelta
import hashlib

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Count, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Case, Event, Attachment, User, Quote
from .services import activity, change, visible, options


def shell(request):
    context = {
        "demo": settings.DEMO,
        "stages": Case.STAGES,
        "severities": Case.SEVERITIES,
        "kinds": Case.KINDS,
        "section": request.resolver_match.url_name if request.resolver_match else "",
    }
    if request.user.is_authenticated:
        context["recent"] = activity(request.user)[:5]
        context["open_count"] = (
            visible(request.user).exclude(stage__in=["resolved", "closed"]).count()
        )
    return context


def signin(request):
    if request.user.is_authenticated:
        return redirect("home")
    if request.method == "POST":
        if settings.DEMO:
            user = User.objects.filter(
                username=request.POST.get("persona"), demo=True, is_active=True
            ).first()
        else:
            name = request.POST.get("username", "")[:150]
            key = (
                "attempts-"
                + hashlib.sha256(
                    (name + ":" + str(request.META.get("REMOTE_ADDR"))).encode()
                ).hexdigest()
            )
            tries = cache.get(key, 0)
            if tries >= 6:
                messages.error(request, "Too many attempts. Try again in five minutes.")
                return render(request, "login.html", status=429)
            user = authenticate(
                request, username=name, password=request.POST.get("password", "")
            )
            if not user or user.demo:
                cache.set(key, tries + 1, 300)
                user = None
            else:
                cache.delete(key)
        if user:
            login(request, user)
            return redirect("home")
        messages.error(request, "Could not sign in. Check your account details.")
    return render(request, "login.html")


@require_POST
def signout(request):
    logout(request)
    return redirect("login")


def totals(qs, attr):
    return {r[attr]: r["n"] for r in qs.values(attr).annotate(n=Count("pk")).order_by()}


@login_required
def home(request):
    qs = visible(request.user)
    opened = qs.exclude(stage__in=["closed", "resolved"])
    days = (
        int(request.GET.get("days"))
        if request.GET.get("days") in ("7", "14", "30")
        else 7
    )
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    dates = [start + timedelta(days=i) for i in range(days)]

    def series(field):
        counts = totals(
            qs.filter(**{field + "__date__gte": start}).annotate(day=TruncDate(field)),
            "day",
        )
        return [counts.get(d, 0) for d in dates]

    levels = totals(opened, "severity")
    stages = totals(qs, "stage")
    chart = {
        "dates": [d.strftime("%b %d") for d in dates],
        "reported": series("created"),
        "resolved": series("resolved"),
        "severities": [levels.get(k, 0) for k, _ in Case.SEVERITIES],
    }
    cards = [
        ("All incidents", qs.count(), "layers", "all", ""),
        ("Open incidents", opened.count(), "activity", "open", "?status=open"),
        (
            "Critical",
            levels.get("critical", 0),
            "alert",
            "critical",
            "?status=open&severity=critical",
        ),
        (
            "Resolved",
            stages.get("resolved", 0) + stages.get("closed", 0),
            "check",
            "resolved",
            "?status=done",
        ),
    ]
    return render(
        request,
        "home.html",
        dict(
            chart=chart,
            cards=cards,
            days=days,
            periods=[7, 14, 30],
            levels=[(k, v, levels.get(k, 0)) for k, v in Case.SEVERITIES],
            cases=qs.select_related("analyst", "client")[:6],
        ),
    )


@login_required
def incidents(request):
    qs = visible(request.user).select_related("analyst", "client")
    q = request.GET.get("q", "").strip()[:100]
    if q:
        match = Q(title__icontains=q) | Q(asset__icontains=q)
        ref = q.upper().removeprefix("INC-")
        if ref.isdecimal() and len(ref) < 15:
            match |= Q(pk=int(ref))
        qs = qs.filter(match)
    status = request.GET.get("status", "")
    if status in ("open", "done"):
        qs = qs.filter(
            stage__in=(
                ["new", "triage", "active"]
                if status == "open"
                else ["resolved", "closed"]
            )
        )
    elif status in dict(Case.STAGES):
        qs = qs.filter(stage=status)
    severity = request.GET.get("severity", "")
    if severity in dict(Case.SEVERITIES):
        qs = qs.filter(severity=severity)
    items = Paginator(qs, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(
        request,
        "incidents.html",
        dict(
            cases=items, query=q, status=status, sev=severity, params=params.urlencode()
        ),
    )


class ReportForm(forms.ModelForm):
    class Meta:
        model = Case
        fields = ["title", "kind", "severity", "asset", "details"]
        labels = {
            "title": "Incident title",
            "kind": "Category",
            "asset": "Affected asset",
            "details": "What happened?",
        }
        widgets = {
            "details": forms.Textarea(
                attrs={
                    "rows": 5,
                    "placeholder": "Include timing and impact. Leave out passwords and access tokens.",
                }
            ),
            "title": forms.TextInput(
                attrs={"placeholder": "A short description of the incident"}
            ),
            "asset": forms.TextInput(
                attrs={"placeholder": "Device, account or service"}
            ),
        }


@login_required
def report(request):
    if request.user.role == "analyst":
        raise PermissionDenied
    form = ReportForm(request.POST if request.method == "POST" else None)
    if request.user.role == "admin":
        form.fields["client"] = forms.ModelChoiceField(
            User.objects.filter(role="client", is_active=True)
        )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            case = form.save(commit=False)
            case.client = form.cleaned_data.get("client", request.user)
            case.save()
            Event.objects.create(
                case=case,
                actor=request.user,
                action="Incident reported",
                body=case.get_severity_display() + " severity",
            )
        messages.success(request, case.ref + " created. You can now attach evidence.")
        return redirect("case", pk=case.pk)
    return render(request, "report.html", {"form": form})


@login_required
def detail(request, pk):
    case = get_object_or_404(visible(request.user), pk=pk)
    if request.method == "POST":
        try:
            change(request.user, pk, request.POST, request.FILES)
            messages.success(request, "Incident updated.")
        except ValueError as e:
            messages.error(request, str(e))
        return redirect("case", pk=pk)
    events = activity(request.user).filter(case=case)
    files = (
        Attachment.objects.filter(event__in=events)
        .defer("data")
        .select_related("event")
    )
    return render(
        request,
        "case.html",
        dict(
            case=case,
            ops=options(request.user, case),
            events=events,
            files=files,
            quotes=case.quotes.all(),
            analysts=User.objects.filter(role="analyst", is_active=True),
        ),
    )


@login_required
def download(request, pk):
    file = get_object_or_404(
        Attachment.objects.select_related("event"),
        pk=pk,
        event__in=activity(request.user),
    )
    blob = bytes(file.data)
    if hashlib.sha256(blob).hexdigest() != file.digest:
        return HttpResponse("File integrity check failed.", status=409)
    response = HttpResponse(blob, content_type="application/octet-stream")
    from django.utils.http import content_disposition_header

    response["Content-Disposition"] = content_disposition_header(True, file.name)
    return response


@login_required
def export(request, pk):
    c = get_object_or_404(visible(request.user), pk=pk)
    entries = activity(request.user).filter(case=c, internal=False)
    payload = {
        "reference": c.ref,
        "title": c.title,
        "category": c.get_kind_display(),
        "details": c.details,
        "asset": c.asset,
        "client": c.client.label,
        "analyst": c.analyst.label if c.analyst else None,
        "severity": c.severity,
        "stage": c.stage,
        "resolution": c.resolution,
        "created": c.created,
        "updated": c.updated,
        "events": [
            dict(action=e.action, body=e.body, author=e.actor.label, date=e.date)
            for e in entries
        ],
        "attachments": list(
            Attachment.objects.filter(event__in=entries).values(
                "name", "size", "digest"
            )
        ),
    }
    response = JsonResponse(payload, json_dumps_params={"indent": 2})
    response["Content-Disposition"] = f'attachment; filename="{c.ref}.json"'
    return response


@login_required
def history(request):
    return render(
        request,
        "history.html",
        {
            "events": Paginator(activity(request.user), 25).get_page(
                request.GET.get("page")
            )
        },
    )


@login_required
def estimates(request):
    quotes = Quote.objects.filter(case__in=visible(request.user)).select_related(
        "case", "creator"
    )
    accepted = quotes.filter(status="Accepted").aggregate(n=Sum("units"))["n"] or 0
    return render(request, "estimates.html", {"quotes": quotes, "accepted": accepted})


class MemberForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "first_name", "last_name", "role"]


@login_required
def team(request):
    if request.user.role != "admin":
        raise PermissionDenied
    form = MemberForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if settings.DEMO:
            raise PermissionDenied
        if form.is_valid():
            form.save()
            messages.success(request, "Account created.")
            return redirect("team")
    people = User.objects.annotate(
        work=Count("cases", filter=Q(cases__stage__in=["triage", "active"]))
    ).order_by("role", "username")
    return render(request, "team.html", {"people": people, "form": form})
