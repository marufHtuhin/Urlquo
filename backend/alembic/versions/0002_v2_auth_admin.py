"""v2 auth + admin: password reset tokens table, is_active / is_admin /
password_changed_at on users.

- ``password_reset_tokens``: one row per forgot-password request. Only
  the sha256 hex digest of the 6-digit OTP is stored, never the OTP
  itself. ``attempts`` caps wrong guesses at 5 (the row is then marked
  used); ``used`` marks consumed / superseded / locked rows.
- ``users.is_active``: deactivated accounts cannot log in and their
  existing tokens are rejected. Defaults to true for existing rows.
- ``users.is_admin``: admins can manage users/links via /api/admin/*.
  Defaults to false; the startup bootstrap (ADMIN_EMAIL/ADMIN_PASSWORD)
  creates or promotes the admin account.
- ``users.password_changed_at``: set whenever a password is changed or
  reset; JWTs issued before it are rejected. NULL for users who never
  changed their password.

Column changes use ``batch_alter_table``: SQLite needs batch mode for
column changes; on MySQL it just issues normal ALTERs. ``server_default``
backfills existing rows.

Revision ID: 0002_v2_auth_admin
Revises: 0001_initial
Create Date: 2026-11-29
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_v2_auth_admin"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("1"),
            )
        )
        batch_op.add_column(
            sa.Column(
                "is_admin",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("0"),
            )
        )
        batch_op.add_column(
            sa.Column("password_changed_at", sa.DateTime(), nullable=True)
        )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "user_id",
            sa.Integer(),
            # Batch mode requires named constraints.
            sa.ForeignKey(
                "users.id",
                ondelete="CASCADE",
                name="fk_password_reset_tokens_user_id",
            ),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column(
            "attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "used",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_password_reset_tokens_user_id",
        "password_reset_tokens",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_password_reset_tokens_user_id", table_name="password_reset_tokens"
    )
    op.drop_table("password_reset_tokens")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("password_changed_at")
        batch_op.drop_column("is_admin")
        batch_op.drop_column("is_active")
