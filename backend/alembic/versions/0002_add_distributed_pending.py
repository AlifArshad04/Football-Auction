"""add distributed pending status

Revision ID: 0002_add_distributed_pending
Revises: 0001_init
Create Date: 2023-12-27 01:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0002_add_distributed_pending"
down_revision = "0001_init"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add new enum value to playerstatus
    op.execute("ALTER TYPE playerstatus ADD VALUE IF NOT EXISTS 'DISTRIBUTED_PENDING';")


def downgrade() -> None:
    # Downgrade not supported for enum value removal
    pass
