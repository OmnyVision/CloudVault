from dataclasses import dataclass, field


@dataclass
class Identity:
    """Authenticated identity (user, approle or root)."""

    subject: str
    kind: str
    policies: list[str] = field(default_factory=list)
    is_admin: bool = False
    actor_name: str | None = None
    user_id: int | None = None
    app_role_id: int | None = None
