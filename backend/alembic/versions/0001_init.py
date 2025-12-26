"""initial schema

Revision ID: 0001_init
Revises: 
Create Date: 2023-12-27 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "teams",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("purse_total", sa.Integer(), nullable=False),
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "players",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("category", sa.Enum("A", "B", "C", name="playercategory"), nullable=False),
        sa.Column("base_price", sa.Integer(), nullable=False),
        sa.Column("status", sa.Enum("AVAILABLE", "SOLD", "UNSOLD", "DISTRIBUTED", name="playerstatus"), nullable=False),
        sa.Column("meta", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "auction_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("rules_json", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "auction_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("current_category", sa.Enum("A", "B", "C", name="playercategory"), nullable=True),
        sa.Column("current_player_id", sa.Integer(), nullable=True),
        sa.Column("current_round", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.Enum("IDLE", "LIVE", "PAUSED", "DONE", name="auctionstatus"), nullable=False),
        sa.Column("current_price", sa.Integer(), nullable=True),
        sa.Column("current_leader_team_id", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["current_leader_team_id"], ["teams.id"], ),
        sa.ForeignKeyConstraint(["current_player_id"], ["players.id"], ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "bids",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("amount > 0", name="ck_bid_amount_positive"),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "purchases",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("category", sa.Enum("A", "B", "C", name="playercategory"), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("price > 0", name="ck_purchase_price_positive"),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("player_id", name="uq_purchase_player"),
    )


def downgrade() -> None:
    op.drop_table("purchases")
    op.drop_table("bids")
    op.drop_table("auction_state")
    op.drop_table("auction_settings")
    op.drop_table("players")
    op.drop_table("teams")
