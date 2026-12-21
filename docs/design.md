# System design and verification

[Back to Syntaxis](../README.md)

## Scope

The initial database concept connected clients with security specialists. Syntaxis specializes that relationship into an incident response workflow. Assignments replace public bidding, the case timeline replaces an open forum and estimates replace payment processing. The application uses one relational database per workspace.

## Data model

```mermaid
erDiagram
    USER ||--o{ INCIDENT : reports
    USER o|--o{ INCIDENT : investigates
    INCIDENT ||--o{ EVENT : records
    USER ||--o{ EVENT : authors
    EVENT ||--o| ATTACHMENT : references
    INCIDENT ||--o{ QUOTE : receives
    USER ||--o{ QUOTE : proposes
```

The application uses Django templates, a small JavaScript chart renderer, Waitress and a local static asset directory. No third-party scripts or remote fonts load in the UI. PostgreSQL runs in Compose. SQLite supports a portable demo and personal workspace.

## Decisions and state

1. An administrator assigns a new case and moves it to triage.
2. The assigned analyst or administrator starts the investigation and records a resolution.
3. The reporting client or administrator accepts closure or reopens the case with a reason.
4. Reassignment returns an open case to triage and withdraws the pending estimate. Reopening preserves earlier resolution events. Closed cases remain readable.

Each case update runs in a database transaction. The submitted version must match the case version. PostgreSQL locks the case row during changes. SQLite uses immediate transactions. A stale form prompts the user to review fresh events before retrying.

## Privacy and evidence

Server-side queries scope incident views, activity, counts, downloads and exports by role. Staff notes are restricted to staff with case access. Client-safe exports omit those notes and file contents. The printable CSS hides staff notes. Shared evidence is visible to everyone with case access.

The application accepts up to 5 MiB per file. Supported formats are PDF, JPEG, PNG and UTF-8 TXT, LOG, CSV and JSON. It checks basic type markers and saves bytes in the database. Downloads compare a stored SHA-256 digest and return the file as an attachment. A matching digest alone establishes neither origin nor safety. The database has no application-level encryption or immutable audit archive.

## Interpretation

Open cases include new, triage and investigating stages. Critical counts refer to open incidents. Resolved totals include closed cases. The chart uses creation dates and the latest resolution dates by UTC day. Reopening removes the current resolution date until the next resolution. The event history retains the previous decisions. Accepted estimates are cumulative simulated credits, with at most one pending estimate per case.

## Verification

The automated suite covers the state machine, first administrator, team creation, demo separation, password login, role visibility, CSRF enforcement, staff notes, evidence integrity and input checks, estimate decisions, reassignment, stale updates, search and empty dashboards. Run it with `python manage.py test` in the configured environment. See the [manual walkthrough](demo.md) for the cross-role browser flow.

## Operational limits

Keep this build local. Before considering a network deployment, review identity management, MFA, TLS, session policies, centralized rate limiting, upload scanning, backup recovery, audit retention, data encryption and incident response procedures. No independent security assessment has been performed.
