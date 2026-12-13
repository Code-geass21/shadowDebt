# Shadow Debt

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

A self-hosted, containerized personal loan and debt management platform built for strict financial accuracy, multi-currency clarity, and complete data sovereignty. Track money you lend and borrow, automate EMI and daily interest calculations, quarantine unrecoverable bad debt, store supporting documents privately, and manage atomic backups without relying on any third-party cloud service.

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="Shadow Debt Dashboard" width="100%" />
</p>

---

## Key Features

### Portfolio Dashboard & Historical Snapshots
* **Multi-Currency Isolation:** Tracks `INR`, `EUR`, `USD`, and `GBP` separately across receivable, payable, net balance, monthly cashflow, accrued interest, and bad-debt cards—never summing mixed currencies together.
* **True As-Of Month Picker:** View exact historical portfolio snapshots as of any month-end over the past 12 months (replayed in memory without modifying live records).
* **18-Month Debt-Free Trend Chart:** Visualizes month-end outstanding lent principal, outstanding borrowed principal, and cumulative lifetime bad-debt losses per currency.
* **Monthly Payment Targets:** Set global (per currency) and per-loan monthly collection/repayment goals with live progress bars.

### Precision Financial Engine
* **Centralized Decimal Recalculation:** Every loan, payment, or fee mutation replays the chronological timeline in Python using fixed-precision `Decimal` arithmetic (`ROUND_HALF_UP`).
* **Flexible Interest & Day-Count Conventions:**
  * Supports **Simple** and **Compound** interest across `Yearly (APR)`, `Monthly`, `Weekly`, and `Daily` rate inputs (with live Effective APR preview).
  * Standard `Yearly` compound loans use **monthly rests** (month-end capitalization without premature mid-month compounding).
  * **Actual/365** daily pro-rata for informal loans and **US/NASD 30/360** (including end-of-February handling) for institutional/bank loans.
* **Fixed EMI & Amortization Schedules:** Auto-computes reducing-balance EMIs on create/edit (while preserving API-supplied custom EMIs) and projects installment breakdowns.
* **Payment Waterfall & Bank Match:** Automatic waterfall clears **Dated Fees (FIFO) → Accrued Interest → Principal** with optional TDS tracking; **Manual Split (Bank Match)** validates exact bank-statement Principal, Interest, Fee, and Tax figures.
* **Pre-Closure & Bad Debt:** Preview live payoff quotes for any date (including future dates), execute foreclosure penalties and final settlement atomically in one transaction, or mark loans as **Defaulted** to freeze accrual at the write-off date and quarantine losses.

### Contacts, Documents, Statements & Alerts
* **People & Institutions CRM:** Separate Individual profiles (KYC status, trust score, DOB, ID expiry, emergency contact) and Bank/Institution profiles with per-currency net balances and safe archiving.
* **Private Document Vault:** Attach contracts, ID proofs, and receipts (`JPG`, `PNG`, `WEBP`, `PDF`) validated by file magic bytes and served strictly via authenticated download endpoints.
* **Official Statements & Exports:** Download Unicode-safe **PDF**, **Excel (`.xlsx`)**, and **Text (`.txt`)** loan statements, plus Excel formula-safe CSV exports for loans and payments.
* **Daily Automated Worker & Smart Alerts:** Runs on a fixed daily schedule (`06:00` local time) with retry logic and Postgres advisory locking. Event-keyed `overdue`, `due_soon`, and `partial_reminder` alerts honor permanent per-event dismissal and auto-clear once arrears are paid.

### Data Sovereignty & Security
* **Full Backup & Atomic Restore:** One-click backups create `data_*.json`, a full `pg_dump` SQL file, and a copy of `uploads/`, downloadable as a portable `.zip` archive (newest first). Restoring from `.zip` or `.json` creates a `pre_restore_*` safety snapshot first and executes atomically in a single transaction without overwriting user credentials.
* **Hardened Authentication:** Initial admin bootstrap via `.env` with forced password change on first login, Postgres-backed login rate limiting keyed on Nginx `X-Real-IP`, token revocation (`token_version`) on password/username changes, and password confirmation for username updates.

---

## Screenshots

| Dashboard & Trends | Loans Overview & Filters |
| :---: | :---: |
| ![Dashboard](docs/screenshots/dashboard.png) | ![Loans](docs/screenshots/loans.png) |

| Loan Detail, Payments & Ledger | EMI Schedule & Pre-Close Quote |
| :---: | :---: |
| ![Loan Detail](docs/screenshots/loan-detail.png) | ![EMI Schedule](docs/screenshots/emi-schedule.png) |

| Contacts (People & Banks) | Backup, Restore & Dark Mode |
| :---: | :---: |
| ![People](docs/screenshots/people.png) | ![Backup and Restore](docs/screenshots/backup-dark.png) |

---

## Architecture Stack

Orchestrated with Docker Compose across 5 containers on an isolated internal bridge network (`shadowdebt_network`):

| Container | Technology | Responsibility |
| :--- | :--- | :--- |
| `shadowdebt_nginx` | Nginx 1.25 | Reverse proxy exposing the app on `127.0.0.1:54316`; routes `/api/` to FastAPI and `/` to the SPA |
| `shadowdebt_frontend` | React 18 + Vite 5 + Nginx | Multi-stage production static bundle served with SPA fallback routing |
| `shadowdebt_backend` | Python 3.12 + FastAPI + Uvicorn | REST API (2 workers), decimal recalculation engine, statement exports, and auto-Alembic migrations |
| `shadowdebt_db` | PostgreSQL 16 (`Asia/Kolkata`) | Persistent relational storage (`shadowdebt_postgres_data` named volume) |
| `shadowdebt_worker` | Python 3.12 | Daily scheduled background accrual and event-keyed alert engine |

