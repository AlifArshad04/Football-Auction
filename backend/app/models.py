import enum
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


class PlayerCategory(str, enum.Enum):
    A = "A"
    B = "B"
    C = "C"


class PlayerStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    SOLD = "SOLD"
    UNSOLD = "UNSOLD"
    DISTRIBUTED_PENDING = "DISTRIBUTED_PENDING"
    DISTRIBUTED = "DISTRIBUTED"


class AuctionStatus(str, enum.Enum):
    IDLE = "IDLE"
    LIVE = "LIVE"
    PAUSED = "PAUSED"
    DONE = "DONE"


class Team(Base):
    __tablename__ = "teams"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    purse_total = Column(Integer, nullable=False, default=120000)
    is_admin = Column(Boolean, default=False, nullable=False)

    bids = relationship("Bid", back_populates="team")
    purchases = relationship("Purchase", back_populates="team")


class Player(Base):
    __tablename__ = "players"
    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    category = Column(Enum(PlayerCategory), nullable=False)
    base_price = Column(Integer, nullable=False)
    status = Column(Enum(PlayerStatus), nullable=False, default=PlayerStatus.AVAILABLE)
    meta = Column(JSON, nullable=True)

    bids = relationship("Bid", back_populates="player")
    purchases = relationship("Purchase", back_populates="player")


class AuctionSettings(Base):
    __tablename__ = "auction_settings"
    id = Column(Integer, primary_key=True, default=1)
    rules_json = Column(JSON, nullable=False)


class AuctionState(Base):
    __tablename__ = "auction_state"
    id = Column(Integer, primary_key=True, default=1)
    current_category = Column(Enum(PlayerCategory), nullable=True)
    current_player_id = Column(Integer, ForeignKey("players.id"), nullable=True)
    current_round = Column(Integer, default=1, nullable=False)
    status = Column(Enum(AuctionStatus), nullable=False, default=AuctionStatus.IDLE)
    current_price = Column(Integer, nullable=True)
    current_leader_team_id = Column(Integer, ForeignKey("teams.id"), nullable=True)
    last_event = Column(String(50), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    current_player = relationship("Player")
    current_leader_team = relationship("Team", foreign_keys=[current_leader_team_id])


class Bid(Base):
    __tablename__ = "bids"
    id = Column(Integer, primary_key=True)
    team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False)
    amount = Column(Integer, nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    team = relationship("Team", back_populates="bids")
    player = relationship("Player", back_populates="bids")

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_bid_amount_positive"),
    )


class Purchase(Base):
    __tablename__ = "purchases"
    id = Column(Integer, primary_key=True)
    team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    player_id = Column(Integer, ForeignKey("players.id"), nullable=False)
    price = Column(Integer, nullable=False)
    category = Column(Enum(PlayerCategory), nullable=False)
    round = Column(Integer, nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    team = relationship("Team", back_populates="purchases")
    player = relationship("Player", back_populates="purchases")

    __table_args__ = (
        UniqueConstraint("player_id", name="uq_purchase_player"),
        CheckConstraint("price > 0", name="ck_purchase_price_positive"),
    )


# Derived helper functions
def compute_team_stats(team: Team) -> dict[str, Any]:
    """Summarize team purse remaining, spend by category, and counts."""
    total_spend = sum(p.price for p in team.purchases)
    spend_by_cat: dict[str, int] = {}
    count_by_cat: dict[str, int] = {}
    for p in team.purchases:
        spend_by_cat[p.category.value] = spend_by_cat.get(p.category.value, 0) + p.price
        count_by_cat[p.category.value] = count_by_cat.get(p.category.value, 0) + 1

    return {
        "purse_total": team.purse_total,
        "purse_spent": total_spend,
        "purse_remaining": team.purse_total - total_spend,
        "spend_by_category": spend_by_cat,
        "count_by_category": count_by_cat,
        "total_players": len(team.purchases),
    }
