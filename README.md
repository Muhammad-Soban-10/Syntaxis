# Syntaxis

**Cyber incident management** · Muhammad Soban

A client reports an unexpected sign-in. An administrator assigns an analyst, who reviews the evidence and documents the outcome. The client can accept the resolution or reopen the case. Syntaxis keeps that work in a shared timeline with a separate channel for staff notes.

![Syntaxis administrator dashboard with incident volume and severity breakdown](docs/overview.png)

[Walk through a case](docs/demo.md) · [PostgreSQL setup](docs/setup.md) · [System design and verification](docs/design.md) · [Mobile layout](docs/mobile.png)

## Start on Windows

Install Python 3.12 or 3.13 with the Windows Python launcher. Extract the full project into a writable folder. The first run needs internet access to install dependencies.

- **Start Demo.bat** launches 50 fictional incidents and a role chooser. Anyone with local access can switch roles in this mode. Use sample data only.
- **Start Workspace.bat** opens an independent, password-protected database. Create the initial administrator in the terminal. From **Team**, add at least one analyst and one client. Users can change their own passwords.

The launchers create a project-local virtual environment. Open [localhost](http://127.0.0.1:8787) if the browser does not open. Keep the terminal open during use and stop with Ctrl+C. Run one launcher at a time on the default port.

## What each role can do

| Role | Access | Decisions |
| --- | --- | --- |
| Client | Own incidents, shared messages and attachments | Report, review an estimate, accept a resolution or reopen a case |
| Analyst | Currently assigned incidents | Triage, change severity, add private staff notes, propose work and submit a resolution |
| Administrator | All incidents, workload and accounts | Assign or reassign work, review history, manage cases and create accounts |

All roles can search the cases they can access, download shared evidence, export a JSON summary and print a report. The estimates use simulated credits. No payment service is connected.

![An active case, including the assigned analyst, status, timeline and next steps](docs/case.png)

## Run from a terminal

From the project root on Windows PowerShell, using Python 3.13 as an example:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py --demo --browser
```

On Linux or macOS:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py --demo
```

Omit `--demo` for the password-protected workspace. Add `--port 8788` to change the port. The standalone version uses SQLite. The [Docker Compose configuration](docs/setup.md) runs Django with PostgreSQL 16 and stores records in a named volume.

## Local use and limitations

This is a local portfolio application. It has no production deployment, external alert ingestion, malware scanning or automated containment. Use synthetic examples for demonstrations. Protect the runtime folder, database and exports. The [design notes](docs/design.md) describe handling limits and remaining operational work.

Interface icons are adapted from [Lucide](https://lucide.dev/) under the [included license](LUCIDE-LICENSE.txt).
