"""统一组合预测 — 支持双色球和大乐透"""

from typing import Dict, List, Tuple

from config import get_game_config
from predictor.statistical import (
    hot_number_strategy,
    cold_number_strategy,
    weighted_strategy,
    pattern_aware_strategy,
)


def predict(records: List[Dict], count: int = 5, game='ssq') -> List[Dict]:
    predictions = []

    strategies = [
        ("🔥 热号优先", hot_number_strategy),
        ("❄️ 冷号回补", cold_number_strategy),
        ("⚖️ 综合加权", weighted_strategy),
        ("📐 形态感知", pattern_aware_strategy),
    ]

    for name, strategy_fn in strategies:
        results = strategy_fn(records, count=1, game=game)
        for main, sub in results:
            predictions.append({"main": main, "sub": sub, "strategy": name})

    seen = set()
    unique = []
    for p in predictions:
        key = (tuple(p["main"]), tuple(p["sub"]))
        if key not in seen:
            seen.add(key)
            unique.append(p)
        if len(unique) >= count:
            break

    if len(unique) < count:
        extra = weighted_strategy(records, count=count - len(unique), game=game)
        for main, sub in extra:
            key = (tuple(main), tuple(sub))
            if key not in seen:
                seen.add(key)
                unique.append({"main": main, "sub": sub, "strategy": "⚖️ 综合加权（补）"})

    return unique[:count]


def format_prediction(predictions: List[Dict], next_draw_num: str,
                      total_periods: int = 0, game='ssq') -> str:
    cfg = get_game_config(game)
    name = cfg['name']
    mc = cfg['main_count']
    lines = []
    lines.append("=" * 60)
    lines.append(f"  🎯 {name} {next_draw_num} 期预测")
    if total_periods:
        lines.append(f"  基于 {total_periods} 期历史数据")
    lines.append("=" * 60)

    for i, p in enumerate(predictions, 1):
        main_str = " ".join(f"{r:02d}" for r in p["main"])
        sub_str = " ".join(f"{b:02d}" for b in p["sub"])
        lines.append(f"\n  #{i}  {main_str}  +  {sub_str}")
        lines.append(f"     策略: {p['strategy']}")
        odds = sum(1 for r in p["main"] if r % 2 == 1)
        bigs = sum(1 for r in p["main"] if r >= cfg['big_threshold'])
        s = sum(p["main"])
        lines.append(f"     形态: {odds}奇{mc-odds}偶 {bigs}大{mc-bigs}小 和值{s}")

    lines.append("\n" + "-" * 60)
    lines.append("⚠️ 声明：彩票开奖为独立随机事件，预测仅供参考，不构成投注建议。")
    lines.append("-" * 60)
    return "\n".join(lines)