---

## Quick Start

### 1. Clone the Repository
```bash
git clone https://github.com/Code-geass21/Personal-loan-tracker.git
cd Personal-loan-tracker
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
```
Edit `.env` and set strong values for:
* `POSTGRES_PASSWORD` — Strong database password.
* `SECRET_KEY` — At least 32 random characters (production startup refuses short or placeholder keys). Generate one with:
  ```bash
  python3 -c "import secrets; print(secrets.token_urlsafe(48))"
  ```
* `ADMIN_USERNAME` and `ADMIN_PASSWORD` (min 8 chars) — Used once on an empty database to create the initial admin account. You will be redirected to `/profile` to set a new password immediately after first login.

### 3. Build & Start the Stack
```bash
docker compose up -d --build
```
`shadowdebt_backend` automatically runs `alembic upgrade head` on startup before accepting traffic.

### 4. Open Shadow Debt
Navigate to **`http://127.0.0.1:54316`**, sign in with your initial credentials, and complete the first-login password update.

> **Optional dev seed data:** `backend/migrations/seed.sql` is never loaded automatically. To populate sample data in a local dev database only:
> ```bash
> docker exec -i shadowdebt_db psql -U shadow_user -d shadowdebt < backend/migrations/seed.sql
> ```

---

## Financial Calculation Rules

| Rule | Behavior |
| :--- | :--- |
| **Rate Conversion** | Strict conversion by selected period (`yearly ×1`, `monthly ×12`, `weekly ×52`, `daily ×365`). |
| **Day Count** | Informal loans use `Actual/365`; institutional/bank loans use `US/NASD 30/360` (with end-of-February EOM rules). |
| **Compounding** | Capitalizes strictly at calendar boundaries (`daily`, Monday for `weekly`, 1st of month for `monthly` and `yearly` APR monthly rests). Never capitalizes mid-month on partial payments. |
| **Payment Waterfall** | Automatic payments clear dated fees (FIFO) → accrued interest → principal. Manual splits validate `principal + interest + fees + tax == amount`. |
| **Date Guardrails** | Payments and fees cannot be dated before `date_issued` or in the future (`422`). Future dates remain enabled on `/preclose-quote` for payoff planning. |
| **Currency Integrity** | Loan currency locks automatically once any payment or fee exists on the loan. |

---

## Production, Portainer & Safe Upgrades

### Persistent Storage
* **Database:** Managed by the named Docker volume `shadowdebt_postgres_data`.
* **Uploads & Backups:** Mounted to `./backend/uploads:/app/uploads` and `./backups:/app/backups`. Both directories and `.env` are excluded via `.gitignore`—store downloaded `.zip` backups offsite.

### Upgrading Without Data Loss (Alembic)
> **Never run `docker compose down -v` on a live database.** The `-v` flag permanently deletes `shadowdebt_postgres_data`.

To upgrade an existing deployment safely:
1. Take a backup via the **Backup** page (download the `.zip`) or run `bash scripts/backup.sh`.
2. Pull the latest code and rebuild:
   ```bash
   git pull
   docker compose up -d --build
   ```
3. Verify migrations and health:
   ```bash
   docker logs shadowdebt_backend --tail 25
   curl -fsS http://127.0.0.1:54316/health
   ```

### Portainer & Reverse Proxy (HTTPS / LAN Access)
* All container ports (`54314`, `54315`, `54316`) bind to `127.0.0.1` by default.
* Place a TLS reverse proxy (**Caddy**, **Traefik**, **Nginx Proxy Manager**) or **Tailscale** in front of `127.0.0.1:54316` before accessing from phones or external networks.
* The frontend uses relative `baseURL: '/api'`, so it works cleanly behind any domain or subpath without rebuilding.

### CLI Backup & Recovery
Run the automated CLI backup script (creates a `pg_dump`, uploads archive, and authenticated API snapshot):
```bash
bash scripts/backup.sh
```

---

## Testing & CI

Backend tests run against PostgreSQL 16 inside rolled-back SQLAlchemy savepoints (`join_transaction_mode="create_savepoint"`), leaving live data untouched:

```bash
docker exec shadowdebt_backend pytest -v
```

GitHub Actions (`.github/workflows/ci.yml`) automatically runs SQL initialization, `alembic upgrade head`, the full `pytest` regression suite, and the Vite production build on every push and pull request.

---

## Project Structure

```text
shadowDebt/
├── .github/workflows/ci.yml    # GitHub Actions CI (Postgres 16 + Alembic + pytest + Vite build)
├── backend/
│   ├── alembic/                # In-place schema migrations (auto-applied on startup)
│   ├── app/
│   │   ├── api/                # FastAPI routers (auth, loans, payments, dashboard, backup, restore, export)
│   │   ├── models/             # SQLAlchemy 2.0 ORM models
│   │   ├── schemas/            # Pydantic v2 validation schemas
│   │   ├── services/           # Centralized recalculation engine, loan/payment/fee/trends services
│   │   ├── utils/              # Finance math, magic-byte file validator, JWT/bcrypt security
│   │   └── worker.py           # Fixed-schedule daily accrual & smart alerts worker
│   ├── migrations/             # Fresh-volume PostgreSQL bootstrap SQL scripts
│   └── tests/                  # pytest regression suite (engine, security, restore, alerts, snapshots)
├── docs/
│   └── screenshots/            # Application UI screenshots referenced in README
├── frontend/                   # React 18 + Vite 5 SPA (multi-stage Nginx build)
├── nginx/                      # Reverse proxy configuration
├── scripts/backup.sh           # CLI backup script (pg_dump + uploads tar + API backup)
├── .env.example                # Environment variable template
└── docker-compose.yml          # 5-container stack definition
```
