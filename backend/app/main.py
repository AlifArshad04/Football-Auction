from typing import Dict, List

import csv
import io

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Response, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text, delete
from sqlalchemy.orm import Session

from passlib.hash import pbkdf2_sha256

from .auth import create_token, get_current_team, get_db, require_admin
from .config import get_settings
from .database import SessionLocal, session_scope
from .models import (
    AuctionSettings,
    AuctionState,
    AuctionStatus,
    Bid,
    Player,
    PlayerCategory,
    PlayerStatus,
    Purchase,
    Team,
)
from .rules import (
    AuctionRules,
    RuleError,
    check_bid_increment,
    check_category_b_balance_constraint,
    check_category_spend,
    check_purse_cap,
    default_rules,
)

def create_app() -> FastAPI:
    app = FastAPI(title="Auction Backend", version="0.1.0")

    # Allow LAN clients; adjust origins in production.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health(db: Session = Depends(get_db)):
        db.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.get("/rules")
    def rules_preview():
        rules: AuctionRules = default_rules()
        return rules.model_dump()

    @app.post("/auth/login")
    def login(payload: Dict[str, str], db: Session = Depends(get_db)):
        name = payload.get("name")
        password = payload.get("password")
        if not name or not password:
            raise HTTPException(status_code=400, detail="Missing credentials")
        team = db.execute(select(Team).where(Team.name == name)).scalar_one_or_none()
        if not team:
            raise HTTPException(status_code=401, detail="Invalid credentials")
        # Passwords are hashed; for brevity using passlib verify in plain compare
        if not pbkdf2_sha256.verify(password, team.password_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        token = create_token(team)
        return {"token": token, "team": {"id": team.id, "name": team.name, "is_admin": team.is_admin}}

    @app.get("/auction/state")
    def auction_state(db: Session = Depends(get_db)):
        state = db.get(AuctionState, 1)
        return serialize_state(state, db)

    @app.get("/teams/me")
    def teams_me(current: Team = Depends(get_current_team), db: Session = Depends(get_db)):
        rows = (
            db.execute(
                select(Purchase, Player)
                .join(Player, Player.id == Purchase.player_id)
                .where(Purchase.team_id == current.id)
            )
        ).all()
        spent = sum(row.Purchase.price for row in rows)
        counts = {}
        squad = []
        for row in rows:
            purchase = row.Purchase
            player = row.Player
            counts[purchase.category.value] = counts.get(purchase.category.value, 0) + 1
            squad.append(
                {"id": player.id, "name": player.name, "category": player.category.value, "price": purchase.price}
            )
        return {
            "id": current.id,
            "name": current.name,
            "purse_total": current.purse_total,
            "purse_spent": spent,
            "purse_remaining": current.purse_total - spent,
            "counts": counts,
            "squad": squad,
            "is_admin": current.is_admin,
        }

    @app.get("/teams/summary")
    def teams_summary(admin: Team = Depends(require_admin), db: Session = Depends(get_db)):
        teams = db.execute(select(Team).where(Team.is_admin == False)).scalars().all()  # noqa: E712
        out = []
        for t in teams:
            purchases = db.execute(select(Purchase).where(Purchase.team_id == t.id)).scalars().all()
            spent = sum(p.price for p in purchases)
            count_by_cat: Dict[str, int] = {}
            spend_by_cat: Dict[str, int] = {}
            for p in purchases:
                count_by_cat[p.category.value] = count_by_cat.get(p.category.value, 0) + 1
                spend_by_cat[p.category.value] = spend_by_cat.get(p.category.value, 0) + p.price
            out.append(
                {
                    "id": t.id,
                    "name": t.name,
                    "spent": spent,
                    "remaining": t.purse_total - spent,
                    "total_players": len(purchases),
                    "count_by_category": count_by_cat,
                    "spend_by_category": spend_by_cat,
                }
            )
        return out

    @app.get("/players")
    def list_players(db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        players = db.execute(select(Player)).scalars().all()
        return [serialize_player(p) for p in players]

    @app.get("/players/public")
    def list_players_public(db: Session = Depends(get_db)):
        players = db.execute(select(Player)).scalars().all()
        return [serialize_player(p) for p in players]
    
    @app.get("/players/live")
    def live_players(db: Session = Depends(get_db)):
        players = db.execute(
            select(Player).where(Player.status.in_([PlayerStatus.AVAILABLE, PlayerStatus.UNSOLD])).order_by(Player.category, Player.id)
        ).scalars().all()
        return [serialize_player(p) for p in players]

    @app.get("/players/public")
    def list_players_public(db: Session = Depends(get_db)):
        players = db.execute(select(Player)).scalars().all()
        return [serialize_player(p) for p in players]

    @app.get("/auction/admin/distribution_csv")
    def distribution_csv(db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        players = db.execute(
            select(Player).where(Player.status == PlayerStatus.DISTRIBUTED_PENDING).order_by(Player.category, Player.id)
        ).scalars().all()
        lines = ["id,name,category,base_price,status"]
        for p in players:
            lines.append(f"{p.id},{p.name},{p.category.value},{p.base_price},{p.status.value}")
        csv_data = "\n".join(lines)
        return Response(content=csv_data, media_type="text/csv")

    @app.get("/auction/admin/queues")
    def queues(db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        state = db.get(AuctionState, 1)
        round1_pending = db.execute(
            select(Player).where(Player.status == PlayerStatus.AVAILABLE).order_by(Player.category, Player.id)
        ).scalars().all()
        reauction_queue = db.execute(
            select(Player).where(Player.status == PlayerStatus.UNSOLD).order_by(Player.category, Player.id)
        ).scalars().all()
        distribution = db.execute(
            select(Player).where(Player.status == PlayerStatus.DISTRIBUTED_PENDING).order_by(Player.category, Player.id)
        ).scalars().all()
        return {
            "current_round": state.current_round if state else 1,
            "round1_pending": [serialize_player(p) for p in round1_pending],
            "reauction_queue": [serialize_player(p) for p in reauction_queue],
            "distribution": [serialize_player(p) for p in distribution],
        }

    @app.post("/players")
    def create_player(payload: Dict, db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        player = Player(
            name=payload["name"],
            category=PlayerCategory(payload["category"]),
            base_price=payload["base_price"],
            status=PlayerStatus.AVAILABLE,
            meta=payload.get("meta"),
        )
        db.add(player)
        db.commit()
        db.refresh(player)
        return serialize_player(player)

    @app.patch("/players/{player_id}")
    def update_player(player_id: int, payload: Dict, db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        player = db.get(Player, player_id)
        if not player:
            raise HTTPException(status_code=404, detail="Player not found")
        for field in ["name", "base_price", "status"]:
            if field in payload:
                setattr(player, field, payload[field])
        db.commit()
        db.refresh(player)
        return serialize_player(player)

    @app.delete("/players/{player_id}")
    def delete_player(player_id: int, db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        player = db.get(Player, player_id)
        if not player:
            raise HTTPException(status_code=404, detail="Player not found")
        db.delete(player)
        db.commit()
        return {"status": "deleted"}

    @app.post("/admin/reset")
    def reset_auction(db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        db.execute(delete(Bid))
        db.execute(delete(Purchase))
        db.execute(delete(AuctionState))
        # reset player statuses to AVAILABLE
        db.execute(text("UPDATE players SET status='AVAILABLE'"))
        db.commit()
        broadcast_state("RESET")
        return {"status": "auction_reset"}

    @app.post("/admin/reset_teams")
    def reset_teams(db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        db.execute(delete(Team).where(Team.is_admin == False))  # noqa: E712
        db.commit()
        return {"status": "teams_reset"}

    @app.post("/admin/reset_players")
    def reset_players(db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        db.execute(text("UPDATE players SET status='AVAILABLE'"))
        db.commit()
        return {"status": "players_reset"}

    @app.post("/admin/import_players")
    def import_players(payload: Dict, db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        items = payload.get("players", [])
        created = []
        for item in items:
            p = Player(
                name=item["name"],
                category=PlayerCategory(item["category"]),
                base_price=item["base_price"],
                status=PlayerStatus.AVAILABLE,
            )
            db.add(p)
            created.append(p)
        db.commit()
        return {"created": len(created)}

    @app.post("/admin/import_players_csv")
    async def import_players_csv(file: UploadFile = File(...), db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        content = await file.read()
        text_stream = io.StringIO(content.decode("utf-8"))
        reader = csv.reader(text_stream)
        created = 0
        for row in reader:
            if not row or len(row) < 3:
                continue
            # Skip header row if present
            if row[0].lower().startswith("name") and row[1].lower().startswith("cat"):
                continue
            try:
                name, category, base_price = row[0].strip(), row[1].strip(), int(row[2])
            except Exception:
                continue
            db.add(
                Player(
                    name=name,
                    category=PlayerCategory(category),
                    base_price=base_price,
                    status=PlayerStatus.AVAILABLE,
                )
            )
            created += 1
        db.commit()
        return {"created": created}

    @app.get("/admin/base_prices")
    def base_prices(db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        rows = db.execute(
            text(
                "SELECT category, MIN(base_price) as base_price FROM players GROUP BY category"
            )
        ).all()
        return {row.category: row.base_price for row in rows}

    @app.post("/admin/base_prices")
    def set_base_price(payload: Dict, db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        category = payload["category"]
        base_price = int(payload["base_price"])
        db.execute(
            text("UPDATE players SET base_price = :bp WHERE category = :cat"),
            {"bp": base_price, "cat": category},
        )
        db.commit()
        return {"status": "updated", "category": category, "base_price": base_price}

    @app.post("/admin/teams")
    def create_or_update_team(payload: Dict, db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        team_id = payload.get("id")
        name = payload["name"]
        password = payload["password"]
        purse_total = payload.get("purse_total", 120000)
        if team_id:
            team = db.get(Team, team_id)
            if not team:
                raise HTTPException(status_code=404, detail="Team not found")
            team.name = name
            team.purse_total = purse_total
            if password:
                team.password_hash = pbkdf2_sha256.hash(password)
        else:
            team = Team(name=name, purse_total=purse_total, password_hash=pbkdf2_sha256.hash(password), is_admin=False)
            db.add(team)
        db.commit()
        return {"id": team.id, "name": team.name}

    @app.post("/auction/admin/start_player")
    def start_player(payload: Dict, db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        player_id = payload["player_id"]
        player = db.get(Player, player_id)
        if not player:
            raise HTTPException(status_code=404, detail="Player not found")
        state = db.get(AuctionState, 1) or AuctionState(id=1)
        state.current_player_id = player.id
        state.current_category = player.category
        state.current_price = player.base_price
        state.status = AuctionStatus.LIVE
        state.current_leader_team_id = None
        state.last_event = "PLAYER_STARTED"
        db.add(state)
        db.commit()
        broadcast_state()
        return serialize_state(state, db)

    @app.post("/auction/admin/pause")
    def pause(db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        state = db.get(AuctionState, 1)
        if not state:
            raise HTTPException(status_code=400, detail="No auction state")
        state.status = AuctionStatus.PAUSED
        db.commit()
        broadcast_state()
        return serialize_state(state, db)

    @app.post("/auction/admin/resume")
    def resume(db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        state = db.get(AuctionState, 1)
        if not state or not state.current_player_id:
            raise HTTPException(status_code=400, detail="No player set")
        state.status = AuctionStatus.LIVE
        db.commit()
        broadcast_state()
        return serialize_state(state, db)

    @app.post("/auction/admin/close_player")
    def close_player(payload: Dict, db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        outcome = payload.get("outcome")  # "sold" or "unsold"
        state = db.get(AuctionState, 1)
        if not state or not state.current_player_id:
            raise HTTPException(status_code=400, detail="No active player")
        player = db.get(Player, state.current_player_id)
        if outcome == "sold":
            if not state.current_leader_team_id or not state.current_price:
                raise HTTPException(status_code=400, detail="No winning bid")
            purchase = Purchase(
                team_id=state.current_leader_team_id,
                player_id=player.id,
                price=state.current_price,
                category=player.category,
                round=state.current_round,
            )
            player.status = PlayerStatus.SOLD
            db.add(purchase)
            event = "PLAYER_SOLD"
        else:
            if state.current_round == 1:
                player.status = PlayerStatus.UNSOLD
            else:
                player.status = PlayerStatus.DISTRIBUTED_PENDING
            event = "PLAYER_UNSOLD"
        state.status = AuctionStatus.PAUSED
        state.last_event = event
        db.commit()
        broadcast_state(event)
        return {"status": "closed", "event": event}

    @app.post("/auction/admin/next_player")
    def next_player(payload: Dict, db: Session = Depends(get_db), admin: Team = Depends(require_admin)):
        state = db.get(AuctionState, 1) or AuctionState(id=1, current_round=1, status=AuctionStatus.IDLE)
        next_player = None
        if state.current_round == 1:
            next_player = (
                db.execute(
                    select(Player)
                    .where(Player.status == PlayerStatus.AVAILABLE)
                    .order_by(Player.category, Player.id)
                )
                .scalars()
                .first()
            )
            if not next_player:
                state.current_round = 2
        if state.current_round == 2 and not next_player:
            next_player = (
                db.execute(
                    select(Player)
                    .where(Player.status == PlayerStatus.UNSOLD)
                    .order_by(Player.category, Player.id)
                )
                .scalars()
                .first()
            )
        if next_player:
            state.current_player_id = next_player.id
            state.current_category = next_player.category
            state.current_price = next_player.base_price
            state.current_leader_team_id = None
            state.status = AuctionStatus.LIVE
            state.last_event = "PLAYER_STARTED"
        else:
            state.current_player_id = None
            state.current_category = None
            state.current_price = None
            state.current_leader_team_id = None
            state.status = AuctionStatus.DONE
            state.last_event = "ROUND_COMPLETE"
        db.add(state)
        db.commit()
        broadcast_state()
        return serialize_state(state, db)

    @app.post("/auction/bid")
    def place_bid(payload: Dict, current: Team = Depends(get_current_team), db: Session = Depends(get_db)):
        state = db.get(AuctionState, 1)
        if not state or state.status != AuctionStatus.LIVE:
            raise HTTPException(status_code=400, detail="Auction not live")
        player = db.get(Player, state.current_player_id)
        amount = int(payload["amount"])
        rules = load_rules(db)
        # hydrate purchases for rule checks
        current.purchases = db.execute(select(Purchase).where(Purchase.team_id == current.id)).scalars().all()
        errors = []  # type: List[RuleError]
        if state.current_leader_team_id:
            errors += check_bid_increment(rules, player.category, state.current_price, amount)
        else:
            if amount < (state.current_price or 0):
                errors.append(RuleError("MIN_BASE", "Bid must be at least current price", {"min": state.current_price}))
        errors += check_purse_cap(rules, current, amount)
        errors += check_category_spend(rules, current, player.category, amount)
        if errors:
            return JSONResponse(status_code=400, content={"errors": [err.__dict__ for err in errors]})
        bid = Bid(team_id=current.id, player_id=player.id, amount=amount)
        state.current_price = amount
        state.current_leader_team_id = current.id
        state.last_event = "BID_PLACED"
        db.add(bid)
        db.commit()
        broadcast_state("BID_PLACED")
        return {"status": "accepted", "amount": amount}

    @app.get("/auction/bids/recent")
    def recent_bids(limit: int = 20, db: Session = Depends(get_db)):
        rows = (
            db.execute(
                select(Bid, Team, Player)
                .join(Team, Team.id == Bid.team_id)
                .join(Player, Player.id == Bid.player_id)
                .order_by(Bid.timestamp.desc())
                .limit(limit)
            )
        ).all()
        out = []
        for row in rows:
            bid = row.Bid
            team = row.Team
            player = row.Player
            out.append(
                {
                    "id": bid.id,
                    "team_id": bid.team_id,
                    "team_name": team.name,
                    "player_id": bid.player_id,
                    "player_name": player.name,
                    "amount": bid.amount,
                    "timestamp": bid.timestamp.isoformat() if bid.timestamp else None,
                }
            )
        return out

    @app.websocket("/ws/auction")
    async def auction_ws(ws: WebSocket):
        await ws.accept()
        clients.add(ws)
        await ws.send_json({"event": "AUCTION_STATE_UPDATED", "data": serialize_state_cached()})
        try:
            while True:
                await ws.receive_text()  # keep alive
        except WebSocketDisconnect:
            clients.discard(ws)

    return app


app = create_app()

clients: set = set()
_cached_state = None


def broadcast_state(event: str = "AUCTION_STATE_UPDATED"):
    import anyio

    async def _broadcast():
        data = {"event": event, "data": serialize_state_cached()}
        for ws in list(clients):
            try:
                await ws.send_json(data)
            except Exception:
                clients.discard(ws)
    anyio.from_thread.run(_broadcast)


def serialize_state(state: AuctionState, session: Session | None = None):
    if not state:
        return {}
    player_info = None
    leader_name = None
    if session and state.current_player_id:
        player = session.get(Player, state.current_player_id)
        if player:
            player_info = serialize_player(player)
    if session and state.current_leader_team_id:
        leader = session.get(Team, state.current_leader_team_id)
        if leader:
            leader_name = leader.name
    return {
        "status": state.status.value if state.status else None,
        "current_player_id": state.current_player_id,
        "current_category": state.current_category.value if state.current_category else None,
        "current_price": state.current_price,
        "current_leader_team_id": state.current_leader_team_id,
        "current_leader_team_name": leader_name,
        "current_round": state.current_round,
        "updated_at": state.updated_at.isoformat() if state.updated_at else None,
        "current_player": player_info,
        "last_event": state.last_event,
    }


def serialize_state_cached():
    global _cached_state
    with session_scope() as session:
        _cached_state = serialize_state(session.get(AuctionState, 1), session)
        return _cached_state


def serialize_player(p: Player):
    return {"id": p.id, "name": p.name, "category": p.category.value, "base_price": p.base_price, "status": p.status.value}


def load_rules(db: Session) -> AuctionRules:
    settings = db.get(AuctionSettings, 1)
    if settings:
        return AuctionRules(**settings.rules_json)
    return default_rules()
