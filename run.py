"""Local-only entry point. Run with --demo for a separate fictional workspace."""

import argparse
import os
import threading
import webbrowser


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--container", action="store_true")
    args = parser.parse_args()
    os.environ["PM_DEMO"] = "1" if args.demo else "0"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "desk.settings")
    import django

    django.setup()
    from django.core.management import call_command
    from django.core.wsgi import get_wsgi_application
    from waitress import serve
    from desk.models import User

    call_command("migrate", interactive=False, verbosity=0)
    if args.demo:
        call_command("seed_demo")
    elif not User.objects.exists():
        call_command("create_owner")
    url = f"http://127.0.0.1:{args.port}"
    print(f"Syntaxis | {url} | Press Ctrl+C to stop", flush=True)
    if args.browser:
        threading.Timer(1.3, webbrowser.open, args=[url]).start()
    serve(
        get_wsgi_application(),
        host="0.0.0.0" if args.container else "127.0.0.1",
        port=args.port,
        threads=6,
        max_request_body_size=6 * 1024 * 1024,
    )


if __name__ == "__main__":
    main()
