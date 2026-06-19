"""统一频率分析 — 支持双色球和大乐透"""

from typing import Dict, List, Tuple

from config import get_game_config, HOT_THRESHOLD, COLD_THRESHOLD


def count_main_frequency(records: List[Dict], game='ssq') -> Dict[int, int]:
    cfg = get_game_config(game)
    freq = {n: 0 for n in cfg['main_range']}
    mc = cfg['main_count']
    for rec in records:
        for i in range(1, mc + 1):
            freq[rec[f"main_{i}"]] += 1
    return freq


def count_sub_frequency(records: List[Dict], game='ssq') -> Dict[int, int]:
    cfg = get_game_config(game)
    freq = {n: 0 for n in cfg['sub_range']}
    sc = cfg['sub_count']
    for rec in records:
        for i in range(1, sc + 1):
            freq[rec[f"sub_{i}"]] += 1
    return freq


def recent_frequency(records: List[Dict], window: int = 50, game='ssq') -> Tuple[Dict[int, int], Dict[int, int]]:
    recent = records[:window]
    return count_main_frequency(recent, game), count_sub_frequency(recent, game)


def classify_numbers(freq: Dict[int, int], total_periods: int):
    threshold_hot = total_periods * HOT_THRESHOLD
    threshold_cold = total_periods * COLD_THRESHOLD
    result = {}
    for num, count in freq.items():
        if count >= threshold_hot:
            result[num] = "hot"
        elif count <= threshold_cold:
            result[num] = "cold"
        else:
            result[num] = "warm"
    return result


def calculate_miss(records: List[Dict], game='ssq') -> Tuple[Dict[int, int], Dict[int, int]]:
    cfg = get_game_config(game)
    mc, sc = cfg['main_count'], cfg['sub_count']
    main_miss = {n: 0 for n in cfg['main_range']}
    sub_miss = {n: 0 for n in cfg['sub_range']}

    for rec in records:
        for i in range(1, mc + 1):
            main_miss[rec[f"main_{i}"]] = 0
        for i in range(1, sc + 1):
            sub_miss[rec[f"sub_{i}"]] = 0
        for n in cfg['main_range']:
            main_miss[n] += 1
        for n in cfg['sub_range']:
            sub_miss[n] += 1

    return main_miss, sub_miss


def find_max_miss(records: List[Dict], game='ssq') -> Tuple[Dict[int, int], Dict[int, int]]:
    cfg = get_game_config(game)
    mc, sc = cfg['main_count'], cfg['sub_count']
    main_max = {n: 0 for n in cfg['main_range']}
    sub_max = {n: 0 for n in cfg['sub_range']}
    main_cur = {n: 0 for n in cfg['main_range']}
    sub_cur = {n: 0 for n in cfg['sub_range']}

    for rec in records:
        hit_main = {rec[f"main_{i}"] for i in range(1, mc + 1)}
        for n in cfg['main_range']:
            if n in hit_main:
                main_max[n] = max(main_max[n], main_cur[n])
                main_cur[n] = 0
            else:
                main_cur[n] += 1

        hit_sub = {rec.get(f"sub_{i}") for i in range(1, sc + 1)}
        for n in cfg['sub_range']:
            if n in hit_sub:
                sub_max[n] = max(sub_max[n], sub_cur[n])
                sub_cur[n] = 0
            else:
                sub_cur[n] += 1

    return main_max, sub_max


def main_positions_frequency(records: List[Dict], game='ssq') -> Dict[str, Dict[int, int]]:
    cfg = get_game_config(game)
    mc = cfg['main_count']
    positions = {}
    for pos in range(1, mc + 1):
        freq = {n: 0 for n in cfg['main_range']}
        for rec in records:
            freq[rec[f"main_{pos}"]] += 1
        positions[f"pos_{pos}"] = freq
    return positions


def generate_frequency_report(records: List[Dict], game='ssq') -> Dict:
    cfg = get_game_config(game)
    total = len(records)

    main_freq = count_main_frequency(records, game)
    sub_freq = count_sub_frequency(records, game)
    recent_main, recent_sub = recent_frequency(records, window=50, game=game)
    main_miss, sub_miss = calculate_miss(records, game)
    main_max_miss, _ = find_max_miss(records, game)
    main_class = classify_numbers(main_freq, total)
    sub_class = classify_numbers(sub_freq, total)
    pos_freq = main_positions_frequency(records, game)

    main_sorted = sorted(main_freq.items(), key=lambda x: x[1], reverse=True)
    sub_sorted = sorted(sub_freq.items(), key=lambda x: x[1], reverse=True)
    recent_main_sorted = sorted(recent_main.items(), key=lambda x: x[1], reverse=True)
    recent_sub_sorted = sorted(recent_sub.items(), key=lambda x: x[1], reverse=True)

    return {
        "total_periods": total,
        "main_frequency": dict(main_sorted),
        "sub_frequency": dict(sub_sorted),
        "main_top10": main_sorted[:10],
        "main_bottom10": main_sorted[-10:],
        "sub_top5": sub_sorted[:5],
        "sub_bottom5": sub_sorted[-5:],
        "recent_main_top10": recent_main_sorted[:10],
        "recent_sub_top5": recent_sub_sorted[:5],
        "main_miss": dict(sorted(main_miss.items(), key=lambda x: x[1], reverse=True)[:10]),
        "sub_miss": dict(sorted(sub_miss.items(), key=lambda x: x[1], reverse=True)[:5]),
        "main_max_miss": dict(sorted(main_max_miss.items(), key=lambda x: x[1], reverse=True)[:10]),
        "main_class": main_class,
        "sub_class": sub_class,
        "position_frequency": pos_freq,
    }
