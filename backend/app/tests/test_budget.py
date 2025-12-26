import pytest

from app.models import Player, PlayerCategory, PlayerStatus, Purchase, Team
from app.rules import AuctionRules, CategoryRule, IncrementTier, compute_required_min_remaining_purse, default_rules


def make_team(counts_by_cat):
    team = Team(name="T", password_hash="x", purse_total=120000, is_admin=False)
    purchases = []
    pid = 1
    for cat, prices in counts_by_cat.items():
        for price in prices:
            purchases.append(Purchase(team=team, price=price, category=PlayerCategory(cat), player_id=pid, round=1))
            pid += 1
    team.purchases = purchases
    return team


def make_pool(counts):
    players = []
    pid = 100
    for cat, items in counts.items():
        for base_price in items:
            players.append(
                Player(
                    id=pid,
                    name=f"P{pid}",
                    category=PlayerCategory(cat),
                    base_price=base_price,
                    status=PlayerStatus.AVAILABLE,
                )
            )
            pid += 1
    return players


def test_min_budget_with_unmet_quotas():
    rules = default_rules()
    # Current team: A1 (10000), B2 (5000 each), C3 (3000 each) => total players 6
    team = make_team({"A": [10000], "B": [5000, 5000], "C": [3000, 3000, 3000]})
    pool = make_pool(
        {
            "A": [10000, 12000],
            "B": [5000, 5000, 6000],
            "C": [3000, 3000, 4000, 5000, 6000],
        }
    )
    needed = compute_required_min_remaining_purse(team, pool, rules, min_squad_size=15)
    # Need 9 more players; unmet quotas: B needs 2, C needs 4. With given pool, cheapest are
    # B: 5k,5k =>10k; C: 3k,3k,4k,5k =>15k (quota satisfied); remaining 3 slots use next cheapest overall 6k,6k,10k =>22k; total 47k.
    assert needed == 47000


def test_min_budget_when_no_quotas_unmet():
    rules = default_rules()
    team = make_team({"A": [10000], "B": [5000, 5000, 5000, 5000], "C": [3000] * 7})
    pool = make_pool({"A": [10000], "B": [5000], "C": [3000, 3000, 3000]})
    needed = compute_required_min_remaining_purse(team, pool, rules, min_squad_size=15)
    # Has 12 players already, no unmet quotas; needs 3 cheapest overall (3k,3k,3k) = 9k
    assert needed == 9000


def test_insufficient_players_raises():
    rules = default_rules()
    team = make_team({"A": [10000], "B": [5000], "C": [3000]})
    pool = make_pool({"A": [10000], "B": [5000]})  # not enough to fill 12 remaining slots
    with pytest.raises(ValueError):
        compute_required_min_remaining_purse(team, pool, rules, min_squad_size=15)
