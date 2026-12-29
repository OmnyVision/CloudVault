import json
from typing import cast

import typer

from app.cli import config
from app.cli.client import Client, CloudVaultError

app = typer.Typer(
    name="cloudvault",
    help="CloudVault CLI — manage secrets, policies, users and AppRoles.",
    no_args_is_help=True,
)

secret_app = typer.Typer(help="Manage secrets (KV v2).")
policy_app = typer.Typer(help="Manage access policies.")
user_app = typer.Typer(help="Manage users.")
approle_app = typer.Typer(help="Manage AppRoles.")

app.add_typer(secret_app, name="secret")
app.add_typer(policy_app, name="policy")
app.add_typer(user_app, name="user")
app.add_typer(approle_app, name="approle")

_OPTIONS: dict[str, str | None] = {}


@app.callback()
def _callback(
    addr: str | None = typer.Option(None, "--addr", help="CloudVault server address."),
    token: str | None = typer.Option(None, "--token", help="Auth token (root or JWT)."),
) -> None:
    _OPTIONS["addr"] = addr
    _OPTIONS["token"] = token


def _client() -> Client:
    addr = _OPTIONS.get("addr") or config.get_addr()
    token = _OPTIONS.get("token") or config.get_token()
    return Client(addr, token)


def _print(data: object) -> None:
    if data is None:
        return
    if isinstance(data, (dict, list)):
        typer.echo(json.dumps(data, indent=2, default=str))
    else:
        typer.echo(data)


def _parse_json(text: str) -> dict[str, object]:
    try:
        data = cast("object", json.loads(text))
    except json.JSONDecodeError as exc:
        typer.echo(f"Invalid JSON: {exc}", err=True)
        raise typer.Exit(1) from exc
    if not isinstance(data, dict):
        typer.echo("Data must be a JSON object.", err=True)
        raise typer.Exit(1)
    return data


def _parse_rules(rules: list[str]) -> list[dict[str, object]]:
    parsed: list[dict[str, object]] = []
    for rule in rules:
        if ":" in rule:
            path, caps = rule.split(":", 1)
            parsed.append(
                {
                    "path": path.strip(),
                    "capabilities": [c.strip() for c in caps.split(",") if c.strip()],
                },
            )
        else:
            parsed.append({"path": rule.strip(), "capabilities": ["read"]})
    return parsed


