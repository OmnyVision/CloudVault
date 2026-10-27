# CloudVault

Self-hosted secret manager on Python (FastAPI + SQLAlchemy + PostgreSQL).

## Features

- **Async API** — fully async/await via FastAPI + SQLAlchemy 2.0 async
- **Seal/Unseal** — master key lives only in memory; the vault starts sealed
- **JWT Authentication** — userpass (bcrypt) + AppRole + root token
- **Secret Encryption** — Fernet (AES-128) with the in-memory master key
- **KV v2 versioning** — every update creates a new version; soft delete + restore
- **Named RBAC policies** — `fnmatch` wildcard paths with `read/write/delete/list` capabilities
- **Audit Logging** — all actions recorded with status codes
- **Web UI** — server-rendered admin interface (Jinja2 + Bootstrap) at `/ui`
- **Alembic Migrations** — async migration support
- **Docker Compose** — one-command local deployment (postgres + backend + nginx)

## Quick Start

### 1. Environment

Create `.env` in the project root:

```bash
APP_PG_DSN="postgresql+asyncpg://cloud_voult:mXEXD@localhost:5435/cloud_voult"
APP_SECRET_KEY="your-secret-key-here-change-in-production"
APP_ALGORITHM="HS256"
# APP_ROOT_PATH="/vault"  # optional: serve the UI under a custom path
```

> `APP_ROOT_PATH` mounts the web UI under a custom prefix (e.g. `/vault/ui`).
> The REST API stays at `/sys`, `/auth`, `/secret`. See `Docker/nginx.conf` for the
> matching reverse-proxy config.

### 2. Database

Start PostgreSQL via Docker Compose:

```bash
docker compose up -d postgres
```

Run migrations:

```bash
uv run alembic upgrade head
```

### 3. Run the App

```bash
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Initialize and Unseal

The vault starts sealed. Initialize it (this returns the master key and root token **once** — save them):

```bash
curl -X POST http://localhost:8000/sys/init
# -> {"keys": ["<master-key>"], "root_token": "<root-token>"}
```

The vault is unsealed after init. After a restart, unseal it again with the master key:

```bash
curl -X POST http://localhost:8000/sys/unseal \
  -H "Content-Type: application/json" \
  -d '{"key": "<master-key>"}'
```

### 5. API Usage

**Health Check**

```bash
curl http://localhost:8000/sys/health
```

**Register / Login**

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"strong_password"}'

curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"strong_password"}'
```

**Create a policy (root token)**

```bash
curl -X POST http://localhost:8000/sys/policies \
  -H "Authorization: Bearer <root-token>" \
  -H "Content-Type: application/json" \
  -d '{"name":"read-app1","rules":[{"path":"secret/data/app1/*","capabilities":["read","list"]}]}'
```

**Write / Read a secret**

```bash
curl -X POST "http://localhost:8000/secret/data/myapp/db" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"data":{"username":"db_user","password":"secret123"}}'

curl -X GET "http://localhost:8000/secret/data/myapp/db" \
  -H "Authorization: Bearer <token>"
```

**List keys**

```bash
curl -X GET "http://localhost:8000/secret/metadata/myapp" \
  -H "Authorization: Bearer <token>"
```

**Delete / Restore**

```bash
curl -X DELETE "http://localhost:8000/secret/data/myapp/db" \
  -H "Authorization: Bearer <token>"

curl -X POST "http://localhost:8000/secret/undelete/myapp/db" \
  -H "Authorization: Bearer <token>"
```

## Architecture

```
app/
├── business_logic/       # Core services
│   ├── seal.py           # Seal/Unseal + in-memory master key
│   ├── encryption.py     # Fernet encryption
│   ├── auth.py           # userpass + AppRole + JWT
│   ├── approle.py        # AppRole management
│   ├── secrets.py        # KV v2 secret engine
│   ├── policies.py       # named RBAC with fnmatch
│   ├── audit.py          # Audit logging
│   └── database.py       # Async SQLAlchemy client
├── entrypoints/rest/
│   ├── app.py            # FastAPI factory
│   ├── dependencies.py   # DI: get_db, get_current_identity, require_admin
│   ├── middleware/
│   │   ├── seal.py       # Block requests while sealed
│   │   └── logging.py    # Request logging
│   └── routes/v1/
│       ├── schemas.py    # Pydantic DTOs
│       ├── sys_router.py # /sys/init, /sys/unseal, /sys/seal, /sys/health
│       ├── auth_router.py
│       ├── secrets_router.py
│       ├── policies_router.py
│       ├── approle_router.py
│       └── users_router.py
├── entrypoints/web/      # Web UI (Jinja2 + Bootstrap)
│   ├── deps.py           # cookie-based identity
│   ├── routes.py         # /ui/* pages and forms
│   └── templates/        # Jinja2 templates
├── models/
│   ├── identity.py       # Identity dataclass
│   └── response/         # Response models
├── repositories/entities/
│   ├── base.py           # Base + naming convention
│   └── tables.py         # Models: User, AppRole, Policy, Secret, SecretVersion, AuditLog, SystemState
├── config/
│   ├── schemas.py        # Pydantic settings
│   └── config.py         # Config instances
└── main.py               # Entry point
```

## Testing

Run the test suite:

```bash
uv run pytest tests/ -v
```

## Web UI

A server-rendered admin interface is available at `http://localhost:8000/ui`
(status/seal, login, secrets, policies, users, approles, audit).

## CLI

A command-line client `cloudvault` mirrors the UI. Full reference:
`docs/CLIScenariosCloudVoult.md`.

```bash
uv run cloudvault --help
uv run cloudvault --addr http://localhost:8000 status
```

When running via Docker Compose, point the CLI at the nginx frontend (port 80):

```bash
uv run cloudvault --addr http://localhost status
```

## Docker Compose

Run the full stack (PostgreSQL + backend + nginx frontend):

```bash
docker compose up -d
```

- Frontend (nginx) is available at `http://localhost` (port 80).
- Backend (FastAPI) runs internally on port 8000.
- Migrations run automatically on backend startup.

Dockerfiles live in `Docker/` (`Dockerfile.backend`, `Dockerfile.frontend`).

## Security Notes

- Save the master key and root token returned by `/sys/init` — they are shown only once
- Change `APP_SECRET_KEY` in production
- Use HTTPS in production
- The default Docker Compose setup is for local development only
- Secret values are never written to the audit log

## License

MIT
