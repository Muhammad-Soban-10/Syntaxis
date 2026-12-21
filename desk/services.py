import hashlib
from pathlib import Path

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.utils import timezone
from django.utils.text import get_valid_filename

from .models import Attachment, Case, Event, Quote, User


def visible(user):
    qs = Case.objects.all()
    if user.role == "admin":
        return qs
    if user.role == "analyst":
        return qs.filter(analyst=user)
    return qs.filter(client=user)


def activity(user):
    qs = Event.objects.filter(case__in=visible(user)).select_related("actor", "case")
    return qs.filter(internal=False) if user.role == "client" else qs


def options(user, case):
    allowed = []
    if user.role == "admin" and case.opened:
        allowed += ["assign"]
    if user.role != "client" and case.opened:
        allowed += ["priority", "note"]
        if case.analyst_id and case.stage == "triage":
            allowed += ["investigate"]
        if case.analyst_id and case.stage == "active":
            allowed += ["resolve"]
        if case.analyst_id and not case.quotes.filter(status="Pending").exists():
            allowed += ["quote"]
    if case.stage == "resolved" and user.role in ("client", "admin"):
        allowed += ["close", "reopen"]
    if case.stage != "closed":
        allowed += ["message", "upload"]
        if user.role == "client":
            allowed += ["accept", "decline"]
    return allowed


def field(post, name, limit):
    v = post.get(name, "").strip()
    if not v or len(v) > limit or "\x00" in v:
        raise ValueError(f"Enter a valid {name} (up to {limit} characters).")
    return v


def attachment(upload):
    if not upload or not 0 < upload.size <= 5242880:
        raise ValueError("Choose a non-empty file of at most 5 MB.")
    data = upload.read()
    ext = Path(upload.name).suffix.lower()
    if ext in (".txt", ".log", ".csv", ".json"):
        try:
            data.decode("utf-8")
        except UnicodeError:
            raise ValueError("Use UTF-8 for text evidence.") from None
        if b"\x00" in data:
            raise ValueError("Binary data is not accepted as text.")
    elif ext not in (".pdf", ".png", ".jpg", ".jpeg") or not data.startswith(
        {
            ".pdf": b"%PDF-",
            ".png": b"\x89PNG\r\n\x1a\n",
            ".jpg": b"\xff\xd8\xff",
            ".jpeg": b"\xff\xd8\xff",
        }[ext]
    ):
        raise ValueError("Select a valid PDF, PNG, JPEG, TXT, LOG, CSV or JSON file.")
    return dict(
        name=get_valid_filename("file-" + upload.name)[5:][-110:] or "attachment" + ext,
        size=len(data),
        data=data,
        digest=hashlib.sha256(data).hexdigest(),
    )


@transaction.atomic
def change(user, pk, post, files):
    try:
        case = visible(user).select_for_update().get(pk=pk)
    except Case.DoesNotExist:
        raise Http404 from None
    op = post.get("action")
    if str(case.version) != post.get("version"):
        raise ValueError(
            "This case has changed. Check the latest timeline before trying again."
        )
    if op not in options(user, case):
        raise PermissionDenied
    body = ""
    internal = op == "note"
    file = None
    if op == "assign":
        uid = post.get("analyst", "")
        analyst = User.objects.filter(
            role="analyst",
            is_active=True,
            pk=int(uid) if uid.isdecimal() and len(uid) < 12 else 0,
        ).first()
        if not analyst or case.analyst_id == analyst.pk:
            raise ValueError("Select a different, active analyst.")
        case.analyst = analyst
        case.stage = "triage"
        title = "Analyst assigned"
        body = analyst.label + " · In triage"
        case.quotes.filter(status="Pending").update(status="Withdrawn")
    elif op == "priority":
        severity = post.get("severity")
        if severity not in dict(Case.SEVERITIES) or severity == case.severity:
            raise ValueError("Choose a different severity.")
        title = f"Severity changed from {case.severity} to {severity}"
        body = field(post, "reason", 500)
        case.severity = severity
    elif op == "investigate":
        case.stage = "active"
        title = "Investigation started"
    elif op == "resolve":
        body = field(post, "resolution", 4000)
        case.resolution = body
        case.resolved = timezone.now()
        case.stage = "resolved"
        title = "Resolution submitted"
    elif op == "reopen":
        case.stage = "triage"
        case.resolved = None
        case.resolution = ""
        title = "Incident reopened"
        body = field(post, "reason", 1000)
    elif op == "close":
        case.stage = "closed"
        case.quotes.filter(status="Pending").update(status="Withdrawn")
        title = "Incident closed"
    elif op in ("message", "note"):
        body = field(post, "message", 3000)
        title = "Internal note" if internal else "Message"
    elif op == "upload":
        file = attachment(files.get("file"))
        title = "Evidence added"
        body = file["name"]
    elif op == "quote":
        units = field(post, "credits", 6)
        if not units.isascii() or not units.isdecimal() or int(units) < 1:
            raise ValueError("Credits must be a positive whole number.")
        scope = field(post, "scope", 240)
        q = Quote.objects.create(case=case, creator=user, units=int(units), scope=scope)
        title = "Estimate proposed"
        body = f"#{q.pk} · {q.units} demo credits · {scope}"
    elif op in ("accept", "decline"):
        q = case.quotes.filter(status="Pending").first()
        if not q or post.get("quote_id") != str(q.pk):
            raise ValueError("This estimate is no longer pending.")
        q.status = "Accepted" if op == "accept" else "Declined"
        q.save(update_fields=["status"])
        title = "Estimate " + q.status.lower()
        body = f"#{q.pk} · {q.units} demo credits · {q.scope}"
    else:
        raise PermissionDenied
    event = Event.objects.create(
        case=case, actor=user, action=title, body=body, internal=internal
    )
    if file:
        Attachment.objects.create(event=event, **file)
    case.updated = event.date
    case.version += 1
    case.save()
