"""统一回测系统 — 支持双色球和大乐透"""

import math
import random
from typing import Dict, List, Optional, Tuple

from config import get_game_config
from db.schema import get_connection
from db import repository as repo
from predictor.operator_model import calculate_opi
from analyzer.popularity_reverse import estimate_main_hot_scores


def random_baseline(top_n: int = 100, game='ssq') -> float:
    cfg = get_game_config(game)
    return top_n / cfg['total_combinations']


def _build_candidate_pool(records_snapshot: List[Dict],
                          top_n: int = 100,
                          hot_main: Optional[List[int]] = None,
                          miss_data: Optional[Dict[int, int]] = None,
                          game='ssq') -> List[Dict]:
    cfg = get_game_config(game)
    main_scores = estimate_main_hot_scores(records_snapshot, window=200, game=game)

    values = list(main_scores.values())
    avg = sum(values) / len(values)
    cold_pool = [n for n, s in main_scores.items() if s < avg * 0.9]
    normal_pool = [n for n, s in main_scores.items() if avg * 0.9 <= s <= avg * 1.1]

    if len(cold_pool) < cfg['main_count']:
        cold_pool = list(set(cold_pool) | set(normal_pool))

    candidates = []
    seen = set()
    attempts = 0
    target = top_n * 20

    while len(candidates) < target and attempts < 10000:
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

    scored = []
    for main, sub in candidates:
        opi = calculate_opi(main, sub, hot_main, miss_data, game)
        scored.append({"main": main, "sub": sub, **opi})

    scored.sort(key=lambda x: x["opi"], reverse=True)
    return scored[:top_n]


def is_match(actual: Dict, candidate: Dict, game='ssq') -> bool:
    cfg = get_game_config(game)
    mc, sc = cfg['main_count'], cfg['sub_count']
    actual_main = {actual[f"main_{i}"] for i in range(1, mc + 1)}
    actual_sub = {actual.get(f"sub_{i}") for i in range(1, sc + 1)}
    return actual_main == set(candidate["main"]) and actual_sub == set(candidate["sub"])


def single_draw_backtest(all_records: List[Dict], draw_idx: int,
                         top_n: int = 100, game='ssq') -> Dict:
    cfg = get_game_config(game)

    past = all_records[draw_idx + 1:] if draw_idx + 1 < len(all_records) else all_records
    if len(past) < 50:
        return {"hit": False, "opi": 0, "rank": -1, "skipped": True}

    actual = all_records[draw_idx]

    hot_main = [r for r, _ in sorted(
        estimate_main_hot_scores(past, window=50, game=game).items(),
        key=lambda x: x[1], reverse=True)[:5]]

    miss_data = {}
    for i in range(1, cfg['main_count'] + 1):
        for n in cfg['main_range']:
            miss = 0
            for rec in past:
                if rec[f"main_{i}"] == n:
                    miss = 0
                else:
                    miss += 1
            miss_data[n] = miss_data.get(n, 0) + miss
    for n in cfg['main_range']:
        miss_data[n] = miss_data.get(n, 0) // cfg['main_count']

    candidates = _build_candidate_pool(past, top_n, hot_main, miss_data, game)

    for rank, c in enumerate(candidates):
        if is_match(actual, c, game):
            return {
                "hit": True,
                "opi": c["opi"],
                "rank": rank + 1,
                "draw_num": actual["draw_num"],
                "skipped": False,
            }

    actual_main = [actual[f"main_{i}"] for i in range(1, cfg['main_count'] + 1)]
    actual_sub = [actual.get(f"sub_{i}") for i in range(1, cfg['sub_count'] + 1)]
    actual_opi = calculate_opi(actual_main, actual_sub, hot_main, miss_data, game)

    return {
        "hit": False,
        "opi": actual_opi["opi"],
        "rank": -1,
        "draw_num": actual["draw_num"],
        "skipped": False,
    }


def full_backtest(records: List[Dict], top_n: int = 100,
                  sample_size: int = 500, game='ssq') -> Dict:
    cfg = get_game_config(game)
    test_set = records[:min(sample_size, len(records))]

    hits = 0
    total = 0
    opi_of_actual = []

    for idx in range(len(test_set)):
        result = single_draw_backtest(records, idx, top_n, game)
        if result.get("skipped"):
            continue
        total += 1
        if result["hit"]:
            hits += 1
        opi_of_actual.append(result["opi"])

    baseline = random_baseline(top_n, game)
    hit_rate = hits / total if total > 0 else 0
    avg_opi = sum(opi_of_actual) / len(opi_of_actual) if opi_of_actual else 0

    expected = total * baseline
    z_score = (hits - expected) / math.sqrt(total * baseline * (1 - baseline)) if expected > 0 else 0

    return {
        "tested_periods": total,
        "hits": hits,
        "hit_rate": round(hit_rate, 6),
        "random_baseline": round(baseline, 8),
        "improvement": round(hit_rate / baseline, 2) if baseline > 0 else 0,
        "z_score": round(z_score, 2),
        "avg_actual_opi": round(avg_opi, 1),
        "top_n": top_n,
    }


def accuracy_report(results: Dict, game='ssq') -> str:
    cfg = get_game_config(game)
    name = cfg['name']
    lines = []
    lines.append("=" * 60)
    lines.append(f"  📊 运营方假设回测报告（{name}）")
    lines.append("=" * 60)
    lines.append(f"")
    lines.append(f"  配置: top_n={results['top_n']}, 测试期数={results['tested_periods']}")
    lines.append(f"")
    lines.append(f"  🎯 命中结果")
    lines.append(f"    命中次数: {results['hits']} / {results['tested_periods']}")
    lines.append(f"    命中率:   {results['hit_rate']:.6%}")
    lines.append(f"    随机基准: {results['random_baseline']:.6%}")
    lines.append(f"    提升倍数: {results['improvement']}x")
    lines.append(f"")
    lines.append(f"  📈 显著性检验")
    lines.append(f"    Z-score: {results['z_score']}")
    z = results['z_score']
    if z > 3:
        lines.append(f"    结论: ✅ 高度显著（远高于随机水平）")
    elif z > 2:
        lines.append(f"    结论: ✅ 显著")
    elif z > 1:
        lines.append(f"    结论: ⚠️ 边缘显著")
    else:
        lines.append(f"    结论: ❌ 不显著（假设可能不成立）")
    lines.append(f"")
    lines.append(f"  实际号码平均 OPI: {results['avg_actual_opi']}")
    lines.append(f"  (OPI 范围 0-100，越高越像运营方会选的号)")
    lines.append(f"")
    lines.append("=" * 60)
    return "\n".join(lines)
