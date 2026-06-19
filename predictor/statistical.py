"""统一统计预测 — 支持双色球和大乐透"""

import random
from collections import Counter
from typing import Dict, List, Optional, Tuple

from config import get_game_config


def _main_freq_weights(records: List[Dict], window: Optional[int] = None, game='ssq') -> Dict[int, float]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    pool = records[:window] if window else records
    freq = Counter()
    for rec in pool:
        for i in range(1, mc + 1):
            freq[rec[f"main_{i}"]] += 1
    total = max(sum(freq.values()), 1)
    return {n: freq.get(n, 0) / total for n in cfg['main_range']}


def _sub_freq_weights(records: List[Dict], window: Optional[int] = None, game='ssq') -> Dict[int, float]:
    cfg = get_game_config(game)
    sc = cfg['sub_count']
    pool = records[:window] if window else records
    freq = Counter()
    for rec in pool:
        for i in range(1, sc + 1):
            freq[rec.get(f"sub_{i}", 0)] += 1
    total = max(sum(freq.values()), 1)
    return {n: freq.get(n, 0) / total for n in cfg['sub_range']}


def _main_miss_weights(records: List[Dict], game='ssq') -> Dict[int, float]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    miss = {n: 0 for n in cfg['main_range']}
    for rec in records:
        for i in range(1, mc + 1):
            miss[rec[f"main_{i}"]] = 0
        for n in cfg['main_range']:
            miss[n] += 1
    total = sum(miss.values())
    if total == 0:
        return {n: 1.0 / (len(cfg['main_range']) - 1) for n in cfg['main_range']}
    return {n: m / total for n, m in miss.items()}


def _sub_miss_weights(records: List[Dict], game='ssq') -> Dict[int, float]:
    cfg = get_game_config(game)
    sc = cfg['sub_count']
    miss = {n: 0 for n in cfg['sub_range']}
    for rec in records:
        for i in range(1, sc + 1):
            miss[rec.get(f"sub_{i}", 0)] = 0
        for n in cfg['sub_range']:
            miss[n] += 1
    total = sum(miss.values())
    if total == 0:
        return {n: 1.0 / (len(cfg['sub_range']) - 1) for n in cfg['sub_range']}
    return {n: m / total for n, m in miss.items()}


def _ensure_main(candidates: List[int], game='ssq') -> List[int]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    mr = cfg['main_range']
    seen = set()
    valid = []
    for n in candidates:
        if mr.start <= n < mr.stop and n not in seen:
            seen.add(n)
            valid.append(n)
        if len(valid) == mc:
            break
    if len(valid) < mc:
        remaining = [n for n in mr if n not in seen]
        random.shuffle(remaining)
        valid.extend(remaining[:mc - len(valid)])
    return sorted(valid[:mc])


def _ensure_sub(candidates: List[int], game='ssq') -> List[int]:
    cfg = get_game_config(game)
    sc = cfg['sub_count']
    sr = cfg['sub_range']
    seen = set()
    valid = []
    for n in candidates:
        if sr.start <= n < sr.stop and n not in seen:
            seen.add(n)
            valid.append(n)
        if len(valid) == sc:
            break
    if len(valid) < sc:
        remaining = [n for n in sr if n not in seen]
        random.shuffle(remaining)
        valid.extend(remaining[:sc - len(valid)])
    return sorted(valid[:sc])


def hot_number_strategy(records: List[Dict], count: int = 1, game='ssq') -> List[Tuple[List[int], List[int]]]:
    cfg = get_game_config(game)
    sn = cfg['statistical']
    main_w = _main_freq_weights(records, window=50, game=game)
    sub_w = _sub_freq_weights(records, window=50, game=game)

    results = []
    for _ in range(count):
        top_main = sorted(main_w.items(), key=lambda x: x[1], reverse=True)[:sn['hot_top_n']]
        main = _ensure_main([n for n, _ in top_main], game)

        top_sub = sorted(sub_w.items(), key=lambda x: x[1], reverse=True)[:5]
        sub = _ensure_sub([n for n, _ in top_sub], game)
        results.append((main, sub))
    return results


def cold_number_strategy(records: List[Dict], count: int = 1, game='ssq') -> List[Tuple[List[int], List[int]]]:
    cfg = get_game_config(game)
    sn = cfg['statistical']
    main_w = _main_miss_weights(records, game=game)
    sub_w = _sub_miss_weights(records, game=game)

    results = []
    for _ in range(count):
        top_miss = sorted(main_w.items(), key=lambda x: x[1], reverse=True)[:sn['cold_top_n']]
        main = _ensure_main([n for n, _ in top_miss], game)

        top_sub = sorted(sub_w.items(), key=lambda x: x[1], reverse=True)[:5]
        sub = _ensure_sub([n for n, _ in top_sub], game)
        results.append((main, sub))
    return results


def weighted_strategy(records: List[Dict], count: int = 2, game='ssq') -> List[Tuple[List[int], List[int]]]:
    cfg = get_game_config(game)
    sn = cfg['statistical']
    recent_w = _main_freq_weights(records, window=50, game=game)
    miss_w = _main_miss_weights(records, game=game)

    combined = {n: 0.6 * recent_w.get(n, 0) + 0.4 * miss_w.get(n, 0) for n in cfg['main_range']}

    sub_recent = _sub_freq_weights(records, window=50, game=game)
    sub_miss_w = _sub_miss_weights(records, game=game)
    sub_combined = {n: 0.6 * sub_recent.get(n, 0) + 0.4 * sub_miss_w.get(n, 0) for n in cfg['sub_range']}

    results = []
    for _ in range(count):
        top = sorted(combined.items(), key=lambda x: x[1], reverse=True)[:sn['weighted_top_n']]
        main = _ensure_main([n for n, _ in top], game)

        top_sub = sorted(sub_combined.items(), key=lambda x: x[1], reverse=True)[:5]
        sub = _ensure_sub([n for n, _ in top_sub], game)
        results.append((main, sub))
    return results


def pattern_aware_strategy(records: List[Dict], count: int = 1, game='ssq') -> List[Tuple[List[int], List[int]]]:
    cfg = get_game_config(game)
    sn = cfg['statistical']
    recent_w = _main_freq_weights(records, window=50, game=game)
    miss_w = _main_miss_weights(records, game=game)
    combined = {n: 0.5 * recent_w.get(n, 0) + 0.5 * miss_w.get(n, 0) for n in cfg['main_range']}

    results = []
    attempts = 0
    while len(results) < count and attempts < 200:
        attempts += 1
        top = sorted(combined.items(), key=lambda x: x[1], reverse=True)[:sn['pattern_top_n']]
        main = _ensure_main([n for n, _ in top], game)

        odds = sum(1 for r in main if r % 2 == 1)
        bigs = sum(1 for r in main if r >= cfg['big_threshold'])
        s = sum(main)

        if odds not in sn['pattern_odds_range']:
            continue
        if bigs not in sn['pattern_bigs_range']:
            continue
        if not (sn['pattern_sum_range'][0] <= s <= sn['pattern_sum_range'][1]):
            continue

        sub_w = _sub_freq_weights(records, window=50, game=game)
        top_sub = sorted(sub_w.items(), key=lambda x: x[1], reverse=True)[:5]
        sub = _ensure_sub([n for n, _ in top_sub], game)
        results.append((main, sub))

    while len(results) < count:
        results.extend(weighted_strategy(records, count - len(results), game=game))

    return results
