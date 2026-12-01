# Public classroom demo

Use the standalone `compose.production.yaml` on the computer running Docker.
Cloudflare Tunnel connects `https://gruk.bid` to the app without opening router,
Flask or SQL Server ports. Keep that computer awake during the demo. The normal
`docker compose up` setup remains local and uses a separate database volume.

The configuration is tested locally; the real domain and tunnel still need to be
configured and checked before inviting classmates. Do not combine the production
file with `docker-compose.yml` or expose the local teaching stack to the Internet.

## Prepare privately

Copy `.env.production.example` to `.env.production`. Set `PUBLIC_HOST` to your
domain without `https://`. Replace all four password/key placeholders with
different random values; keep the file private. It is excluded from Git and the
Docker image. For example, generate each value with a local Python installation:

```powershell
python -c "import secrets; print('Gruk!' + secrets.token_urlsafe(32))"
```

`GRUK_PASSWORD` is the private website administrator password (minimum 10 characters).
Keep its actual value only in the ignored environment file and provide it privately
to markers. Do not put it in the README, sample configuration or source code.
`DB_ADMIN_PASSWORD`
is used only by SQL Server and the explicit setup job; the running app receives
the restricted `DB_APP_PASSWORD` instead. Keep SQL passwords unchanged after
initial setup unless deliberately rotating the corresponding SQL login.

Run these commands from the repository root in PowerShell:

```powershell
$demo = @('compose', '--env-file', '.env.production', '-f', 'compose.production.yaml')
docker @demo build
docker @demo --profile setup run --rm setup
docker @demo up -d app
docker @demo ps
docker @demo logs --tail 30 app
```

Wait for the app to be healthy. This starts no public connection. Setup creates
the fantasy store, enables `gruk` with your private password and `grog / ale` as a
public regular customer, and disables unused sample accounts and extra administrators.
Supply Gruk's live credentials privately to markers; `gruk / axe` does not work publicly.
People sharing Grog have separate browser carts and action limits but share its
profile and orders. Guests can browse and enter the auction
placeholder without a customer account. Live bidding is not implemented yet.

Setup preserves store records when repeated. It applies migrations and updates
the private Gruk password if changed, and ensures Grog uses `ale` with regular-user
permissions. Normal app restarts neither run setup nor
reset passwords/data. Database reset is unavailable through the public website.

## Connect the domain

After reviewing the security changes and approving deployment:

1. In Cloudflare, create a remotely managed Cloudflare Tunnel for the domain.
   Put its connector token in `TUNNEL_TOKEN` in `.env.production`.
2. Add a published application route for `gruk.bid`, using service type **HTTP**
   and URL **app:5000**. Leave the origin Host header unchanged. The Docker
   connector resolves this private service name.
3. Enable **Always Use HTTPS** for the domain. Keep Cloudflare's standard DDoS
   protection enabled. Do not add a rule that caches application HTML.
4. Start the connector:

   ```powershell
   docker @demo --profile public up -d tunnel
   docker @demo logs --tail 30 tunnel
   ```

5. From another network, check HTTPS, guest entrance, private Gruk login, admin
   access and logout. Confirm `gruk / axe` fails and `grog / ale` can shop but
   cannot open Admin, confirm shipments or reset the database. Check that app
   and SQL ports have no public forwarding. Never share the private admin login.

The app accepts Cloudflare's client-IP and HTTPS headers only with explicit tunnel
trust enabled. This is safe only while its ingress network stays private and the
connector is the only external entry point. Other forwarded-IP/host headers are
ignored. Cloudflare reduces direct flooding risk; these measures cannot guarantee
an uninterrupted demo against every denial-of-service attempt.

Production also limits dynamic requests before database work: per Gunicorn worker,
30 requests per browser and 600 per IP in a 10-second window. Static artwork, CSS,
scripts and audio are excluded. The two workers have independent burst counters;
SQL action limits remain shared across workers. Login, checkout, cart and dialogue
allowances belong to a browser, not the shared Grog account. Clearing cookies can
reset the browser allowance but cannot bypass the shared IP limits. A whole class
sharing one IP still shares those larger network ceilings. These are demo abuse
controls, not a substitute for Cloudflare's protection or a large-scale load test.

## Stop, restart and recover

```powershell
docker @demo stop tunnel             # Immediately disconnect public access
docker @demo restart app             # Restart without changing data
docker @demo --profile public up -d  # Resume after checks
docker @demo stop                    # Stop the private services too
```

Keep the production database volume. Do not use `down -v` unless intentionally
discarding it. Before a classroom session or database changes, take a SQL Server
backup and copy it off the container. For example, while public access is stopped:

```powershell
@'
from db import get_connection
with get_connection('master', autocommit=True) as connection:
    cursor = connection.execute("BACKUP DATABASE [orders] TO DISK='/var/opt/mssql/gruk-demo.bak' WITH INIT,CHECKSUM")
    while cursor.nextset():
        pass
print('Backup saved.')
'@ | docker @demo --profile setup run --rm -T setup python -
docker @demo cp sqlserver:/var/opt/mssql/gruk-demo.bak ./gruk-demo.bak
```

Treat the backup as private. To recover, stop `tunnel` and `app`, copy the backup
back into the SQL container, and use SQL Server `RESTORE DATABASE` from the
privileged setup job, then rerun `setup` and start `app`. Recheck health and login
before restarting the tunnel. Restore replaces newer records; inspect the backup
and target database first. The browser cannot perform backup, restore or reset.

To rotate the website administrator password, stop public access, update
`GRUK_PASSWORD`, rerun `setup`, then restart the app and verify login. Existing
Gruk sessions are invalidated. Ordinary logout affects only the current browser.

For the concrete protection scope and remaining auction work, see
[Lab 10 security decisions](lab10-design-decisions.md#public-demo-security-ready-for-review).
