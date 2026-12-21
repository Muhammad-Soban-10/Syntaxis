from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from desk.models import Case, User, Event, Quote


class Command(BaseCommand):
    help = "Populate an empty demonstration workspace with fictional activity"

    @transaction.atomic
    def handle(self, *args, **kwargs):
        if not settings.DEMO:
            raise CommandError("Demo mode is disabled.")
        if User.objects.exists():
            if User.objects.filter(demo=False).exists():
                raise CommandError(
                    "Refusing to use a workspace containing regular accounts."
                )
            return

        def person(username, name, role):
            first, last = name.split()
            return User.objects.create_user(
                username,
                password=None,
                role=role,
                first_name=first,
                last_name=last,
                demo=True,
            )

        admin = person("admin", "Muhammad Soban", "admin")
        analysts = [
            person("analyst", "Zara Malik", "analyst"),
            person("ali", "Ali Khan", "analyst"),
            person("hina", "Hina Noor", "analyst"),
        ]
        clients = [
            person("client", "Sara Ahmed", "client"),
            person("umar", "Umar Iqbal", "client"),
        ]
        examples = [
            (
                "Unusual sign-in activity",
                "key",
                "Identity portal",
                "A user received sign-in notifications outside normal working hours.",
            ),
            (
                "Suspicious invoice email",
                "mail",
                "Finance inbox",
                "An unexpected vendor invoice arrived with an unfamiliar reply address.",
            ),
            (
                "Unexpected outbound traffic",
                "network",
                "Office gateway",
                "Monitoring flagged a change in outbound traffic volume.",
            ),
            (
                "Storage permissions changed",
                "cloud",
                "Project workspace",
                "The access review shows a sharing setting changed overnight.",
            ),
            (
                "Endpoint protection offline",
                "monitor",
                "Design laptop",
                "The endpoint stopped reporting its protection status.",
            ),
            (
                "Shared folder access review",
                "database",
                "Team drive",
                "A folder owner reported unexpected access to project records.",
            ),
            (
                "Unrecognized mailbox rule",
                "mail",
                "Support inbox",
                "A forwarding rule appeared after a mailbox migration.",
            ),
            (
                "New device enrollment",
                "key",
                "Device portal",
                "An employee needs confirmation that the recorded device belongs to them.",
            ),
            (
                "Cloud service interruption",
                "cloud",
                "Files service",
                "The sync service has stopped updating client devices.",
            ),
            (
                "Repeated VPN disconnects",
                "network",
                "Remote access",
                "An employee reported a series of unexpected session closures.",
            ),
            (
                "New software notification",
                "monitor",
                "Workstation",
                "An application appeared after an unplanned restart.",
            ),
            (
                "Document sharing alert",
                "database",
                "Records archive",
                "A notification flagged a document shared outside the team.",
            ),
        ]
        now = timezone.now()
        i = 0
        for offset, n in enumerate([4, 7, 3, 6, 4, 5, 2, 4, 3, 2, 3, 2, 3, 2]):
            for j in range(n):
                t, k, a, d = examples[i % len(examples)]
                if i >= 12:
                    t += " · " + ["West", "North", "East", "South"][i // 12 - 1]
                created = now - timedelta(
                    days=offset, minutes=[8, 24, 52, 94, 125, 151, 170][j]
                )
                stage = (
                    [
                        "active",
                        "new",
                        "triage",
                        "active",
                        "resolved",
                        "new",
                        "active",
                        "triage",
                        "active",
                        "closed",
                    ][i]
                    if i < 10
                    else ["closed", "resolved", "active", "closed", "triage"][i % 5]
                )
                sev = [
                    "critical",
                    "high",
                    "medium",
                    "high",
                    "low",
                    "medium",
                    "high",
                    "low",
                    "medium",
                    "low",
                    "critical",
                    "medium",
                ][i % 12]
                client = clients[(i // 2) % 2]
                analyst = analysts[i % 3]
                updated = created + timedelta(minutes=0 if stage == "new" else 5)
                done = stage in ("resolved", "closed")
                result = (
                    "Reviewed the reported change with the asset owner and verified expected operation."
                    if done
                    else ""
                )
                c = Case.objects.create(
                    title=t,
                    kind=k,
                    details=d,
                    asset=a,
                    client=client,
                    severity=sev,
                    stage=stage,
                    created=created,
                    updated=updated,
                    analyst=None if stage == "new" else analyst,
                    resolved=updated if done else None,
                    resolution=result,
                )

                def add(minutes, who, action, body=""):
                    Event.objects.create(
                        case=c,
                        date=created + timedelta(minutes=minutes),
                        actor=who,
                        action=action,
                        body=body,
                    )

                add(
                    0,
                    client,
                    "Incident reported",
                    c.get_severity_display() + " severity",
                )
                if stage != "new":
                    add(1, admin, "Analyst assigned", analyst.label)
                if stage not in ("new", "triage"):
                    add(2, analyst, "Investigation started")
                if i in (0, 3, 6):
                    q = Quote.objects.create(
                        case=c,
                        creator=analyst,
                        units=120 + i * 20,
                        scope="Review the alert and document findings",
                        date=created + timedelta(minutes=3),
                        status="Pending" if i == 0 else "Accepted",
                    )
                    add(
                        3,
                        analyst,
                        "Estimate proposed",
                        f"#{q.pk} · {q.units} demo credits",
                    )
                    if i:
                        add(
                            4,
                            client,
                            "Estimate accepted",
                            f"#{q.pk} · {q.units} demo credits",
                        )
                if done:
                    add(4, analyst, "Resolution submitted", result)
                    if stage == "closed":
                        add(5, client, "Incident closed")
                i += 1
        self.stdout.write(f"Created {i} sample cases.")
