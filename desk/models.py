from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    ROLES = (("client", "Client"), ("analyst", "Analyst"), ("admin", "Administrator"))
    role = models.CharField(max_length=12, choices=ROLES)
    demo = models.BooleanField(default=False)

    @property
    def label(self):
        return self.get_full_name() or self.username

    @property
    def initials(self):
        return "".join(x[0] for x in self.label.split()[:2]).upper()


class Case(models.Model):
    STAGES = (
        ("new", "New"),
        ("triage", "In triage"),
        ("active", "Investigating"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    )
    SEVERITIES = (
        ("critical", "Critical"),
        ("high", "High"),
        ("medium", "Medium"),
        ("low", "Low"),
    )
    KINDS = (
        ("mail", "Phishing"),
        ("key", "Account access"),
        ("database", "Data exposure"),
        ("monitor", "Endpoint"),
        ("cloud", "Cloud"),
        ("network", "Network"),
        ("other", "Other"),
    )
    title = models.CharField(max_length=140)
    details = models.TextField(max_length=6000)
    asset = models.CharField(max_length=120)
    kind = models.CharField(max_length=12, choices=KINDS)
    severity = models.CharField(max_length=10, choices=SEVERITIES)
    stage = models.CharField(max_length=12, choices=STAGES, default="new")
    client = models.ForeignKey(User, on_delete=models.PROTECT, related_name="reports")
    analyst = models.ForeignKey(
        User, on_delete=models.PROTECT, null=True, blank=True, related_name="cases"
    )
    created = models.DateTimeField(default=timezone.now, db_index=True)
    updated = models.DateTimeField(default=timezone.now)
    resolved = models.DateTimeField(null=True, blank=True)
    resolution = models.TextField(blank=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ("-updated", "-pk")
        indexes = [models.Index(fields=["stage", "severity"])]

    @property
    def ref(self):
        return f"INC-{self.pk:04d}"

    @property
    def opened(self):
        return self.stage not in ("closed", "resolved")


class Event(models.Model):
    case = models.ForeignKey(Case, on_delete=models.PROTECT, related_name="events")
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=100)
    body = models.TextField(blank=True)
    internal = models.BooleanField(default=False)
    date = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-date", "-pk")


class Attachment(models.Model):
    event = models.OneToOneField(Event, on_delete=models.PROTECT, related_name="file")
    name = models.CharField(max_length=110)
    data = models.BinaryField()
    size = models.PositiveIntegerField()
    digest = models.CharField(max_length=64)


class Quote(models.Model):
    case = models.ForeignKey(Case, on_delete=models.PROTECT, related_name="quotes")
    creator = models.ForeignKey(User, on_delete=models.PROTECT)
    units = models.PositiveIntegerField()
    scope = models.CharField(max_length=240)
    status = models.CharField(max_length=12, default="Pending")
    date = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-pk",)
        constraints = [
            models.UniqueConstraint(
                fields=["case"],
                condition=models.Q(status="Pending"),
                name="one_open_quote",
            ),
            models.CheckConstraint(
                condition=models.Q(units__gt=0), name="positive_quote"
            ),
        ]
