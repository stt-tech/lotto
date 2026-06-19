"""统一运营方偏误评分模型 (OPI) — 支持双色球和大乐透"""

from typing import Dict, List, Optional, Tuple

from config import get_game_config

ALPHA = 0.34
BETA = 0.33
GAMMA = 0.33


def aesthetic_score(main: List[int], game='ssq') -> float:
    """审美冷门度评分 (0-100)"""
    cfg = get_game_config(game)
    mc = cfg['main_count']
    score = 100.0

    # 连号惩罚
    consec_groups = 0
    i = 0
    while i < mc - 1:
        if main[i + 1] - main[i] == 1:
            consec_groups += 1
            i += 2
        else:
            i += 1
    score -= consec_groups * 15

    # 等差数列惩罚
    if len(main) >= 3:
        diffs = [main[i + 1] - main[i] for i in range(len(main) - 1)]
        if max(diffs) - min(diffs) <= 1:
            score -= 20
        elif max(diffs) - min(diffs) <= 2:
            score -= 10

    # 全奇/全偶惩罚
    odds = sum(1 for r in main if r % 2 == 1)
    if odds == 0 or odds == mc:
        score -= 10

    # 对称分布惩罚
    if len(main) >= 4:
        outer = main[0] + main[-1]
        inner = main[1] + main[-2]
        if abs(outer - inner) <= 2:
            score -= 5

    return max(0.0, score)


def birthday_score(main: List[int], game='ssq') -> float:
    """生日回避度评分 (0-100)"""
    cfg = get_game_config(game)
    score = 100.0

    # 月份号惩罚
    month_nums = sum(1 for r in main if 1 <= r <= 12)
    score -= month_nums * 15

    # 1-31 密集惩罚
    birthday_nums = sum(1 for r in main if 1 <= r <= 31)
    if birthday_nums >= 4:
        score -= 15
    elif birthday_nums == 3:
        score -= 5

    # 1号惩罚
    if 1 in main:
        score -= 10

    # 加分号
    opi = cfg['opi']
    big_nums = sum(1 for r in main if r in opi['big_bonus_range'])
    score += big_nums * opi['big_bonus_score']

    return max(0.0, min(100.0, score))


def psychology_score(main: List[int],
                     hot_main: Optional[List[int]] = None,
                     miss_data: Optional[Dict[int, int]] = None,
                     game='ssq') -> float:
    """心理冷门度评分 (0-100)"""
    cfg = get_game_config(game)
    opi = cfg['opi']
    score = 100.0

    # 吉利号惩罚
    lucky = sum(1 for r in main if r in opi['lucky_numbers'])
    score -= lucky * 10

    # 好记组合惩罚
    if len(main) >= 3:
        is_sequential = all(main[i] + 1 == main[i + 1] for i in range(len(main) - 1))
        if is_sequential:
            score -= 15
    repeated_tails = sum(1 for r in main if r % 11 == 0 and r > 0)
    if repeated_tails >= 2:
        score -= 10

    # 热号延续惩罚
    if hot_main:
        hot_overlap = sum(1 for r in main if r in hot_main)
        score -= hot_overlap * 5

    # 高遗漏加分
    if miss_data:
        high_miss = sum(1 for r in main if miss_data.get(r, 0) >= 15)
        score += high_miss * 8

    return max(0.0, min(100.0, score))


# ═══════════════════════════
# 副区评分
# ═══════════════════════════

def sub_aesthetic_score(sub: List[int], game='ssq') -> float:
    cfg = get_game_config(game)
    sc = cfg['sub_count']
    if sc < 2:
        return 100.0  # SSQ无副区审美评分

    score = 100.0
    if len(sub) >= 2 and abs(sub[0] - sub[1]) == 1:
        score -= 15

    both_odd = all(s % 2 == 1 for s in sub)
    both_even = all(s % 2 == 0 for s in sub)
    if both_odd or both_even:
        score -= 10

    return max(0.0, score)


def sub_birthday_score(sub: List[int], game='ssq') -> float:
    if 1 in sub:
        return max(0.0, 100.0 - 10)
    return 100.0


def sub_psychology_score(sub: List[int], game='ssq') -> float:
    cfg = get_game_config(game)
    opi = cfg['opi']
    score = 100.0
    lucky = sum(1 for r in sub if r in opi['lucky_numbers'])
    score -= lucky * 10
    return max(0.0, score)


def calculate_opi(main: List[int], sub: List[int] = None,
                  hot_main: Optional[List[int]] = None,
                  miss_data: Optional[Dict[int, int]] = None,
                  game='ssq') -> Dict:
    """计算一组号码的综合 OPI"""
    a = aesthetic_score(main, game)
    b = birthday_score(main, game)
    c = psychology_score(main, hot_main, miss_data, game)

    # 副区修正
    if sub:
        sa = sub_aesthetic_score(sub, game)
        sb = sub_birthday_score(sub, game)
        sc = sub_psychology_score(sub, game)
        back_factor = (sa + sb + sc) / 300.0
    else:
        back_factor = 1.0

    front_opi = ALPHA * a + BETA * b + GAMMA * c
    opi = front_opi * (0.85 + 0.15 * back_factor)

    parts = []
    if a >= 80:
        parts.append(f"审美+{a:.0f}")
    if b >= 80:
        parts.append(f"生日+{b:.0f}")
    if c >= 80:
        parts.append(f"心理+{c:.0f}")
    if back_factor > 0.9 and sub:
        parts.append("副区优")

    return {
        "opi": round(opi, 1),
        "aesthetic": round(a, 1),
        "birthday": round(b, 1),
        "psychology": round(c, 1),
        "breakdown": " ".join(parts) if parts else "无突出维度",
    }


def rank_combinations(candidates: List[Tuple[List[int], List[int]]],
                      hot_main: Optional[List[int]] = None,
                      miss_data: Optional[Dict[int, int]] = None,
                      game='ssq') -> List[Dict]:
    scored = []
    for main, sub in candidates:
        opi_result = calculate_opi(main, sub, hot_main, miss_data, game)
        scored.append({"main": main, "sub": sub, **opi_result})
    scored.sort(key=lambda x: x["opi"], reverse=True)
    return scored


def generate_candidates(count: int = 10,
                        hot_main: Optional[List[int]] = None,
                        miss_data: Optional[Dict[int, int]] = None,
                        game='ssq') -> List[Dict]:
    from analyzer.popularity_reverse import estimate_main_hot_scores, classify_by_hotness
    from db.repository import get_all_results
    from db.schema import get_connection
    import random

    conn = get_connection(game)
    rows = get_all_results(conn)
    conn.close()
    records = [dict(r) for r in rows]
    records.reverse()

    cfg = get_game_config(game)
    main_scores = estimate_main_hot_scores(records, window=200, game=game)
    classified = classify_by_hotness(main_scores)
    cold_pool = classified["cold"]
    if len(cold_pool) < cfg['main_count']:
        cold_pool = list(set(cold_pool) | set(classified["normal"]))

    candidates = []
    seen = set()
    attempts = 0
    while len(candidates) < count * 20 and attempts < 10000:
        attempts += 1
        if random.random() < 0.7 and len(cold_pool) >= cfg['main_count']:
            pool = cold_pool
        else:
            pool = list(cfg['main_range'])

        main = tuple(sorted(random.sample(pool, cfg['main_count'])))
        sub = tuple(sorted(random.sample(list(cfg['sub_range']), cfg['sub_count'])))
        key = (main, sub)
        if key not in seen:
            seen.add(key)
            candidates.append((list(main), list(sub)))

    return rank_combinations(candidates, hot_main, miss_data, game)[:count]
