# PostgreSQL workspace

[Back to Syntaxis](../README.md)

Use Docker Desktop with Linux containers and Docker Compose v2. The database stays on the Compose network. The web service binds to the host loopback interface on port 8787. Stop the Windows launcher before using this port.

## First launch

From the repository root, run this PowerShell block once. It generates a local database password and refuses to overwrite an existing configuration.

```powershell
if (Test-Path -LiteralPath .env) { throw "Existing configuration found" }
$secret = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
@("PGUSER=syntaxis","PGDATABASE=syntaxis","PGPASSWORD=$secret","PM_PORT=8787") | Set-Content -Encoding ascii -LiteralPath .env
Remove-Variable secret
docker compose build
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py create_owner
docker compose up -d
```

Keep the generated .env private. Follow the prompt to create the workspace administrator. Sign in at [the local dashboard](http://127.0.0.1:8787) and open Team to add accounts. Subsequent starts only need `docker compose up -d`. Check status with `docker compose ps` and stop with `docker compose down`. Preserve the named volumes. Recreating the database volume erases records and uploaded evidence.

## Data locations

- Standalone local mode stores `.runtime/desk.sqlite3` or `.runtime/demo.sqlite3` and a local secret key. Close the server before making an offline backup of that folder.
- Compose stores the PostgreSQL database in its pgdata volume and the application secret in its runtime volume. Retain the matching configuration and test backup restoration before using valuable data.
- The SQLite demo is independent of Compose. No data migration between modes is automatic.
- The web container uses a non-root application user. The database role created by the PostgreSQL image is for local development. Provide a separate least-privilege runtime role before any operational deployment.

## Troubleshooting

If a local port is busy, change PM_PORT in .env or use the standalone `--port` option. The Windows scripts expect the Python launcher. If `py` is missing, use the manual setup with the path to your Python executable. If you already use PostgreSQL environment variables in the current terminal, use a fresh shell without those variables for standalone SQLite.

Run `docker compose run --rm web python manage.py test` to exercise the PostgreSQL workflow in a temporary test database. This needs permission to create the test database. For local SQLite, run `.venv\Scripts\python.exe manage.py test` in PowerShell.
