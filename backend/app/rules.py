from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from pydantic import BaseModel, Field, validator

from .models import Player, PlayerCategory, PlayerStatus, Team


class IncrementTier(BaseModel):
    until: Optional[int] = Field(None, description="Price threshold (exclusive). None means infinity.")
    min_increment: int = Field(..., gt=0)


class CategoryRule(BaseModel):
    code: PlayerCategory
    base_price: int
    min_quota: int = 0
    max_quota: Optional[int] = None
    max_spend: Optional[int] = None
    increments: List[IncrementTier]


class AuctionRules(BaseModel):
    purse_total: int
    min_squad: int
    categories: Dict[str, CategoryRule]
    conditional: dict

    model_config = {"use_enum_values": True}

    @validator("categories")
    def ensure_categories(cls, v: Dict[PlayerCategory, CategoryRule]):
        if not v:
            raise ValueError("At least one category is required")
        return v


def default_rules() -> AuctionRules:
    return AuctionRules(
        purse_total=120000,
        min_squad=15,
        categories={
            PlayerCategory.A.value: CategoryRule(
                code=PlayerCategory.A,
                base_price=10000,
                min_quota=1,
                max_quota=6,
                max_spend=50000,
                increments=[
                    IncrementTier(until=20000, min_increment=1000),
                    IncrementTier(until=None, min_increment=2000),
                ],
            ),
            PlayerCategory.B.value: CategoryRule(
                code=PlayerCategory.B,
                base_price=5000,
                min_quota=4,
                increments=[
                    IncrementTier(until=8000, min_increment=500),
                    IncrementTier(until=None, min_increment=1000),
                ],
            ),
            PlayerCategory.C.value: CategoryRule(
                code=PlayerCategory.C,
                base_price=3000,
                min_quota=7,
                increments=[
                    IncrementTier(until=8000, min_increment=500),
                    IncrementTier(until=None, min_increment=1000),
                ],
            ),
        },
        conditional={
            "category_b_balance": {
                "threshold_players": 8,
                "min_balance_if_threshold_met": 21000,
                "use_min_remaining_budget_if_under": True,
            }
        },
    )


@dataclass
class RuleError:
    code: str
    message: str
    context: dict


def min_increment_for(rules: AuctionRules, category: PlayerCategory, current_price: int) -> int:
    tiers = rules.categories[category.value].increments
    for tier in tiers:
        if tier.until is None or current_price < tier.until:
            return tier.min_increment
    return tiers[-1].min_increment


def check_bid_increment(rules: AuctionRules, category: PlayerCategory, current_price: int, bid_amount: int) -> List[RuleError]:
    required = min_increment_for(rules, category, current_price)
    if bid_amount - current_price < required:
        return [RuleError(code="INC", message=f"Increment too low. Need >= {required}", context={"required": required})]
    return []


def check_purse_cap(rules: AuctionRules, team: Team, bid_amount: int) -> List[RuleError]:
    stats = team_stats_from_relationships(team)
    if stats["purse_spent"] + bid_amount > rules.purse_total:
        return [RuleError(code="CAP", message="Bid exceeds purse cap", context={"cap": rules.purse_total})]
    return []


def check_category_spend(rules: AuctionRules, team: Team, category: PlayerCategory, bid_amount: int) -> List[RuleError]:
    cat_rule = rules.categories[category.value]
    if cat_rule.max_spend is None:
        return []
    stats = team_stats_from_relationships(team)
    spent = stats["spend_by_category"].get(category.value, 0) + bid_amount
    if spent > cat_rule.max_spend:
        return [RuleError(code="CAT_SPEND", message="Category spend exceeded", context={"max": cat_rule.max_spend})]
    return []


def check_category_b_balance_constraint(rules: AuctionRules, team: Team) -> List[RuleError]:
    cond = rules.conditional.get("category_b_balance")
    if not cond:
        return []
    stats = team_stats_from_relationships(team)
    remaining_balance = rules.purse_total - stats["purse_spent"]
    if stats["total_players"] >= cond["threshold_players"]:
        if remaining_balance < cond["min_balance_if_threshold_met"]:
            return [
                RuleError(
                    code="B_BALANCE",
                    message="Remaining balance below required threshold after category B",
                    context={"needed": cond["min_balance_if_threshold_met"]},
                )
            ]
    else:
        if cond.get("use_min_remaining_budget_if_under"):
            slots_remaining = rules.min_squad - stats["total_players"]
            min_base = min(cat.base_price for cat in rules.categories.values())
            min_needed = max(0, slots_remaining * min_base)
            if remaining_balance < min_needed:
                return [
                    RuleError(
                        code="B_BALANCE",
                        message="Not enough balance to complete minimum squad at base prices",
                        context={"needed": min_needed},
                    )
                ]
    return []


def team_stats_from_relationships(team: Team) -> dict:
    total_spend = sum(p.price for p in team.purchases)
    spend_by_cat: Dict[str, int] = {}
    count_by_cat: Dict[str, int] = {}
    for purchase in team.purchases:
        spend_by_cat[purchase.category.value] = spend_by_cat.get(purchase.category.value, 0) + purchase.price
        count_by_cat[purchase.category.value] = count_by_cat.get(purchase.category.value, 0) + 1
    return {
        "purse_spent": total_spend,
        "spend_by_category": spend_by_cat,
        "count_by_category": count_by_cat,
        "total_players": len(team.purchases),
    }


def compute_required_min_remaining_purse(team: Team, available_players: Sequence[Player], rules: AuctionRules, min_squad_size: int = 15) -> int:
    """
    Greedy lower-bound estimator for minimum purse needed to finish squad while meeting quotas.
    Steps:
      1) Satisfy unmet category quotas with cheapest available players in that category.
      2) Fill remaining slots with cheapest available players overall.
    Only considers players with status AVAILABLE or UNSOLD (eligible for re-auction).
    """
    stats = team_stats_from_relationships(team)
    remaining_slots = max(0, min_squad_size - stats["total_players"])
    if remaining_slots == 0:
        return 0

    pool = [p for p in available_players if p.status in (PlayerStatus.AVAILABLE, PlayerStatus.UNSOLD)]
    # Greedy for quotas
    required_cost = 0
    chosen_ids = set()

    for cat_code, cat_rule in rules.categories.items():
        current = stats["count_by_category"].get(cat_code, 0)
        needed = max(0, cat_rule.min_quota - current)
        if needed == 0:
            continue
        cat_pool = sorted([p for p in pool if p.category.value == cat_code], key=lambda p: p.base_price)
        if len(cat_pool) < needed:
            # Not enough players to meet quota; best effort: take all and signal very high remaining.
            raise ValueError(f"Not enough players available in category {cat_code} to meet quota")
        for p in cat_pool[:needed]:
            required_cost += p.base_price
            chosen_ids.add(p.id)
            remaining_slots -= 1

    if remaining_slots > 0:
        remaining_pool = sorted([p for p in pool if p.id not in chosen_ids], key=lambda p: p.base_price)
        for p in remaining_pool[:remaining_slots]:
            required_cost += p.base_price
            chosen_ids.add(p.id)
            remaining_slots -= 1

    # If we still have slots, there were insufficient players; treat as impossible.
    if remaining_slots > 0:
        raise ValueError("Not enough players available to fill minimum squad")

    return required_cost
