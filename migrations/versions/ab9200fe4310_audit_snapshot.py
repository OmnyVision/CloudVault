"""Preserve historical actor IDs and names independent of account lifecycle."""

import sqlalchemy as sa
from alembic import op

revision = "ab9200fe4310"
down_revision = "d3f5a7b9c1e2"


def upgrade() -> None:
    op.add_column("audit_logs", sa.Column("actor_name", sa.String(100)))
    op.alter_column("audit_logs", "path", type_=sa.Text())
    op.execute(
        """UPDATE audit_logs a SET actor_name=r.name FROM app_roles r
         WHERE a.app_role_id=r.id"""
    )
    op.execute(
        """UPDATE audit_logs a SET actor_name=u.username FROM users u
         WHERE a.user_id=u.id"""
    )
    op.drop_constraint("fk__audit_logs__app_role_id__app_roles", "audit_logs")
    op.drop_constraint("fk__audit_logs__user_id__users", "audit_logs")


def downgrade() -> None:
    # Let PostgreSQL abort the transaction if a historical actor is gone.
    op.create_foreign_key(
        "fk__audit_logs__app_role_id__app_roles",
        "audit_logs",
        "app_roles",
        ["app_role_id"],
        ["id"],
    )
    op.create_foreign_key(
        "fk__audit_logs__user_id__users", "audit_logs", "users", ["user_id"], ["id"]
    )
    op.alter_column("audit_logs", "path", type_=sa.String(500))
    op.drop_column("audit_logs", "actor_name")
