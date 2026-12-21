import hashlib
from django.test import TestCase, Client, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse
from .models import User, Case, Attachment, Event, Quote


class Workflow(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user("owner", role="admin")
        cls.a = User.objects.create_user("analyst", role="analyst")
        cls.b = User.objects.create_user("second", role="analyst")
        cls.u = User.objects.create_user("reporter", role="client")
        cls.other = User.objects.create_user("other", role="client")
        cls.c = Case.objects.create(
            client=cls.u,
            title="Review this event",
            kind="mail",
            severity="medium",
            asset="Inbox",
            details="Unexpected message.",
        )
        cls.url = reverse("case", args=[cls.c.pk])

    def act(self, user, action, expected=302, **data):
        self.client.force_login(user)
        data.setdefault("version", self.c.version)
        res = self.client.post(self.url, {"action": action, **data})
        self.assertEqual(res.status_code, expected)
        self.c.refresh_from_db()

    def assign(self):
        self.act(self.admin, "assign", analyst=self.a.pk)

    def test_complete_lifecycle(self):
        self.assign()
        self.assertEqual(self.c.stage, "triage")
        self.act(self.a, "investigate")
        self.act(self.a, "priority", severity="high", reason="Confirmed impact")
        self.assertEqual(self.c.severity, "high")
        self.act(self.a, "resolve", resolution="Reviewed")
        self.assertIsNotNone(self.c.resolved)
        self.act(self.u, "reopen", reason="Issue persists")
        self.assertIsNone(self.c.resolved)
        self.act(self.a, "investigate")
        self.act(self.a, "resolve", resolution="Confirmed resolution")
        self.act(self.u, "close")
        self.assertEqual(self.c.stage, "closed")
        self.act(self.a, "message", 403, message="late")
        self.assertEqual(self.c.events.count(), 8)

    def test_role_scope(self):
        self.assign()
        for user in (self.other, self.b):
            self.client.force_login(user)
            for path in (self.url, self.url + "export/"):
                self.assertEqual(self.client.get(path).status_code, 404)
            self.assertNotContains(self.client.get("/incidents/"), self.c.title)
            self.assertEqual(self.client.get("/team/").status_code, 403)
        self.act(self.u, "note", 403, message="denied")
        self.act(self.a, "close", 403)
        self.act(self.u, "assign", 403, analyst=self.a.pk)
        self.assertEqual(self.client.get("/").context["open_count"], 1)

    def test_reassign(self):
        self.assign()
        self.act(self.a, "quote", credits=90, scope="Assessment")
        self.act(self.admin, "assign", analyst=self.b.pk)
        self.act(self.a, "note", 404, message="not assigned")
        self.assertEqual(Quote.objects.get().status, "Withdrawn")

    def test_private_timeline_and_export(self):
        self.assign()
        self.act(self.a, "note", message="Staff confidential")
        self.act(self.a, "message", message="Client update")
        self.client.force_login(self.u)
        for url in (self.url, "/activity/", self.url + "export/"):
            res = self.client.get(url)
            self.assertNotContains(res, "Staff confidential")
            self.assertContains(res, "Client update")

    def test_stale_version(self):
        self.act(self.u, "message", message="One")
        self.act(self.u, "message", message="Two", version=1)
        self.assertEqual(self.c.events.count(), 1)

    def test_credits(self):
        self.assign()
        self.act(self.a, "quote", credits=0, scope="Invalid")
        self.assertFalse(Quote.objects.exists())
        self.act(self.a, "quote", credits=50, scope="Log review")
        q = Quote.objects.get()
        self.act(self.a, "accept", 403, quote_id=q.pk)
        self.act(self.u, "accept", quote_id=q.pk)
        self.act(self.u, "decline", quote_id=q.pk)
        self.assertEqual(Quote.objects.get().status, "Accepted")
        self.assertContains(self.client.get("/estimates/"), "50 credits accepted")

    def test_download(self):
        self.act(self.u, "upload", file=SimpleUploadedFile("a.txt", b"hello"))
        att = Attachment.objects.get()
        self.assertEqual(att.digest, hashlib.sha256(b"hello").hexdigest())
        url = reverse("download", args=[att.pk])
        response = self.client.get(url)
        self.assertEqual(response.content, b"hello")
        self.assertIn("attachment", response["Content-Disposition"])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        att.data = b"changed"
        att.save()
        self.client.force_login(self.u)
        self.assertEqual(self.client.get(url).status_code, 409)

    def test_attachment_validation(self):
        for name, raw in [
            ("empty.txt", b""),
            ("invalid.pdf", b"text"),
            ("large.log", b"a" * 5242881),
            ("a.txt", b"\x00"),
        ]:
            self.act(self.u, "upload", file=SimpleUploadedFile(name, raw))
        self.assertFalse(Attachment.objects.exists())
        self.assertFalse(Event.objects.exists())

    def test_client_reporting_and_filters(self):
        self.client.force_login(self.u)
        result = self.client.post(
            "/incidents/new/",
            {
                "title": "Access alert",
                "details": "Unexpected event",
                "severity": "low",
                "kind": "key",
                "asset": "Desktop",
                "client": self.other.pk,
            },
        )
        self.assertEqual(result.status_code, 302)
        self.assertEqual(Case.objects.get(title="Access alert").client, self.u)
        result = self.client.get("/incidents/?q=Desktop&severity=low&status=open")
        self.assertContains(result, "Access alert")
        self.assertNotContains(result, self.c.title)
        self.assertEqual(
            self.client.get("/?days=14").context["chart"]["reported"][-1], 2
        )

    def test_login_required_and_csrf(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.u)
        self.assertEqual(client.post(self.url, {"action": "close"}).status_code, 403)

    @override_settings(DEMO=False)
    def test_non_demo_login(self):
        self.admin.set_password("RandomExampleOnly882!")
        self.admin.save()
        self.assertEqual(
            self.client.post("/login/", {"persona": "admin"}).status_code, 200
        )
        self.assertEqual(
            self.client.post(
                "/login/", {"username": "owner", "password": "RandomExampleOnly882!"}
            ).status_code,
            302,
        )
        self.assertEqual(self.client.get("/team/").status_code, 200)
        with self.assertRaises(CommandError):
            call_command("seed_demo")

    def test_empty_overview(self):
        self.client.force_login(self.other)
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(sum(res.context["chart"]["severities"]), 0)


@override_settings(DEMO=False)
class Onboarding(TestCase):
    def test_owner_and_account_creation(self):
        from unittest.mock import patch
        import secrets
        from io import StringIO

        password = secrets.token_urlsafe(25)
        with patch("builtins.input", return_value="initialowner"), patch(
            "desk.management.commands.create_owner.getpass", return_value=password
        ):
            call_command("create_owner", stdout=StringIO())
        with self.assertRaises(CommandError):
            call_command("create_owner")
        self.assertTrue(self.client.login(username="initialowner", password=password))
        for role in ("client", "analyst"):
            name = role + "member"
            result = self.client.post(
                "/team/",
                {
                    "username": name,
                    "role": role,
                    "password1": password,
                    "password2": password,
                },
            )
            self.assertEqual(result.status_code, 302)
            self.assertTrue(
                User.objects.get(username=name, role=role).check_password(password)
            )
        self.assertEqual(User.objects.filter(role="admin").count(), 1)

    @override_settings(DEMO=True)
    def test_demo_is_separate_and_repeatable(self):
        from io import StringIO

        for _ in range(2):
            call_command("seed_demo", stdout=StringIO())
        self.assertEqual(Case.objects.count(), 50)
        self.assertFalse(User.objects.filter(demo=False).exists())
        self.assertEqual(
            self.client.post("/login/", {"persona": "admin"}).status_code, 302
        )
        self.assertEqual(self.client.post("/team/", {"role": "admin"}).status_code, 403)
