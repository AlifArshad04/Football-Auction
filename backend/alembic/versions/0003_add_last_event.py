"""add last_event to auction_state

Revision ID: 0003_add_last_event
Revises: 0002_add_distributed_pending
Create Date: 2023-12-27 02:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0003_add_last_event"
down_revision = "0002_add_distributed_pending"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("auction_state", sa.Column("last_event", sa.String(length=50), nullable=True))


def downgrade() -> None:
    op.drop_column("auction_state", "last_event")
