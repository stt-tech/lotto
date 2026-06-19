"""统一走势分析 — 支持双色球和大乐透"""

from typing import Dict, List, Tuple

from config import get_game_config


def main_trend_data(records: List[Dict], window: int = 30, game='ssq') -> Dict:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    recent = records[:window]
    recent.reverse()
    trend = {}
    for pos in range(1, mc + 1):
        trend[f"pos_{pos}"] = [
            {"draw_num": rec["draw_num"], "value": rec[f"main_{pos}"]}
            for rec in recent
        ]
    return trend


def sub_trend_data(records: List[Dict], window: int = 50, game='ssq') -> Dict:
    cfg = get_game_config(game)
    sc = cfg['sub_count']
    recent = records[:window]
    recent.reverse()
    return {
        f"sub_{i}": [
            {"draw_num": rec["draw_num"], "value": rec.get(f"sub_{i}")}
            for rec in recent
        ]
        for i in range(1, sc + 1)
    }


def sum_trend_data(records: List[Dict], window: int = 50, game='ssq') -> List[Dict]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    recent = records[:window]
    recent.reverse()
    return [
        {
            "draw_num": rec["draw_num"],
            "sum": sum(rec[f"main_{i}"] for i in range(1, mc + 1)),
        }
        for rec in recent
    ]


def heatmap_data(records: List[Dict], window: int = 100, game='ssq') -> Tuple[List, List, List]:
    cfg = get_game_config(game)
    mc, sc = cfg['main_count'], cfg['sub_count']
    recent = records[:window]
    recent.reverse()

    main_data = []
    sub_data = []
    for rec in recent:
        hit_main = {rec[f"main_{i}"] for i in range(1, mc + 1)}
        main_row = [1 if n in hit_main else 0 for n in cfg['main_range']]
        main_data.append(main_row)

        hit_sub = {rec.get(f"sub_{i}") for i in range(1, sc + 1)}
        sub_row = [1 if n in hit_sub else 0 for n in cfg['sub_range']]
        sub_data.append(sub_row)

    draw_nums = [rec["draw_num"] for rec in recent]
    return main_data, sub_data, draw_nums


def miss_trend_data(records: List[Dict], window: int = 30, game='ssq') -> Dict[int, List[int]]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    recent = records[:window]
    recent.reverse()

    miss_data = {n: [] for n in cfg['main_range']}
    current_miss = {n: 0 for n in cfg['main_range']}
    for rec in recent:
        hit_main = {rec[f"main_{i}"] for i in range(1, mc + 1)}
        for n in cfg['main_range']:
            if n in hit_main:
                current_miss[n] = 0
            else:
                current_miss[n] += 1
            miss_data[n].append(current_miss[n])

    return miss_data
