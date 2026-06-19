"""运营策略时间序列分析 — 与双色球/大乐透无关，直接复用"""

from collections import defaultdict
from typing import Dict, List, Optional, Tuple

import math


def yearly_stats(records: List[Dict]) -> List[Dict]:
    yearly = defaultdict(list)
    for rec in records:
        year = rec["draw_num"][:4]
        yearly[year].append(rec)

    result = []
    for year in sorted(yearly.keys()):
        pool = yearly[year]
        n = len(pool)
        prizes = [r.get("first_prize_count") or 0 for r in pool]
        avg_prize = sum(prizes) / n
        zero_rate = sum(1 for p in prizes if p == 0) / n
        bigwin_rate = sum(1 for p in prizes if p >= 10) / n

        sales = [r.get("sales") or 0 for r in pool if r.get("sales")]
        avg_sales = sum(sales) / len(sales) if sales else 0

        pools_val = [r.get("pool") or 0 for r in pool if r.get("pool")]
        avg_pool = sum(pools_val) / len(pools_val) if pools_val else 0

        result.append({
            "year": year,
            "periods": n,
            "avg_prize": round(avg_prize, 2),
            "zero_rate": round(zero_rate, 3),
            "bigwin_rate": round(bigwin_rate, 3),
            "avg_sales": int(avg_sales),
            "avg_pool": int(avg_pool),
        })

    return result


def regime_detection(records: List[Dict]) -> List[Dict]:
    yearly = yearly_stats(records)
    phases = []
    current_phase = None

    for ys in yearly:
        phase_tag = _classify_year(ys)

        if current_phase is None:
            current_phase = {
                "phase": phase_tag, "start": ys["year"], "end": ys["year"],
                "periods": ys["periods"], "prizes": [ys["avg_prize"]],
                "zero_rates": [ys["zero_rate"]],
            }
        elif _classify_year(ys) == current_phase["phase"]:
            current_phase["end"] = ys["year"]
            current_phase["periods"] += ys["periods"]
            current_phase["prizes"].append(ys["avg_prize"])
            current_phase["zero_rates"].append(ys["zero_rate"])
        else:
            current_phase["avg_prize"] = round(sum(current_phase["prizes"]) / len(current_phase["prizes"]), 2)
            current_phase["zero_rate"] = round(sum(current_phase["zero_rates"]) / len(current_phase["zero_rates"]), 3)
            phases.append(current_phase)
            current_phase = {
                "phase": phase_tag, "start": ys["year"], "end": ys["year"],
                "periods": ys["periods"], "prizes": [ys["avg_prize"]],
                "zero_rates": [ys["zero_rate"]],
            }

    if current_phase:
        current_phase["avg_prize"] = round(sum(current_phase["prizes"]) / len(current_phase["prizes"]), 2)
        current_phase["zero_rate"] = round(sum(current_phase["zero_rates"]) / len(current_phase["zero_rates"]), 3)
        phases.append(current_phase)

    return phases


def _classify_year(ys: Dict) -> str:
    if ys["zero_rate"] > 0.10:
        return "保守期"
    elif ys["avg_prize"] < 8:
        return "扩张期"
    else:
        return "稳态期"


def sales_prize_correlation(records: List[Dict]) -> Dict:
    pairs = [(r.get("sales") or 0, r.get("first_prize_count") or 0)
             for r in records if r.get("sales")]

    if len(pairs) < 2:
        return {"correlation": 0, "slope": 0, "intercept": 0}

    sales_vals, prize_vals = zip(*pairs)
    n = len(sales_vals)
    sum_x = sum(sales_vals)
    sum_y = sum(prize_vals)
    sum_xy = sum(x * y for x, y in pairs)
    sum_x2 = sum(x * x for x in sales_vals)
    sum_y2 = sum(y * y for y in prize_vals)

    r_num = n * sum_xy - sum_x * sum_y
    r_den = math.sqrt((n * sum_x2 - sum_x * sum_x) * (n * sum_y2 - sum_y * sum_y))
    correlation = r_num / r_den if r_den != 0 else 0
    slope = r_num / (n * sum_x2 - sum_x * sum_x) if (n * sum_x2 - sum_x * sum_x) != 0 else 0
    intercept = (sum_y - slope * sum_x) / n

    groups = {"0注": 0, "1注": 0, "2-5注": 0, "6-20注": 0, "20+注": 0}
    group_sales = {"0注": [], "1注": [], "2-5注": [], "6-20注": [], "20+注": []}
    for s, p in pairs:
        tag = "0注" if p == 0 else "1注" if p == 1 else "2-5注" if p <= 5 else "6-20注" if p <= 20 else "20+注"
        groups[tag] += 1
        group_sales[tag].append(s)

    return {
        "correlation": round(correlation, 4),
        "slope": round(slope, 4),
        "sample_size": n,
        "groups": groups,
        "group_avg_sales": {k: int(sum(v) / len(v)) if v else 0 for k, v in group_sales.items()},
    }


def seasonal_pattern(records: List[Dict]) -> Dict[str, float]:
    monthly_sales = defaultdict(list)
    monthly_prize = defaultdict(list)

    for rec in records:
        if not rec.get("draw_date") or not rec.get("sales"):
            continue
        try:
            month = rec["draw_date"].split("-")[1]
            monthly_sales[month].append(rec["sales"])
            monthly_prize[month].append(rec.get("first_prize_count") or 0)
        except (IndexError, ValueError):
            continue

    result = {}
    for m in sorted(monthly_sales.keys()):
        avg_s = sum(monthly_sales[m]) / len(monthly_sales[m])
        avg_p = sum(monthly_prize[m]) / len(monthly_prize[m])
        result[f"月份{m}"] = {
            "avg_sales": int(avg_s),
            "avg_prize": round(avg_p, 2),
            "periods": len(monthly_sales[m]),
        }

    return result


def last_win_info(records: List[Dict]) -> Dict:
    for i, rec in enumerate(records):
        if (rec.get("first_prize_count") or 0) > 0:
            return {
                "draw_num": rec["draw_num"],
                "draw_date": rec["draw_date"],
                "prize_count": rec["first_prize_count"],
                "periods_since": i,
            }
    return {"draw_num": None, "periods_since": len(records)}


def recent_sales_trend(records: List[Dict], window: int = 10) -> Dict:
    recent = records[:window]
    sales = [r.get("sales") or 0 for r in recent if r.get("sales")]

    if len(sales) < 2:
        return {"trend": "flat", "slope": 0, "avg_sales": 0}

    x = list(range(len(sales)))
    n = len(sales)
    slope = (n * sum(x[i] * sales[i] for i in range(n)) - sum(x) * sum(sales)) / \
            (n * sum(xi * xi for xi in x) - sum(x) ** 2) if (n * sum(xi * xi for xi in x) - sum(x) ** 2) != 0 else 0

    if slope > 0.05 * (sum(sales) / n):
        trend = "up"
    elif slope < -0.05 * (sum(sales) / n):
        trend = "down"
    else:
        trend = "flat"

    return {"trend": trend, "slope": int(slope), "avg_sales": int(sum(sales) / len(sales)),
            "latest_sales": sales[0] if sales else 0}
