"""
Seed the database with initial data: admin, teams, players, rules, and state.
"""
from datetime import datetime

from passlib.hash import pbkdf2_sha256
from sqlalchemy import select

from .config import get_settings
from .database import session_scope
from .models import (
    AuctionSettings,
    AuctionState,
    AuctionStatus,
    Player,
    PlayerCategory,
    PlayerStatus,
    Team,
)
from .rules import default_rules


def ensure_team(session, name: str, password: str, is_admin: bool = False):
    exists = session.execute(select(Team).where(Team.name == name)).scalar_one_or_none()
    if exists:
        return exists
    team = Team(name=name, password_hash=pbkdf2_sha256.hash(password), purse_total=120000, is_admin=is_admin)
    session.add(team)
    return team


def seed_players(session):
    existing = session.execute(select(Player.id)).first()
    if existing:
        return
    players = []
    # Category A
    for i in range(1, 7):
        players.append(Player(name=f"PlayerA{i}", category=PlayerCategory.A, base_price=10000, status=PlayerStatus.AVAILABLE))
    # Category B
    for i in range(1, 21):
        players.append(Player(name=f"PlayerB{i}", category=PlayerCategory.B, base_price=5000, status=PlayerStatus.AVAILABLE))
    # Category C
    for i in range(1, 31):
        players.append(Player(name=f"PlayerC{i}", category=PlayerCategory.C, base_price=3000, status=PlayerStatus.AVAILABLE))
    session.add_all(players)


def seed_rules(session):
    if session.get(AuctionSettings, 1):
        return
    rules = default_rules().model_dump()
    settings = AuctionSettings(id=1, rules_json=rules)
    session.add(settings)


def seed_state(session):
    if session.get(AuctionState, 1):
        return
    state = AuctionState(
        id=1,
        current_category=None,
        current_player_id=None,
        current_round=1,
        status=AuctionStatus.IDLE,
        current_price=None,
        current_leader_team_id=None,
        updated_at=datetime.utcnow(),
    )
    session.add(state)


def run_seed():
    settings = get_settings()
    print(f"Seeding database at {settings.database_url}")
    with session_scope() as session:
        # Admin user
        ensure_team(session, settings.admin_name, settings.admin_password, is_admin=True)
        # Teams
        for i in range(1, settings.team_count + 1):
            ensure_team(session, f"Team{i}", f"{settings.team_password_prefix}{i}")
        seed_players(session)
        seed_rules(session)
        seed_state(session)
    print("Seeding complete.")


if __name__ == "__main__":
    run_seed()
