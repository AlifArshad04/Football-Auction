from app.models import PlayerCategory, Purchase, Team
from app.rules import (
    AuctionRules,
    CategoryRule,
    IncrementTier,
    RuleError,
    check_bid_increment,
    check_category_b_balance_constraint,
    check_category_spend,
    check_purse_cap,
    default_rules,
)


def build_team(spend_map):
    team = Team(name="T", password_hash="x", purse_total=120000, is_admin=False)
    purchases = []
    for cat, amounts in spend_map.items():
        for price in amounts:
            purchases.append(Purchase(team=team, price=price, category=PlayerCategory(cat), player_id=0, round=1))
    team.purchases = purchases
    return team


def test_increment_rules():
    rules = default_rules()
    errors = check_bid_increment(rules, PlayerCategory.A, current_price=15000, bid_amount=15500)
    assert errors and errors[0].code == "INC"
    errors = check_bid_increment(rules, PlayerCategory.A, current_price=15000, bid_amount=16000)
    assert not errors
    errors = check_bid_increment(rules, PlayerCategory.B, current_price=9000, bid_amount=9900)
    assert errors and errors[0].code == "INC"


def test_purse_cap_and_category_spend():
    rules = default_rules()
    team = build_team({"A": [20000, 20000], "B": [10000]})
    errors = check_purse_cap(rules, team, bid_amount=80000)
    assert errors and errors[0].code == "CAP"
    errors = check_category_spend(rules, team, PlayerCategory.A, bid_amount=15000)
    assert errors and errors[0].code == "CAT_SPEND"


def test_category_b_balance_constraint():
    rules = default_rules()
    team = build_team({"B": [2000] * 8})
    # Spend 16k, so remaining 104k; should pass threshold requirement
    errors = check_category_b_balance_constraint(rules, team)
    assert not errors

    team2 = build_team({"B": [12000] * 8})
    # Spend 96k, remaining 24k, which is above 21k -> ok
    assert not check_category_b_balance_constraint(rules, team2)

    team3 = build_team({"B": [13000] * 8})
    # Spend 104k, remaining 16k -> should fail threshold branch
    errors = check_category_b_balance_constraint(rules, team3)
    assert errors and isinstance(errors[0], RuleError)

    team4 = build_team({"B": [5000] * 3})
    # Only 3 players, should compute min remaining budget
    errors = check_category_b_balance_constraint(rules, team4)
    assert not errors  # enough balance left
