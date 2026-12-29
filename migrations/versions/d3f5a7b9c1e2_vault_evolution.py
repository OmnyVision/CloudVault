"""vault evolution.

Revision ID: d3f5a7b9c1e2
Revises: 9b0e89ea0e6c
Create Date: 2026-10-26 00:00:00.000000

"""

from typing import TYPE_CHECKING

import sqlalchemy as sa
from alembic import op

if TYPE_CHECKING:
    from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "d3f5a7b9c1e2"
down_revision: str | Sequence[str] | None = "9b0e89ea0e6c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema to the Vault-like model."""
    # New tables
    _ = op.create_table(
        "system_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("sealed", sa.Boolean(), nullable=True),
        sa.Column("master_key_hash", sa.String(length=64), nullable=True),
        sa.Column("root_token_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk__system_state")),
    )
    _ = op.create_table(
        "app_roles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("role_id", sa.String(length=36), nullable=False),
        sa.Column("secret_id_hash", sa.String(length=64), nullable=False),
        sa.Column("token_ttl", sa.Integer(), nullable=True),
        sa.Column("policies", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk__app_roles")),
        sa.UniqueConstraint("name", name=op.f("uq__app_roles__name")),
        sa.UniqueConstraint("role_id", name=op.f("uq__app_roles__role_id")),
    )

    # users: add is_admin and policies
    op.add_column("users", sa.Column("is_admin", sa.Boolean(), nullable=True))
    op.add_column("users", sa.Column("policies", sa.JSON(), nullable=True))

    # Replace the old per-user policies table with a named-policy table
    op.drop_table("policies")
    _ = op.create_table(
        "policies",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("rules", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk__policies")),
        sa.UniqueConstraint("name", name=op.f("uq__policies__name")),
    )

    # secrets: drop owner semantics, add versioning metadata
    op.add_column("secrets", sa.Column("is_deleted", sa.Boolean(), nullable=True))
    op.add_column("secrets", sa.Column("current_version", sa.Integer(), nullable=True))

    # Move the current encrypted value into a secret_versions row (KV v2 model)
    op.execute(
        sa.text(
            """
            INSERT INTO secret_versions
                (secret_id, version, encrypted_value, created_at)
            SELECT s.id,
                   COALESCE((SELECT MAX(version) FROM secret_versions sv
                   WHERE sv.secret_id = s.id), 0) + 1,
                   s.encrypted_value,
                   COALESCE(s.updated_at, s.created_at)
            FROM secrets s
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE secrets
            SET current_version = (SELECT MAX(version) FROM secret_versions sv
                   WHERE sv.secret_id = secrets.id),
                is_deleted = false
            """
        )
    )

    op.drop_constraint("fk__secrets__owner_id__users", "secrets", type_="foreignkey")
    op.drop_column("secrets", "owner_id")
    op.alter_column(
        "secrets", "current_version", existing_type=sa.Integer(), nullable=False
    )
    op.drop_column("secrets", "encrypted_value")

    # Deduplicate secrets by path (keep the latest id), then enforce uniqueness
    op.execute(
        sa.text(
            """
            DELETE FROM secret_versions
            WHERE secret_id IN (
                SELECT id FROM secrets
                WHERE path IN (SELECT path FROM secrets GROUP BY path
                               HAVING COUNT(*) > 1)
                  AND id NOT IN (SELECT MAX(id) FROM secrets GROUP BY path)
            )
            """
        )
    )
    op.execute(
        sa.text(
            """
            DELETE FROM secrets
            WHERE path IN (SELECT path FROM secrets GROUP BY path
                               HAVING COUNT(*) > 1)
              AND id NOT IN (SELECT MAX(id) FROM secrets GROUP BY path)
            """
        )
    )
    op.create_unique_constraint("uq__secrets__path", "secrets", ["path"])

    # secret_versions: soft delete + unique (secret_id, version)
    op.add_column(
        "secret_versions", sa.Column("deleted_at", sa.DateTime(), nullable=True)
    )
    op.create_unique_constraint(
        "uq__secret_versions__secret_id_version",
        "secret_versions",
        ["secret_id", "version"],
    )

    # audit_logs: app_role_id + status_code
    op.add_column("audit_logs", sa.Column("app_role_id", sa.Integer(), nullable=True))
    op.add_column("audit_logs", sa.Column("status_code", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk__audit_logs__app_role_id__app_roles",
        "audit_logs",
        "app_roles",
        ["app_role_id"],
        ["id"],
    )


def downgrade() -> None:
    """Downgrade loses per-user policies and encrypted values."""
    op.drop_constraint(
        "fk__audit_logs__app_role_id__app_roles", "audit_logs", type_="foreignkey"
    )
    op.drop_column("audit_logs", "status_code")
    op.drop_column("audit_logs", "app_role_id")

    op.drop_constraint(
        "uq__secret_versions__secret_id_version", "secret_versions", type_="unique"
    )
    op.drop_column("secret_versions", "deleted_at")

    op.drop_constraint("uq__secrets__path", "secrets", type_="unique")
    op.add_column("secrets", sa.Column("encrypted_value", sa.Text(), nullable=True))
    op.add_column("secrets", sa.Column("owner_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk__secrets__owner_id__users",
        "secrets",
        "users",
        ["owner_id"],
        ["id"],
    )
    op.drop_column("secrets", "current_version")
    op.drop_column("secrets", "is_deleted")

    op.drop_table("policies")
    _ = op.create_table(
        "policies",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("path", sa.String(length=500), nullable=False),
        sa.Column("permissions", sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk__policies__user_id__users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk__policies")),
    )

    op.drop_column("users", "policies")
    op.drop_column("users", "is_admin")

    op.drop_table("app_roles")
    op.drop_table("system_state")
