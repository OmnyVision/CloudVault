import json
from pathlib import Path
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.approle import AppRoleService
from app.business_logic.auth import AuthService
from app.business_logic.policies import PolicyService
from app.business_logic.seal import SealService, seal_state
from app.business_logic.secrets import SecretService
from app.business_logic.services.users import UsersService
from app.config.config import app_config
from app.entrypoints.rest.dependencies import get_db
from app.entrypoints.web.deps import COOKIE_NAME, get_identity, identity_from_token
from app.models.identity import Identity
from app.repositories.entities.tables import AuditLog, Secret
from app.repositories.users import UsersRepository

ROOT_PATH = app_config.ROOT_PATH.rstrip("/")
UI_PREFIX = f"{ROOT_PATH}/ui" if ROOT_PATH else "/ui"

TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.globals["ui_prefix"] = UI_PREFIX
templates.env.globals["root_path"] = f"/{ROOT_PATH}" if ROOT_PATH else ""

router = APIRouter(prefix="/ui")


def _redirect(path: str, **params: str) -> RedirectResponse:
    url = f"{UI_PREFIX}{path}"
    if params:
        url = f"{url}?{urlencode(params)}"
    return RedirectResponse(url, status_code=303)


def _context(
    request: Request, identity: Identity | None = None, **kwargs: object
) -> dict:
    return {
        "identity": identity,
        "error": request.query_params.get("error"),
        "msg": request.query_params.get("msg"),
        **kwargs,
    }


def _set_cookie(
    response: RedirectResponse, token: str, max_age: int
) -> RedirectResponse:
    response.set_cookie(
        COOKIE_NAME, token, httponly=True, max_age=max_age, samesite="lax"
    )
    return response