def _parse_list(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


# --- Top-level commands ---


@app.command("status")
def status() -> None:
    """Show vault status (sealed / initialized)."""
    _print(_client().request("GET", "/sys/health"))


@app.command("init")
def init(
    init_token: str | None = typer.Option(
        None,
        "--init-token",
        envvar="APP_INIT_TOKEN",
        help="Init token (required if APP_INIT_TOKEN is set).",
    ),
) -> None:
    """Initialize the vault; prints the master key and root token (once)."""
    headers = {"X-Init-Token": init_token} if init_token else None
    result = _client().request("POST", "/sys/init", headers=headers)
    if (
        not isinstance(result, dict)
        or not isinstance(result.get("keys"), list)
        or not isinstance(result.get("root_token"), str)
    ):
        msg = "Invalid init response"
        raise CloudVaultError(msg)
    typer.echo("Master key (save it — shown only once):")
    for key in result["keys"]:
        typer.echo(f"  {key}")
    typer.echo(f"Root token: {result['root_token']}")
    config.set_token(result["root_token"])


@app.command("unseal")
def unseal(key: str = typer.Argument(..., help="Master key.")) -> None:
    """Unseal the vault with the master key."""
    _print(_client().request("POST", "/sys/unseal", json={"key": key}))


@app.command("seal")
def seal() -> None:
    """Seal the vault (admin only)."""
    _print(_client().request("POST", "/sys/seal"))


@app.command("login")
def login(
    username: str | None = typer.Option(None, "--username", "-u", help="Username."),
    password: str | None = typer.Option(None, "--password", "-p", help="Password."),
    token: str | None = typer.Option(None, "--token", "-t", help="Root token or JWT."),
) -> None:
    """Log in and store the token locally."""
    if token:
        config.set_token(token)
        typer.echo("Token saved.")
        return
    if not username or not password:
        typer.echo("Provide --username/--password or --token.", err=True)
        raise typer.Exit(1)
    result = _client().request(
        "POST", "/auth/login", json={"username": username, "password": password}
    )
    if not isinstance(result, dict) or not isinstance(result.get("access_token"), str):
        msg = "Invalid login response"
        raise CloudVaultError(msg)
    config.set_token(result["access_token"])
    typer.echo(f"Logged in as {username}.")


@app.command("logout")
def logout() -> None:
    """Clear the stored token."""
    config.clear_token()
    typer.echo("Logged out.")


@app.command("audit")
def audit(
    limit: int = typer.Option(200, "--limit", "-n", help="Number of entries."),
) -> None:
    """Show the audit log (admin only)."""
    _print(_client().request("GET", "/sys/audit", params={"limit": limit}))


@app.command("help")
def help_command(ctx: typer.Context) -> None:
    """Show help for all commands."""
    root = ctx.parent if ctx.parent is not None else ctx
    typer.echo(root.get_help())


# --- Secrets ---


@secret_app.command("list")
def secret_list(prefix: str = typer.Argument("", help="Path prefix.")) -> None:
    """List secrets (with status)."""
    _print(_client().request("GET", "/secret/list", params={"prefix": prefix}))


@secret_app.command("write")
def secret_write(
    path: str = typer.Argument(..., help="Secret path."),
    data: str = typer.Argument(..., help="JSON object."),
) -> None:
    """Create or update a secret (creates a new version)."""
    _print(
        _client().request(
            "POST", f"/secret/data/{path}", json={"data": _parse_json(data)}
        )
    )


@secret_app.command("read")
def secret_read(
    path: str = typer.Argument(..., help="Secret path."),
    version: int | None = typer.Option(None, "--version", "-v", help="Version number."),
) -> None:
    """Read a secret (latest or specific version)."""
    params = {"version": version} if version is not None else None
    _print(_client().request("GET", f"/secret/data/{path}", params=params))


@secret_app.command("delete")
def secret_delete(path: str = typer.Argument(..., help="Secret path.")) -> None:
    """Soft-delete a secret."""
    _ = _client().request("DELETE", f"/secret/data/{path}")
    typer.echo(f"Deleted {path}.")


@secret_app.command("undelete")
def secret_undelete(
    path: str = typer.Argument(..., help="Secret path."),
    version: int | None = typer.Option(None, "--version", "-v", help="Version number."),
) -> None:
    """Restore a soft-deleted secret (or a specific version)."""
    params = {"version": version} if version is not None else None
    _print(_client().request("POST", f"/secret/undelete/{path}", params=params))


@secret_app.command("versions")
def secret_versions(path: str = typer.Argument(..., help="Secret path.")) -> None:
    """List versions of a secret."""
    _print(_client().request("GET", f"/secret/versions/{path}"))


# --- Policies ---


@policy_app.command("list")
def policy_list() -> None:
    """List policies."""
    _print(_client().request("GET", "/sys/policies"))


@policy_app.command("create")
def policy_create(
    name: str = typer.Argument(..., help="Policy name."),
    rule: list[str] = typer.Option(
        [], "--rule", "-r", help="Rule 'path:cap1,cap2' (repeatable)."
    ),
) -> None:
    """Create a policy."""
    _print(
        _client().request(
            "POST", "/sys/policies", json={"name": name, "rules": _parse_rules(rule)}
        )
    )


@policy_app.command("read")
def policy_read(name: str = typer.Argument(..., help="Policy name.")) -> None:
    """Read a policy."""
    _print(_client().request("GET", f"/sys/policies/{name}"))


@policy_app.command("update")
def policy_update(
    name: str = typer.Argument(..., help="Policy name."),
    rule: list[str] = typer.Option(
        [], "--rule", "-r", help="Rule 'path:cap1,cap2' (repeatable)."
    ),
) -> None:
    """Update a policy's rules."""
    _print(
        _client().request(
            "PUT", f"/sys/policies/{name}", json={"rules": _parse_rules(rule)}
        )
    )


@policy_app.command("delete")
def policy_delete(name: str = typer.Argument(..., help="Policy name.")) -> None:
    """Delete a policy."""
    _ = _client().request("DELETE", f"/sys/policies/{name}")
    typer.echo(f"Deleted policy {name}.")


# --- Users ---


@user_app.command("list")
def user_list() -> None:
    """List users."""
    _print(_client().request("GET", "/sys/users"))


@user_app.command("create")
def user_create(
    username: str = typer.Argument(..., help="Username."),
    password: str = typer.Option(..., "--password", "-p", help="Password."),
    admin: bool = typer.Option(False, "--admin", help="Grant admin privileges."),
    policies: str = typer.Option(
        "", "--policies", help="Comma-separated policy names."
    ),
) -> None:
    """Create a user."""
    _print(
        _client().request(
            "POST",
            "/sys/users",
            json={
                "username": username,
                "password": password,
                "is_admin": admin,
                "policies": _parse_list(policies),
            },
        )
    )


@user_app.command("read")
def user_read(username: str = typer.Argument(..., help="Username.")) -> None:
    """Read a user."""
    _print(_client().request("GET", f"/sys/users/{username}"))


@user_app.command("update")
def user_update(
    username: str = typer.Argument(..., help="Username."),
    admin: bool | None = typer.Option(
        None, "--admin/--no-admin", help="Set admin flag."
    ),
    active: bool | None = typer.Option(
        None, "--active/--inactive", help="Set active flag."
    ),
    policies: str | None = typer.Option(
        None, "--policies", help="Comma-separated policy names."
    ),
) -> None:
    """Update a user."""
    body: dict[str, object] = {}
    if admin is not None:
        body["is_admin"] = admin
    if active is not None:
        body["is_active"] = active
    if policies is not None:
        body["policies"] = _parse_list(policies)
    _print(_client().request("PUT", f"/sys/users/{username}", json=body))


@user_app.command("delete")
def user_delete(username: str = typer.Argument(..., help="Username.")) -> None:
    """Delete a user."""
    _ = _client().request("DELETE", f"/sys/users/{username}")
    typer.echo(f"Deleted user {username}.")


# --- AppRoles ---


@approle_app.command("list")
def approle_list() -> None:
    """List AppRoles."""
    _print(_client().request("GET", "/sys/approle"))


@approle_app.command("create")
def approle_create(
    name: str = typer.Argument(..., help="AppRole name."),
    ttl: int = typer.Option(1800, "--ttl", help="Token TTL in seconds."),
    policies: str = typer.Option(
        "", "--policies", help="Comma-separated policy names."
    ),
) -> None:
    """Create an AppRole (secret_id is shown only once)."""
    _print(
        _client().request(
            "POST",
            "/sys/approle",
            json={"name": name, "token_ttl": ttl, "policies": _parse_list(policies)},
        )
    )


@approle_app.command("read")
def approle_read(name: str = typer.Argument(..., help="AppRole name.")) -> None:
    """Read an AppRole."""
    _print(_client().request("GET", f"/sys/approle/{name}"))


@approle_app.command("delete")
def approle_delete(name: str = typer.Argument(..., help="AppRole name.")) -> None:
    """Delete an AppRole."""
    _ = _client().request("DELETE", f"/sys/approle/{name}")
    typer.echo(f"Deleted AppRole {name}.")


def main() -> None:
    """CLI entry point with clean error handling."""
    try:
        app()
    except OSError:
        typer.echo("Configuration I/O failed", err=True)
        raise SystemExit(1) from None
    except CloudVaultError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
