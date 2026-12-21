from getpass import getpass
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from desk.models import User


class Command(BaseCommand):
    help = "Create the initial workspace administrator interactively"

    def handle(self, *args, **kwargs):
        if settings.DEMO or User.objects.exists():
            raise CommandError("Use only with an empty, non-demo workspace.")
        user = User(username=input("Administrator username: ").strip(), role="admin")
        password = getpass("Password: ")
        if password != getpass("Confirm password: "):
            raise CommandError("Passwords do not match.")
        try:
            validate_password(password, user)
            user.set_password(password)
            user.full_clean()
        except ValidationError as exc:
            raise CommandError(str(exc.messages)) from exc
        user.save()
        self.stdout.write("Administrator created.")
