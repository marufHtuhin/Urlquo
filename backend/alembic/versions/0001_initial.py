"""Initial migration: users, links, clicks.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-29
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=False)
    op.create_index("ix_users_id", "users", ["id"], unique=False)

    op.create_table(
        "links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("max_clicks", sa.Integer(), nullable=True),
        sa.Column("click_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("seller_title", sa.String(length=255), nullable=True),
        sa.Column("seller_price_bdt", sa.Numeric(10, 2), nullable=True),
        sa.Column("seller_bkash", sa.String(length=32), nullable=True),
        sa.Column("seller_whatsapp", sa.String(length=32), nullable=True),
        sa.Column("seller_description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_links_code", "links", ["code"], unique=False)
    op.create_index("ix_links_id", "links", ["id"], unique=False)
    op.create_index("ix_links_user_id", "links", ["user_id"], unique=False)

    op.create_table(
        "clicks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("link_id", sa.Integer(), nullable=False),
        sa.Column("clicked_at", sa.DateTime(), nullable=False),
        sa.Column("referrer", sa.Text(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("device", sa.String(length=32), nullable=False, server_default="Desktop"),
        sa.Column("browser", sa.String(length=32), nullable=False, server_default="Other"),
        sa.Column("os", sa.String(length=32), nullable=False, server_default="Other"),
        sa.Column("country", sa.String(length=64), nullable=False, server_default="Unknown"),
        sa.ForeignKeyConstraint(["link_id"], ["links.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clicks_id", "clicks", ["id"], unique=False)
    op.create_index("ix_clicks_link_id", "clicks", ["link_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_clicks_link_id", table_name="clicks")
    op.drop_index("ix_clicks_id", table_name="clicks")
    op.drop_table("clicks")
    op.drop_index("ix_links_user_id", table_name="links")
    op.drop_index("ix_links_id", table_name="links")
    op.drop_index("ix_links_code", table_name="links")
    op.drop_table("links")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
