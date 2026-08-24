# CloudVault

Self-hosted secret manager on Python (FastAPI + SQLAlchemy + PostgreSQL). An analog of HashiCorp Vault with a simplified architecture.

## Features

- **Async API** — fully async/await via FastAPI + SQLAlchemy 2.0 async
- **JWT Authentication** — bcrypt password hashing + python-jose JWT tokens
- **Secret Encryption** — Fernet (AES-128) with PBKDF2 key derivation
- **Versioning** — every secret update creates a new version
- **RBAC Policies** — fnmatch wildcard path permissions
- **Audit Logging** — all actions recorded with timestamps
- **Alembic Migrations** — async migration support
- **Docker Compose** — one-command local deployment

## Quick Start

### 1. Environment

Create `.env` in the project root:

```bash
APP_PG_DSN="postgresql+asyncpg://cloud_voult:mXEXD@localhost:5435/cloud_voult"
APP_SECRET_KEY="your-secret-key-here-change-in-production"
APP_ALGORITHM="HS256"
```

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

### 4. API Usage

**Login**
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
```

**Create Secret**
```bash
curl -X POST "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"path":"prod/db/password","data":{"password":"secret123"}}'
```

**Read Secret**
```bash
curl -X GET "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer <token>"
```

**List Secrets**
```bash
curl -X GET "http://localhost:8000/api/v1/secrets?prefix=prod/" \
  -H "Authorization: Bearer <token>"
```

**Delete Secret**
```bash
curl -X DELETE "http://localhost:8000/api/v1/secrets/prod/db/password" \
  -H "Authorization: Bearer <token>"
```

**Create Policy**
```bash
curl -X POST "http://localhost:8000/api/v1/policies" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"path":"prod/*","permissions":"read,write"}'
```

**Health Check**
```bash
curl http://localhost:8000/api/v1/health
```

## Architecture

```
app/
├── business_logic/       # Core services
│   ├── encryption.py     # Fernet encryption
│   ├── auth.py           # JWT + bcrypt
│   ├── secrets.py        # Secret CRUD + versioning
│   ├── policies.py       # RBAC with fnmatch
│   ├── audit.py          # Audit logging
│   └── database.py       # Async SQLAlchemy client
├── entrypoints/rest/
│   ├── app.py            # FastAPI factory
│   ├── dependencies.py   # DI: get_db, get_current_user
│   ├── middleware/
│   │   └── logging.py    # Request logging
│   └── routes/v1/
│       ├── schemas.py    # Pydantic DTOs
│       ├── auth_router.py
│       ├── secrets_router.py
│       ├── policies_router.py
│       └── health_router.py
├── repositories/entities/
│   ├── base.py           # Base + naming convention
│   └── tables.py         # Models: User, Secret, SecretVersion, Policy, AuditLog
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

## Docker Compose

Run the full stack (PostgreSQL + CloudVault):

```bash
docker compose up -d
```

The app will be available at `http://localhost:8000`.

## Security Notes

- Change `APP_SECRET_KEY` in production
- Use HTTPS in production
- The default Docker Compose setup is for local development only
- Secret values are masked in API responses (e.g., `su***23`)

## License

MIT
