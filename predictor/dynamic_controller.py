"""统一动态概率控制器 — 与具体彩票游戏无关"""

from typing import Dict, List, Optional, Tuple

POOL_HIGH = 1_000_000_000
POOL_MEDIUM = 300_000_000
SINCE_LAST_HIGH = 20
SINCE_LAST_LOW = 5


def assess_state(pool: Optional[int], weeks_since_last_win: int,
                 sales_trend: str, is_holiday_season: bool = False) -> Dict:
    pool_ok = pool is not None and pool >= POOL_HIGH
    pool_low = pool is not None and pool < POOL_MEDIUM
    long_no_win = weeks_since_last_win >= SINCE_LAST_HIGH
    recent_win = weeks_since_last_win <= SINCE_LAST_LOW
    sales_down = sales_trend == "down"

    if pool_ok and long_no_win:
        if is_holiday_season:
            return {
                "state": "🌺 派奖期（节假日）",
                "description": "节假日+大池+久未出奖 → 最佳出奖时机",
                "opi_target": "中段",
                "expected_winners": 2,
                "urgency": 0.95,
            }
        return {
            "state": "🟢 派奖期",
            "description": f"奖池充足(¥{pool/1e8:.1f}亿)且{SINCE_LAST_HIGH}+期未出奖 → 该造头条了",
            "opi_target": "中段",
            "expected_winners": 1,
            "urgency": 0.85,
        }

    if sales_down and not recent_win:
        return {
            "state": "🟡 维稳期（刺激）",
            "description": "销量下滑，需要小奖刺激市场",
            "opi_target": "中高段",
            "expected_winners": 1,
            "urgency": 0.70,
        }

    if pool_low or recent_win:
        return {
            "state": "🔴 累积期",
            "description": f"{'奖池偏低需累积' if pool_low else '近期刚出过奖，再累积几期'}",
            "opi_target": "最高段",
            "expected_winners": 0,
            "urgency": 0.30,
        }

    return {
        "state": "🟡 维稳期",
        "description": "各项指标正常，维持现状",
        "opi_target": "高段",
        "expected_winners": 0,
        "urgency": 0.50,
    }


def select_opi_range(state_info: Dict) -> Tuple[float, float]:
    target = state_info.get("opi_target", "高段")
    ranges = {
        "中段": (60, 80),
        "中高段": (75, 88),
        "高段": (80, 95),
        "最高段": (90, 100),
    }
    return ranges.get(target, (80, 95))


def decide_winner_count(state_info: Dict) -> int:
    return state_info.get("expected_winners", 0)


def get_current_stats(records: List[Dict]) -> Dict:
    if not records:
        return {}
    latest = records[0]
    pool = latest.get("pool")

    periods_since = 0
    for rec in records:
        if (rec.get("first_prize_count") or 0) > 0:
            break
        periods_since += 1

    sales = [r.get("sales") or 0 for r in records[:10] if r.get("sales")]
    if len(sales) >= 2:
        half = len(sales) // 2
        recent_avg = sum(sales[:half]) / half
        older_avg = sum(sales[half:]) / half
        if recent_avg > older_avg * 1.05:
            trend = "up"
        elif recent_avg < older_avg * 0.95:
            trend = "down"
        else:
            trend = "flat"
    else:
        trend = "flat"

    return {
        "pool": pool,
        "periods_since_last_win": periods_since,
        "sales_trend": trend,
        "latest_draw": latest["draw_num"],
        "latest_date": latest["draw_date"],
        "total_periods": len(records),
    }


def full_decision(records: List[Dict], is_holiday: bool = False) -> Dict:
    stats = get_current_stats(records)
    state = assess_state(
        pool=stats.get("pool"),
        weeks_since_last_win=stats.get("periods_since_last_win", 0),
        sales_trend=stats.get("sales_trend", "flat"),
        is_holiday_season=is_holiday,
    )
    opi_range = select_opi_range(state)
    winners = decide_winner_count(state)

    return {
        "stats": stats,
        "state": state,
        "opi_range": opi_range,
        "expected_winners": winners,
    }
