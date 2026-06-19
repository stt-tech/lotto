"""统一形态分析 — 支持双色球和大乐透"""

from collections import Counter
from typing import Dict, List, Tuple

from config import get_game_config


def odd_even_ratio(records: List[Dict], game='ssq') -> Dict[str, int]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    ratio_counts = Counter()
    for rec in records:
        odds = sum(1 for i in range(1, mc + 1) if rec[f"main_{i}"] % 2 == 1)
        ratio_counts[odds] += 1
    return dict(sorted(ratio_counts.items()))


def big_small_ratio(records: List[Dict], game='ssq') -> Dict[str, int]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    bt = cfg['big_threshold']
    ratio_counts = Counter()
    for rec in records:
        bigs = sum(1 for i in range(1, mc + 1) if rec[f"main_{i}"] >= bt)
        ratio_counts[bigs] += 1
    return dict(sorted(ratio_counts.items()))


def sum_values(records: List[Dict], game='ssq') -> List[Tuple[str, int]]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    sums = []
    for rec in records:
        s = sum(rec[f"main_{i}"] for i in range(1, mc + 1))
        sums.append((rec["draw_num"], s))
    return sums


def sum_stats(records: List[Dict], game='ssq') -> Dict:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    vals = [sum(rec[f"main_{i}"] for i in range(1, mc + 1)) for rec in records]
    return {
        "min": min(vals),
        "max": max(vals),
        "avg": round(sum(vals) / len(vals), 1),
        "most_common": Counter(vals).most_common(5),
    }


def consecutive_count(records: List[Dict], game='ssq') -> Dict[int, int]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    counts = Counter()
    for rec in records:
        nums = sorted([rec[f"main_{i}"] for i in range(1, mc + 1)])
        consec_groups = 0
        i = 0
        while i < mc - 1:
            if nums[i + 1] - nums[i] == 1:
                consec_groups += 1
                i += 2
            else:
                i += 1
        counts[consec_groups] += 1
    return dict(sorted(counts.items()))


def zone_distribution(records: List[Dict], game='ssq') -> Dict[str, Dict[int, int]]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    zones = {"small": {}, "medium": {}, "large": {}}
    for zone_name, (start, end) in cfg['zones'].items():
        counts = Counter()
        for rec in records:
            cnt = sum(1 for i in range(1, mc + 1) if start <= rec[f"main_{i}"] <= end)
            counts[cnt] += 1
        zones[zone_name] = dict(sorted(counts.items()))
    return zones


def span(records: List[Dict], game='ssq') -> Dict:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    vals = []
    for rec in records:
        nums = [rec[f"main_{i}"] for i in range(1, mc + 1)]
        vals.append(max(nums) - min(nums))
    return {
        "min": min(vals),
        "max": max(vals),
        "avg": round(sum(vals) / len(vals), 1),
        "most_common": Counter(vals).most_common(5),
    }


def ac_value(balls: List[int]) -> int:
    n = len(balls)
    diffs = set()
    for i in range(n):
        for j in range(i + 1, n):
            diffs.add(abs(balls[i] - balls[j]))
    return len(diffs) - (n - 1)


def ac_values(records: List[Dict], game='ssq') -> Dict:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    vals = []
    for rec in records:
        nums = [rec[f"main_{i}"] for i in range(1, mc + 1)]
        vals.append(ac_value(nums))
    return {
        "min": min(vals),
        "max": max(vals),
        "avg": round(sum(vals) / len(vals), 1),
        "most_common": Counter(vals).most_common(5),
    }


def sub_odd_even(records: List[Dict], game='ssq') -> Dict[str, int]:
    cfg = get_game_config(game)
    sc = cfg['sub_count']
    odds = sum(1 for rec in records for i in range(1, sc + 1) if rec.get(f"sub_{i}") and rec[f"sub_{i}"] % 2 == 1)
    total = len(records) * sc
    evens = total - odds
    return {"odd": odds, "even": evens}


def sub_big_small(records: List[Dict], game='ssq') -> Dict[str, int]:
    cfg = get_game_config(game)
    sc = cfg['sub_count']
    sr = cfg['sub_range']
    mid = (sr.stop - sr.start) // 2 + sr.start  # 取中位数
    bigs = sum(1 for rec in records for i in range(1, sc + 1) if rec.get(f"sub_{i}") and rec[f"sub_{i}"] >= mid)
    total = len(records) * sc
    smalls = total - bigs
    return {"big": bigs, "small": smalls}


def generate_pattern_report(records: List[Dict], game='ssq') -> Dict:
    return {
        "odd_even": odd_even_ratio(records, game),
        "big_small": big_small_ratio(records, game),
        "sum_stats": sum_stats(records, game),
        "consecutive": consecutive_count(records, game),
        "zone_distribution": zone_distribution(records, game),
        "span": span(records, game),
        "ac": ac_values(records, game),
        "sub_odd_even": sub_odd_even(records, game),
        "sub_big_small": sub_big_small(records, game),
    }