def _parse_rules(text: str) -> list[dict]:
    rules: list[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" in line:
            path, caps = line.split(":", 1)
            rules.append(
                {
                    "path": path.strip(),
                    "capabilities": [c.strip() for c in caps.split(",") if c.strip()],
                },
            )
        else:
            rules.append({"path": line, "capabilities": ["read"]})
    return rules


def _format_rules(rules: list[dict]) -> str:
    lines = []
    for rule in rules or []:
        caps = ",".join(rule.get("capabilities") or [])
        lines.append(f"{rule.get('path', '')}:{caps}")
    return "\n".join(lines)


def _parse_list(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def _require_identity(request: Request) -> Identity | None:
    return get_identity(request)


def _require_admin(request: Request) -> Identity | None:
    identity = get_identity(request)
    if identity is None or not identity.is_admin:
        return None
    return identity


# --- Status / Seal ---


@router.get("")
async def index() -> RedirectResponse:
    return RedirectResponse(f"{UI_PREFIX}/status", status_code=302)


@router.get("/status")
async def status(request: Request) -> object:
    identity = get_identity(request)
    return templates.TemplateResponse(
        request,
        "status.html",
        _context(
            request,
            identity,
            sealed=seal_state.sealed,
            initialized=seal_state.initialized,
        ),
    )


@router.post("/init")
async def init(request: Request, db: AsyncSession = Depends(get_db)) -> object:
    try:
        result = await SealService(db).init()
    except ValueError as exc:
        return _redirect("/status", error=str(exc))

    response = RedirectResponse(f"{UI_PREFIX}/status", status_code=303)
    response.set_cookie(
        COOKIE_NAME, result["root_token"], httponly=True, samesite="lax"
    )
    return response


@router.post("/unseal")
async def unseal(
    request: Request, key: str = Form(...), db: AsyncSession = Depends(get_db)
) -> object:
    try:
        await SealService(db).unseal(key)
    except ValueError as exc:
        return _redirect("/status", error=str(exc))
    return _redirect("/status", msg="Vault unsealed")


@router.post("/seal")
async def seal(request: Request, db: AsyncSession = Depends(get_db)) -> object:
    identity = get_identity(request)
    if identity is None or not identity.is_admin:
        return _redirect("/login", error="Admin privileges required")
    await SealService(db).seal()
    return _redirect("/status", msg="Vault sealed")


# --- Auth ---


@router.get("/login")
async def login_page(request: Request) -> object:
    identity = get_identity(request)
    if identity is not None:
        return RedirectResponse(f"{UI_PREFIX}/status", status_code=302)
    return templates.TemplateResponse(request, "login.html", _context(request))


@router.post("/login")
async def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> object:
    try:
        token, ttl = await AuthService(db).login(username, password)
    except ValueError as exc:
        return _redirect("/login", error=str(exc))
    return _set_cookie(_redirect("/status"), token, ttl)


@router.post("/login-token")
async def login_token(request: Request, token: str = Form(...)) -> object:
    identity = identity_from_token(token)
    if identity is None:
        return _redirect("/login", error="Invalid token")
    return _set_cookie(_redirect("/status"), token, 3600)


@router.post("/logout")
async def logout() -> RedirectResponse:
    response = RedirectResponse(f"{UI_PREFIX}/login", status_code=303)
    response.delete_cookie(COOKIE_NAME)
    return response


# --- Secrets ---


@router.get("/secrets")
async def secrets_page(request: Request, db: AsyncSession = Depends(get_db)) -> object:
    identity = _require_identity(request)
    if identity is None:
        return _redirect("/login", error="Please login")

    policy_service = PolicyService(db)
    result = await db.execute(select(Secret).order_by(Secret.path))
    secrets = result.scalars().all()

    readable: list[Secret] = []
    for secret in secrets:
        if await policy_service.check_permission(
            identity, f"secret/data/{secret.path}", "read"
        ):
            readable.append(secret)

    return templates.TemplateResponse(
        request,
        "secrets.html",
        _context(request, identity, secrets=readable),
    )


@router.get("/secrets/create")
async def secret_create_page(request: Request) -> object:
    identity = _require_identity(request)
    if identity is None:
        return _redirect("/login", error="Please login")
    return templates.TemplateResponse(
        request, "secret_new.html", _context(request, identity)
    )


@router.post("/secrets/create")
async def secret_create(
    request: Request,
    path: str = Form(...),
    data: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_identity(request)
    if identity is None:
        return _redirect("/login", error="Please login")

    try:
        parsed = json.loads(data)
        if not isinstance(parsed, dict):
            raise ValueError("data must be a JSON object")
    except (ValueError, json.JSONDecodeError) as exc:
        return _redirect("/secrets/create", error=f"Invalid JSON data: {exc}")

    try:
        await SecretService(db).write_secret(path, parsed, identity)
    except PermissionError as exc:
        return _redirect("/secrets/create", error=str(exc))

    return _redirect("/secrets", msg=f"Secret '{path}' saved")


@router.get("/secrets/{path:path}")
async def secret_detail(
    request: Request,
    path: str,
    version: int | None = None,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_identity(request)
    if identity is None:
        return _redirect("/login", error="Please login")

    policy_service = PolicyService(db)
    can_read = await policy_service.check_permission(
        identity, f"secret/data/{path}", "read"
    )
    can_write = await policy_service.check_permission(
        identity, f"secret/data/{path}", "write"
    )
    can_delete = await policy_service.check_permission(
        identity, f"secret/data/{path}", "delete"
    )

    if not can_read:
        return templates.TemplateResponse(
            request,
            "secret_detail.html",
            _context(
                request,
                identity,
                path=path,
                can_read=False,
                can_write=can_write,
                can_delete=can_delete,
                permission_error="You do not have read permission for this secret.",
            ),
        )

    secret_service = SecretService(db)
    try:
        info = await secret_service.list_versions(path, identity)
    except ValueError as exc:
        return _redirect("/secrets", error=str(exc))

    data = None
    read_error = None
    try:
        result = await secret_service.read_secret(path, identity, version)
        data = result["data"]
    except ValueError as exc:
        read_error = str(exc)

    return templates.TemplateResponse(
        request,
        "secret_detail.html",
        _context(
            request,
            identity,
            path=path,
            can_read=True,
            can_write=can_write,
            can_delete=can_delete,
            info=info,
            data=data,
            read_error=read_error,
            data_json=json.dumps(data, indent=2) if data is not None else "",
        ),
    )


@router.post("/secrets/{path:path}/update")
async def secret_update(
    request: Request,
    path: str,
    data: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_identity(request)
    if identity is None:
        return _redirect("/login", error="Please login")

    try:
        parsed = json.loads(data)
        if not isinstance(parsed, dict):
            raise ValueError("data must be a JSON object")
    except (ValueError, json.JSONDecodeError) as exc:
        return _redirect(f"/secrets/{path}", error=f"Invalid JSON data: {exc}")

    try:
        await SecretService(db).write_secret(path, parsed, identity)
    except PermissionError as exc:
        return _redirect(f"/secrets/{path}", error=str(exc))

    return _redirect(f"/secrets/{path}", msg=f"Secret '{path}' updated")


@router.post("/secrets/{path:path}/delete")
async def secret_delete(
    request: Request,
    path: str,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_identity(request)
    if identity is None:
        return _redirect("/login", error="Please login")

    try:
        await SecretService(db).delete_secret(path, identity)
    except PermissionError as exc:
        return _redirect(f"/secrets/{path}", error=str(exc))
    except ValueError as exc:
        return _redirect("/secrets", error=str(exc))

    return _redirect(f"/secrets/{path}", msg=f"Secret '{path}' deleted")


@router.post("/secrets/{path:path}/undelete")
async def secret_undelete(
    request: Request,
    path: str,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_identity(request)
    if identity is None:
        return _redirect("/login", error="Please login")

    try:
        await SecretService(db).undelete_secret(path, identity)
    except PermissionError as exc:
        return _redirect(f"/secrets/{path}", error=str(exc))
    except ValueError as exc:
        return _redirect("/secrets", error=str(exc))

    return _redirect(f"/secrets/{path}", msg=f"Secret '{path}' restored")


@router.post("/secrets/{path:path}/versions/{version}/undelete")
async def secret_version_undelete(
    request: Request,
    path: str,
    version: int,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_identity(request)
    if identity is None:
        return _redirect("/login", error="Please login")

    try:
        await SecretService(db).undelete_secret(path, identity, version)
    except PermissionError as exc:
        return _redirect(f"/secrets/{path}", error=str(exc))
    except ValueError as exc:
        return _redirect(f"/secrets/{path}", error=str(exc))

    return _redirect(f"/secrets/{path}", msg=f"Version {version} restored")


# --- Policies ---


@router.get("/policies")
async def policies_page(request: Request, db: AsyncSession = Depends(get_db)) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    policies = await PolicyService(db).list_policies()
    return templates.TemplateResponse(
        request, "policies.html", _context(request, identity, policies=policies)
    )


@router.get("/policies/create")
async def policy_create_page(request: Request) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")
    return templates.TemplateResponse(
        request, "policy_new.html", _context(request, identity)
    )


@router.post("/policies/create")
async def policy_create(
    request: Request,
    name: str = Form(...),
    rules: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    await PolicyService(db).create_policy(name, _parse_rules(rules))
    return _redirect("/policies", msg=f"Policy '{name}' created")


@router.get("/policies/{name}")
async def policy_detail(
    request: Request,
    name: str,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    policy = await PolicyService(db).get_policy(name)
    if not policy:
        return _redirect("/policies", error="Policy not found")

    return templates.TemplateResponse(
        request,
        "policy_detail.html",
        _context(
            request,
            identity,
            policy=policy,
            rules_text=_format_rules(policy.rules),
        ),
    )


@router.post("/policies/{name}/update")
async def policy_update(
    request: Request,
    name: str,
    rules: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    await PolicyService(db).update_policy(name, _parse_rules(rules))
    return _redirect(f"/policies/{name}", msg=f"Policy '{name}' updated")


@router.post("/policies/{name}/delete")
async def policy_delete(
    request: Request,
    name: str,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    await PolicyService(db).delete_policy(name)
    return _redirect("/policies", msg=f"Policy '{name}' deleted")


# --- Users ---


@router.get("/users")
async def users_page(request: Request, db: AsyncSession = Depends(get_db)) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    users = await UsersService(UsersRepository(db)).list_users()
    return templates.TemplateResponse(
        request, "users.html", _context(request, identity, users=users)
    )


@router.get("/users/create")
async def user_create_page(request: Request) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")
    return templates.TemplateResponse(
        request, "user_new.html", _context(request, identity)
    )


@router.post("/users/create")
async def user_create(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    is_admin: str = Form("false"),
    policies: str = Form(""),
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    try:
        await UsersService(UsersRepository(db)).create_user(
            username,
            password,
            is_admin=is_admin == "true",
            policies=_parse_list(policies),
        )
    except ValueError as exc:
        return _redirect("/users/create", error=str(exc))

    return _redirect("/users", msg=f"User '{username}' created")


@router.get("/users/{username}")
async def user_detail(
    request: Request,
    username: str,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    user = await UsersService(UsersRepository(db)).get_user(username)
    if not user:
        return _redirect("/users", error="User not found")

    return templates.TemplateResponse(
        request,
        "user_detail.html",
        _context(
            request,
            identity,
            user=user,
            policies_text=",".join(user.policies or []),
        ),
    )


@router.post("/users/{username}/update")
async def user_update(
    request: Request,
    username: str,
    is_admin: str = Form("false"),
    is_active: str = Form("true"),
    policies: str = Form(""),
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    await UsersService(UsersRepository(db)).update_user(
        username,
        is_admin=is_admin == "true",
        is_active=is_active == "true",
        policies=_parse_list(policies),
    )
    return _redirect(f"/users/{username}", msg=f"User '{username}' updated")


@router.post("/users/{username}/delete")
async def user_delete(
    request: Request,
    username: str,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    await UsersService(UsersRepository(db)).delete_user(username)
    return _redirect("/users", msg=f"User '{username}' deleted")


# --- AppRoles ---


@router.get("/approles")
async def approles_page(request: Request, db: AsyncSession = Depends(get_db)) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    roles = await AppRoleService(db).list_roles()
    return templates.TemplateResponse(
        request, "approles.html", _context(request, identity, roles=roles)
    )


@router.get("/approles/create")
async def approle_create_page(request: Request) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")
    return templates.TemplateResponse(
        request, "approle_new.html", _context(request, identity)
    )


@router.post("/approles/create")
async def approle_create(
    request: Request,
    name: str = Form(...),
    token_ttl: int = Form(1800),
    policies: str = Form(""),
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    role, secret_id = await AppRoleService(db).create_role(
        name, token_ttl, _parse_list(policies)
    )
    return templates.TemplateResponse(
        request,
        "approle_detail.html",
        _context(
            request,
            identity,
            role=role,
            new_secret_id=secret_id,
        ),
    )


@router.get("/approles/{name}")
async def approle_detail(
    request: Request,
    name: str,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    role = await AppRoleService(db).get_role_by_name(name)
    if not role:
        return _redirect("/approles", error="AppRole not found")

    return templates.TemplateResponse(
        request,
        "approle_detail.html",
        _context(request, identity, role=role),
    )


@router.post("/approles/{name}/delete")
async def approle_delete(
    request: Request,
    name: str,
    db: AsyncSession = Depends(get_db),
) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    await AppRoleService(db).delete_role(name)
    return _redirect("/approles", msg=f"AppRole '{name}' deleted")


# --- Audit ---


@router.get("/audit")
async def audit_page(request: Request, db: AsyncSession = Depends(get_db)) -> object:
    identity = _require_admin(request)
    if identity is None:
        return _redirect("/login", error="Admin privileges required")

    result = await db.execute(
        select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(200)
    )
    logs = result.scalars().all()
    return templates.TemplateResponse(
        request, "audit.html", _context(request, identity, logs=logs)
    )
