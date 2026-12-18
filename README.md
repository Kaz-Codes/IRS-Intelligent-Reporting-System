# IRS · Intelligent Reporting System

**A supply chain workspace for following an order from requisition to delivery.**

An order for 100 units can become two shipments, several vehicle movements and multiple deadlines. IRS tracks those handovers, compares expected dates with operational targets and lets users investigate the numbers behind a dashboard.

**Hassaan Ahmad** · [Kaz-Codes](https://github.com/Kaz-Codes) · [LinkedIn](https://www.linkedin.com/in/kaz-codes00/)

## Explore the system

| Area | What to try |
| --- | --- |
| Dashboards | Compare an import’s ETA against the required date while gate-out is pending. Rank late consignments by category. |
| Data entry | Allocate order lines to batches, record transport costs and check export packing dates against cut-offs. |
| Custom reporting | Filter operational records and export the details behind a KPI. |
| AI assistant | Ask “Which imports are in transit?” and inspect the metric definition, SQL filters and figure checks. |
| Priority alerts | Follow a consignment into its demurrage warning window. Severity, permissions and recipient tier determine who is alerted. |

## Local demo

Use a fresh PostgreSQL database and disposable credentials. This portfolio edition contains synthetic records only. It targets local development and has not been audited for production deployment.

### 1. Prepare PostgreSQL

With a local PostgreSQL administrator account, run the following in psql. Choose a new URL-safe password for the demo role.

```sql
CREATE ROLE irs_demo LOGIN;
\password irs_demo
CREATE DATABASE irs_demo OWNER irs_demo;
```

### 2. Start the API

From the repository root with Python 3.12 and PowerShell, run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

In the local `.env`, enter the database password. Generate independent values for `ADMIN_PASSWORD`, `JWT_SECRET_KEY` and `INTERNAL_SERVICE_KEY` by repeating the last command. Keep these values private. The demo hashes account passwords with scrypt.

```powershell
python seed_demo.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API startup creates missing tables and the first admin. The seed checks the local database name and refuses to replace existing demo records. It creates 12 imports, 12 stock positions, 48 purchases, 48 issues, five trucking jobs and five exports. Dates are relative to the day you run it.

### 3. Start the browser client

In a second terminal with Node.js 22.12+ and npm installed, run

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [the local client](http://127.0.0.1:5173) and sign in as `demo` with the password you set. Check that the import list has **seven in-transit shipments** before applying date filters.

### 4. Optional assistant

The assistant runs separately. Its model calls require an API key and can incur charges. Keep the core demo local and use fictional records only.

- Install `chatbot_backend/requirements.txt` in a separate virtual environment. Copy the example environment file within that directory and set an available model, a private key and the same internal service key as the API.
- Review `chatbot_backend/database/semantic_views.sql` and apply it to the initialized demo database as its owner. Configure separate read-only analytics and chat-state database roles. See `chatbot_backend/backend/database/roles.py` and `app/loading/chatbot_grants.py` for the grant rules. Do not give the assistant the database owner credentials.
- From `chatbot_backend`, run `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001`.

## Engineering notes

The React and TypeScript frontend talks to a FastAPI service backed by SQLAlchemy and PostgreSQL. The assistant has its own metric registry, query agents and answer verifier. Notification scanning is independent of model availability.

| Source | Purpose |
| --- | --- |
| [Imports](app/imports) · [Trucking](app/trucking) · [Logistics](app/logistics) | Transactions, batches, validation and history |
| [Dashboards](app/dashboard) · [Reports](app/reports) | Aggregation and reporting |
| [Notifications](app/notifications) | Threshold transitions, routing and delivery |
| [Metrics](chatbot_backend/backend/metrics) · [Verification](chatbot_backend/backend/answer/verify.py) | Data definitions and evidence checks |
| [Frontend](frontend/src) | User interface and API bindings |

Run `python -m unittest test_demo` for the credential and shipment schedule checks. Run `npm run build` from the frontend directory for the full client build. Historical database migrations, operational imports, deployment configuration and archived data are excluded. Start with an empty demo database.

