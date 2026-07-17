"""profile privacy settings + session revocation support

Adds:
  - users.show_last_seen        (Last Seen privacy toggle)
  - users.show_online_status    (Online status privacy toggle)
  - users.token_valid_after     (backs "change password" / "logout from all devices")

No existing data is modified or dropped. Existing rows get the new boolean
columns defaulted to True (previous behaviour: last seen & online status
were always visible), and token_valid_after defaults to NULL (no existing
session is force-logged-out by this migration).

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # batch_alter_table keeps this safe on SQLite (which can't ALTER TABLE
    # ADD COLUMN with some constraint combinations directly) as well as
    # Postgres/MySQL in production.
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("show_last_seen", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch_op.add_column(
            sa.Column("show_online_status", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch_op.add_column(
            sa.Column("token_valid_after", sa.DateTime(), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("token_valid_after")
        batch_op.drop_column("show_online_status")
        batch_op.drop_column("show_last_seen")
