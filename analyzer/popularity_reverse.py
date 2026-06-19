"""统一号码热度反推 — 支持双色球和大乐透"""

import math
from collections import defaultdict
from typing import Dict, List

from config import get_game_config


def estimate_main_hot_scores(records: List[Dict], window: int = None, game='ssq') -> Dict[int, float]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    pool = records[:window] if window else records

    weight_sum = 0.0
    weighted = defaultdict(float)

    for rec in pool:
        prize = rec.get("first_prize_count") or 0
        w = math.log(prize + 1)
        weight_sum += w
        for i in range(1, mc + 1):
            weighted[rec[f"main_{i}"]] += w

    if weight_sum == 0:
        return {n: 0.5 for n in cfg['main_range']}

    return {n: weighted[n] / weight_sum for n in cfg['main_range']}


def estimate_sub_hot_scores(records: List[Dict], window: int = None, game='ssq') -> Dict[int, float]:
    cfg = get_game_config(game)
    sc = cfg['sub_count']
    pool = records[:window] if window else records

    weight_sum = 0.0
    weighted = defaultdict(float)

    for rec in pool:
        prize = rec.get("first_prize_count") or 0
        w = math.log(prize + 1)
        weight_sum += w
        for i in range(1, sc + 1):
            weighted[rec.get(f"sub_{i}", 0)] += w

    if weight_sum == 0:
        return {n: 0.5 for n in cfg['sub_range']}

    return {n: weighted[n] / weight_sum for n in cfg['sub_range']}


def classify_by_hotness(scores: Dict[int, float]) -> Dict[str, list]:
    values = list(scores.values())
    avg = sum(values) / len(values)

    result = {"hot": [], "normal": [], "cold": []}
    for num, score in scores.items():
        if score > avg * 1.1:
            result["hot"].append(num)
        elif score < avg * 0.9:
            result["cold"].append(num)
        else:
            result["normal"].append(num)
    return result


def estimate_combo_coldness(main: List[int], sub: List[int],
                            main_scores: Dict[int, float],
                            sub_scores: Dict[int, float]) -> float:
    if not main:
        return 0.0
    m_score = sum(main_scores.get(r, 0.5) for r in main) / len(main)
    s_score = sum(sub_scores.get(r, 0.5) for r in sub) / len(sub) if sub else 0.5
    coldness = 1 - (m_score * 0.8 + s_score * 0.2)
    return max(0.0, min(1.0, coldness))


def hot_combination_templates(records: List[Dict], game='ssq') -> List[dict]:
    from collections import Counter
    cfg = get_game_config(game)
    mc = cfg['main_count']

    high_prize = [r for r in records if (r.get("first_prize_count") or 0) >= 20]
    pair_counter = Counter()
    for rec in high_prize:
        nums = [rec[f"main_{i}"] for i in range(1, mc + 1)]
        for i in range(len(nums)):
            for j in range(i + 1, len(nums)):
                pair = (min(nums[i], nums[j]), max(nums[i], nums[j]))
                pair_counter[pair] += 1

    return [{"pair": p, "count": c} for p, c in pair_counter.most_common(20)]
