"""复合号码覆盖策略 — 最小投入覆盖最多三等奖可能性

核心思路：
  不预测"唯一开奖号"，而是预测"一组号码集合"，使得：
    1. 如果运营方从高OPI号池中选号 → 我们至少有1注中三等奖
    2. 用最少的注数覆盖最多的可能场景
    3. 目标至少三等奖（不追求一等奖）
"""

import random
from itertools import combinations
from typing import Dict, List, Optional, Tuple

from config import get_game_config
from analyzer.popularity_reverse import estimate_main_hot_scores, estimate_sub_hot_scores


# ═══════════════════════════════════════════════════
# 核心：贪心覆盖算法
# ═══════════════════════════════════════════════════

def _greedy_set_cover(all_subsets: List[Tuple[int, ...]],
                       all_tickets: List[Tuple[int, ...]],
                       ticket_cost: float = 2.0) -> Tuple[List[int], float, float]:
    """贪心集合覆盖：选最少的 ticket 覆盖最多的 subset

    参数:
        all_subsets: 所有需要覆盖的"目标子集"列表
        all_tickets: 所有可选的"票"列表（每个 ticket 是一个 tuple）
        ticket_cost: 每注价格

    返回:
        (selected_indices, coverage_rate, total_cost)
    """
    n = len(all_subsets)
    if n == 0:
        return [], 0.0, 0.0

    # 构建覆盖矩阵：ticket_i 覆盖的 subset 索引列表
    ticket_covers = []
    for ticket in all_tickets:
        ticket_set = set(ticket)
        covered = [i for i, sub in enumerate(all_subsets) if ticket_set.issuperset(sub)]
        ticket_covers.append(set(covered))

    uncovered = set(range(n))
    selected = []
    max_iterations = min(len(all_tickets), 500)

    for _ in range(max_iterations):
        if not uncovered:
            break

        # 选覆盖最多未覆盖的 ticket
        best_idx = -1
        best_count = 0
        for i in range(len(all_tickets)):
            if i in selected:
                continue
            count = len(uncovered & ticket_covers[i])
            if count > best_count:
                best_count = count
                best_idx = i

        if best_idx == -1 or best_count == 0:
            break

        selected.append(best_idx)
        uncovered -= ticket_covers[best_idx]

    coverage = (n - len(uncovered)) / n * 100
    total_cost = len(selected) * ticket_cost
    return selected, coverage, total_cost


# ═══════════════════════════════════════════════════
# SSQ 覆盖：5红 + 1蓝  → 三等奖
# ═══════════════════════════════════════════════════

def _ssq_generate_subsets(red_pool: List[int]) -> List[Tuple[int, ...]]:
    """生成所有 5-红球组合（需要覆盖的目标）"""
    return list(combinations(sorted(red_pool), 5))


def _ssq_generate_tickets(red_pool: List[int]) -> List[Tuple[int, ...]]:
    """生成所有可选的 6-红球票（不含蓝球）"""
    return list(combinations(sorted(red_pool), 6))


def ssq_coverage(records: List[Dict],
                 red_pool_size: int = 12,
                 blue_count: int = 3,
                 hot_front: Optional[List[int]] = None,
                 miss_data: Optional[Dict[int, int]] = None,
                 max_tickets: int = 50) -> Dict:
    """SSQ 复合号码覆盖预测

    策略:
      1. 从高 OPI 红球中选 red_pool_size 个作为核心池
      2. 从高 OPI 蓝球中选 blue_count 个候选
      3. 对每个蓝球候选，用贪心覆盖找最小注数覆盖所有 5-红组合
      4. 返回最优方案

    参数:
        records: 开奖记录
        red_pool_size: 红球核心池大小（默认12）
        blue_count: 蓝球候选数
        max_tickets: 最大推荐注数

    返回:
        {"bets": [...], "stats": {...}}
    """
    cfg = get_game_config('ssq')
    main_scores = estimate_main_hot_scores(records, window=200, game='ssq')
    sub_scores = estimate_sub_hot_scores(records, window=200, game='ssq')

    # 综合评分红球：结合热度反推 + OPI审美维度
    red_opi_scores = {}
    for n in cfg['main_range']:
        hot = main_scores.get(n, 0.5)
        # 冷门号（热度低）→ 高优先级；加分号（32-33）→ 高优先级
        bonus = 20 if n >= 32 else 0
        cold_bonus = (1 - hot) * 50
        red_opi_scores[n] = cold_bonus + bonus

    # 选高OPI红球
    sorted_reds = sorted(red_opi_scores.items(), key=lambda x: x[1], reverse=True)
    red_pool = [n for n, _ in sorted_reds[:red_pool_size]]

    # 综合评分蓝球
    blue_opi_scores = {}
    for n in cfg['sub_range']:
        hot = sub_scores.get(n, 0.5)
        cold_bonus = (1 - hot) * 50
        blue_opi_scores[n] = cold_bonus
    sorted_blues = sorted(blue_opi_scores.items(), key=lambda x: x[1], reverse=True)
    blue_candidates = [n for n, _ in sorted_blues[:blue_count]]

    # 生成覆盖方案
    subsets = _ssq_generate_subsets(red_pool)
    all_tickets = _ssq_generate_tickets(red_pool)

    if len(all_tickets) > 10000:
        # 池太大时采样
        all_tickets = random.sample(all_tickets, 10000)

    results = []
    for blue in blue_candidates:
        selected, coverage, cost = _greedy_set_cover(subsets, all_tickets,
                                                      ticket_cost=2.0)
        if len(selected) > max_tickets:
            selected = selected[:max_tickets]

        # 重新计算覆盖率和成本
        covered_subsets = set()
        for idx in selected:
            ticket_set = set(all_tickets[idx])
            for i, sub in enumerate(subsets):
                if ticket_set.issuperset(sub):
                    covered_subsets.add(i)

        actual_coverage = len(covered_subsets) / len(subsets) * 100 if subsets else 0
        actual_cost = len(selected) * 2.0

        bets = []
        for idx in selected:
            reds = list(all_tickets[idx])
            bets.append({
                "main": sorted(reds),
                "sub": [blue],
                "strategy": f"覆盖池{red_pool_size}号蓝{blue:02d}",
            })

        results.append({
            "blue": blue,
            "red_pool": red_pool,
            "bets": bets,
            "coverage": round(actual_coverage, 1),
            "ticket_count": len(bets),
            "total_cost": actual_cost,
            "coverage_per_yuan": round(actual_coverage / actual_cost, 2) if actual_cost > 0 else 0,
        })

    # 按"覆盖率/元"排序
    results.sort(key=lambda r: r['coverage_per_yuan'], reverse=True)
    best = results[0] if results else None

    return {
        "game": "ssq",
        "target": "5红+1蓝 (三等奖)",
        "red_pool": red_pool,
        "blue_candidates": blue_candidates,
        "plans": results,
        "best": best,
        "total_red_subsets": len(subsets),
    }


# ═══════════════════════════════════════════════════
# DLT 覆盖：5前+0后 / 4前+2后  → 三等奖
# ═══════════════════════════════════════════════════

def dlt_coverage(records: List[Dict],
                 front_pool_size: int = 10,
                 back_pool_size: int = 4,
                 hot_front: Optional[List[int]] = None,
                 miss_data: Optional[Dict[int, int]] = None,
                 max_tickets: int = 50) -> Dict:
    """DLT 复合号码覆盖预测

    策略 A (5前+0后): 全力保前区全中，后区任意
    策略 B (4前+2后): 前区4个 + 后区2个

    参数:
        records: 开奖记录
        front_pool_size: 前区核心池大小
        back_pool_size: 后区核心池大小
        max_tickets: 最大推荐注数
    """
    cfg = get_game_config('dlt')
    main_scores = estimate_main_hot_scores(records, window=200, game='dlt')
    sub_scores = estimate_sub_hot_scores(records, window=200, game='dlt')

    # 综合评分前区：冷门度 + 加分号
    front_opi_scores = {}
    for n in cfg['main_range']:
        hot = main_scores.get(n, 0.5)
        bonus = 20 if n >= 32 else 0
        cold_bonus = (1 - hot) * 50
        front_opi_scores[n] = cold_bonus + bonus
    sorted_front = sorted(front_opi_scores.items(), key=lambda x: x[1], reverse=True)
    front_pool = [n for n, _ in sorted_front[:front_pool_size]]

    # 综合评分后区
    back_opi_scores = {}
    for n in cfg['sub_range']:
        hot = sub_scores.get(n, 0.5)
        cold_bonus = (1 - hot) * 50
        back_opi_scores[n] = cold_bonus
    sorted_back = sorted(back_opi_scores.items(), key=lambda x: x[1], reverse=True)
    back_pool = [n for n, _ in sorted_back[:back_pool_size]]

    # 策略 A：5前+0后
    strategy_a_bets = []
    # 从前区池中选 5 个最高 OPI 的
    top5_front = sorted_front[:5]
    a_main = sorted([n for n, _ in top5_front])

    # 后区选最高 OPI 的 2 个
    top2_back = sorted_back[:2]
    a_back = sorted([n for n, _ in top2_back])
    strategy_a_bets.append({
        "main": a_main,
        "sub": a_back,
        "strategy": "5前+0后（前区聚焦）",
    })

    # 如果还有更多注数，生成变体
    for i in range(1, min(max_tickets, 5)):
        alt_front = sorted_front[0:5]
        # 微调一个号码
        if i < len(sorted_front) - 5:
            alt_front = sorted_front[:4] + [sorted_front[4 + i]]
        alt_main = sorted([n for n, _ in alt_front])
        alt_back = sorted([n for n, _ in sorted_back[:2]])
        strategy_a_bets.append({
            "main": alt_main,
            "sub": alt_back,
            "strategy": f"5前+0后 变体{i}",
        })

    # 策略 B：4前+2后
    strategy_b_bets = []
    # 选最高 OPI 的 4 个前区 + 2 个后区
    top4_front = sorted_front[:4]
    b_main = sorted([n for n, _ in top4_front])
    b_back = sorted([n for n, _ in sorted_back[:2]])
    strategy_b_bets.append({
        "main": b_main,
        "sub": b_back,
        "strategy": "4前+2后（平衡策略）",
    })

    # 变体：更换后区组合
    back_combos = list(combinations(back_pool, 2))
    for i, combo in enumerate(back_combos[1:min(len(back_combos), max_tickets)], 1):
        strategy_b_bets.append({
            "main": b_main,
            "sub": sorted(combo),
            "strategy": f"4前+2后 后区变体{i}",
        })

    all_bets = strategy_a_bets + strategy_b_bets

    total_cost = len(all_bets) * 2.0

    return {
        "game": "dlt",
        "target": "5前+0后 / 4前+2后 (三等奖)",
        "front_pool": front_pool,
        "back_pool": back_pool,
        "strategy_a": {
            "bets": strategy_a_bets,
            "count": len(strategy_a_bets),
            "cost": len(strategy_a_bets) * 2.0,
            "desc": "5前+0后 — 前区全中即中三等奖",
        },
        "strategy_b": {
            "bets": strategy_b_bets,
            "count": len(strategy_b_bets),
            "cost": len(strategy_b_bets) * 2.0,
            "desc": "4前+2后 — 4前区+2后区全中即中三等奖",
        },
        "all_bets": all_bets,
        "total_cost": total_cost,
    }


# ═══════════════════════════════════════════════════
# 复式投注推荐 (Type 2)
# ═══════════════════════════════════════════════════

def _comb(n: int, k: int) -> int:
    """组合数 C(n,k)"""
    if k < 0 or k > n:
        return 0
    if k == 0 or k == n:
        return 1
    if k > n - k:
        k = n - k
    result = 1
    for i in range(k):
        result = result * (n - i) // (i + 1)
    return result


def _rank_numbers(scores: Dict, game='ssq') -> List[int]:
    """按综合评分排序号码（从高到低）"""
    return [n for n, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)]


def _score_pool(records, game='ssq'):
    """计算主区和副区的综合评分（冷门度+加分号）"""
    cfg = get_game_config(game)
    main_scores = estimate_main_hot_scores(records, window=200, game=game)
    sub_scores = estimate_sub_hot_scores(records, window=200, game=game)

    main_ranked = {}
    for n in cfg['main_range']:
        hot = main_scores.get(n, 0.5)
        bonus = 20 if n >= (32 if game == 'ssq' else 32) else 0
        cold_bonus = (1 - hot) * 50
        main_ranked[n] = cold_bonus + bonus

    sub_ranked = {}
    for n in cfg['sub_range']:
        hot = sub_scores.get(n, 0.5)
        sub_ranked[n] = (1 - hot) * 50

    return (_rank_numbers(main_ranked, game),
            _rank_numbers(sub_ranked, game),
            main_scores, sub_scores)


def compound_bet_recommendation(records: List[Dict], game='ssq',
                                 budget: float = 200.0) -> Dict:
    """推荐复式投注方案 (Type 2)

    SSQ 复式: N 红 + M 蓝, 费用 = C(N,6) × M × 2元
    DLT 复式: N 前 + M 后, 费用 = C(N,5) × C(M,2) × 2元

    参数:
        records: 开奖记录
        game: 'ssq' / 'dlt'
        budget: 预算上限（默认200元）

    返回:
        {
            "game": "...",
            "compound_plans": [...],
            "best_value": {...},  # 性价比最高的方案
            "best_coverage": {...},  # 覆盖最广的方案
        }
    """
    cfg = get_game_config(game)
    main_ranked, sub_ranked, main_scores, sub_scores = _score_pool(records, game)
    mc = cfg['main_count']
    sc = cfg['sub_count']

    plans = []

    if game == 'ssq':
        # SSQ 复式方案
        min_n, max_n = 7, 14   # 红球范围
        min_m, max_m = 1, 5    # 蓝球范围
        total_combos = cfg['total_combinations']

        for n in range(min_n, max_n + 1):
            tickets_per_blue = _comb(n, 6)
            base_cost = tickets_per_blue * 2  # 1蓝球时的费用
            if base_cost > budget:
                break
            for m in range(min_m, max_m + 1):
                total_tickets = tickets_per_blue * m
                total_cost = total_tickets * 2
                if total_cost > budget:
                    continue

                # 选取具体号码（取前n个红球和前m个蓝球）
                reds = main_ranked[:n]
                blues = sub_ranked[:m]

                # 覆盖率估算：所选池覆盖所有5-红组合的比例
                # 如果中奖蓝球在池中，且至少5个中奖红球在池中 → 三等奖
                # 简单估算: chosen_pool_size / total_pool_size 在红球空间的占比
                # 更准确: 如果6个中奖红球都在池中→一等奖
                #         如果5个在→三等奖（需要蓝球匹配）
                if n >= mc:
                    # 三等奖条件：蓝球命中 + 至少5/6红球在池中
                    # C(n,6)/C(33,6) = 一等奖概率（红球部分）
                    # C(n,5)*C(33-n,1)/C(33,6) = 5红命中概率
                    range_n = len(cfg['main_range']) - 1
                    p5_red = _comb(n, 5) * _comb(range_n - n + 1, 1) / _comb(range_n + 1, 6) if _comb(range_n + 1, 6) > 0 else 0
                    p_blue = m / len(cfg['sub_range'])
                    approx_coverage = p5_red * p_blue * 100

                    plans.append({
                        "format": f"{n}+{m}",
                        "type": "全复式" if m > 1 else "红复",
                        "red_count": n,
                        "blue_count": m,
                        "reds": reds,
                        "blues": blues,
                        "tickets": total_tickets,
                        "cost": total_cost,
                        "approx_third_prize_coverage": round(approx_coverage, 4),
                        "tickets_per_yuan": round(total_tickets / total_cost, 1) if total_cost > 0 else 0,
                    })
    else:
        # DLT 复式方案
        min_n, max_n = 6, 12   # 前区范围
        min_m, max_m = 2, 6    # 后区范围

        for n in range(min_n, max_n + 1):
            tickets_per_back = _comb(n, 5)
            base_cost = tickets_per_back * _comb(min_m, 2) * 2
            if base_cost > budget:
                break
            for m in range(min_m, max_m + 1):
                back_combos = _comb(m, 2)
                total_tickets = tickets_per_back * back_combos
                total_cost = total_tickets * 2
                if total_cost > budget:
                    continue

                front = main_ranked[:n]
                back = sub_ranked[:m]

                # DLT 三等奖：5前区全中 或 4前区+2后区全中
                range_n = len(cfg['main_range']) - 1
                p5_front = _comb(n, 5) / _comb(range_n + 1, 5) if _comb(range_n + 1, 5) > 0 else 0
                p4_front = _comb(n, 4) * _comb(range_n - n + 1, 1) / _comb(range_n + 1, 5) if _comb(range_n + 1, 5) > 0 else 0
                p2_back = back_combos / _comb(len(cfg['sub_range']), 2) if _comb(len(cfg['sub_range']), 2) > 0 else 0
                # 三等奖 = P(5前) + P(4前)×P(2后)
                approx_coverage = (p5_front + p4_front * p2_back) * 100

                plans.append({
                    "format": f"{n}+{m}",
                    "type": "前复" if m == 2 else "全复式",
                    "front_count": n,
                    "back_count": m,
                    "front": front,
                    "back": back,
                    "tickets": total_tickets,
                    "cost": total_cost,
                    "approx_third_prize_coverage": round(approx_coverage, 4),
                    "tickets_per_yuan": round(total_tickets / total_cost, 1) if total_cost > 0 else 0,
                })

    # 排序
    plans.sort(key=lambda p: p['approx_third_prize_coverage'], reverse=True)
    best_coverage = plans[0] if plans else None

    plans.sort(key=lambda p: p['approx_third_prize_coverage'] / p['cost'] if p['cost'] > 0 else 0, reverse=True)
    best_value = plans[0] if plans else None

    return {
        "game": game,
        "budget": budget,
        "compound_plans": plans,
        "best_value": best_value,
        "best_coverage": best_coverage,
    }


def format_compound_report(result: Dict, next_draw_num: str) -> str:
    """格式化复式投注推荐报告"""
    lines = []
    game = result['game']
    name = '双色球' if game == 'ssq' else '大乐透'
    cfg = get_game_config(game)

    lines.append("=" * 62)
    lines.append(f"  🎯 {name} {next_draw_num} 期 · 复式投注推荐")
    lines.append(f"  预算: ¥{result['budget']:.0f}")
    lines.append("=" * 62)

    lines.append(f"\n  📊 复式方案对比")
    lines.append(f"  {'格式':>6} {'类型':<8} {'注数':>6} {'费用':>8} {'三等奖覆盖率':>12}")
    lines.append(f"  {'-'*6} {'-'*8} {'-'*6} {'-'*8} {'-'*12}")

    for p in result['compound_plans'][:12]:
        cov = f"{p['approx_third_prize_coverage']:.4f}%"
        lines.append(f"  {p['format']:>6} {p['type']:<8} {p['tickets']:>6} ¥{p['cost']:>6.0f} {cov:>12}")

    best_v = result['best_value']
    if best_v:
        lines.append(f"\n  🏆 性价比最高: {best_v['format']}")
        lines.append(f"    费用: ¥{best_v['cost']:.0f} ({best_v['tickets']}注)")
        lines.append(f"    估算三等奖覆盖率: {best_v['approx_third_prize_coverage']:.4f}%")

    best_c = result['best_coverage']
    if best_c and (best_c['format'] != best_v['format']):
        lines.append(f"\n  📈 覆盖最广: {best_c['format']}")
        lines.append(f"    费用: ¥{best_c['cost']:.0f} ({best_c['tickets']}注)")
        lines.append(f"    估算三等奖覆盖率: {best_c['approx_third_prize_coverage']:.4f}%")

    if best_v:
        lines.append(f"\n  📋 推荐号码 — {best_v['format']}")

        if game == 'ssq':
            lines.append(f"  红球 ({best_v['red_count']}个): "
                         f"{' '.join(f'{r:02d}' for r in best_v['reds'])}")
            lines.append(f"  蓝球 ({best_v['blue_count']}个): "
                         f"{' '.join(f'{b:02d}' for b in best_v['blues'])}")
            lines.append(f"  注数: {best_v['tickets']}注 = C({best_v['red_count']},6) × {best_v['blue_count']}")
        else:
            lines.append(f"  前区 ({best_v['front_count']}个): "
                         f"{' '.join(f'{r:02d}' for r in best_v['front'])}")
            lines.append(f"  后区 ({best_v['back_count']}个): "
                         f"{' '.join(f'{b:02d}' for b in best_v['back'])}")
            lines.append(f"  注数: {best_v['tickets']}注 = C({best_v['front_count']},5) × C({best_v['back_count']},2)")

    lines.append(f"\n{'─' * 62}")
    lines.append(f"  📌 说明")
    lines.append(f"  复式投注：所选号码自动组合为多注")
    lines.append(f"  费用 = 组合注数 × 2元")
    lines.append(f"  三等奖覆盖率 = 基于运营方偏好的估算值")
    lines.append(f"{'─' * 62}")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════
# 统一入口
# ═══════════════════════════════════════════════════

def generate_coverage(records: List[Dict], game='ssq',
                      hot_main: Optional[List[int]] = None,
                      miss_data: Optional[Dict[int, int]] = None,
                      max_tickets: int = 50) -> Dict:
    """生成复合号码覆盖预测方案

    参数:
        records: 开奖记录（最新在前）
        game: 'ssq' 或 'dlt'
        max_tickets: 最大推荐注数

    返回:
        覆盖预测方案字典
    """
    if game == 'ssq':
        return ssq_coverage(records,
                            hot_front=hot_main,
                            miss_data=miss_data,
                            max_tickets=max_tickets)
    else:
        return dlt_coverage(records,
                            hot_front=hot_main,
                            miss_data=miss_data,
                            max_tickets=max_tickets)


def format_coverage_report(result: Dict, next_draw_num: str) -> str:
    """格式化覆盖预测报告"""
    lines = []
    game = result['game']
    name = '双色球' if game == 'ssq' else '大乐透'

    lines.append("=" * 62)
    lines.append(f"  🎯 {name} {next_draw_num} 期 · 复合号码覆盖预测")
    lines.append(f"  目标: {result['target']}")
    lines.append("=" * 62)

    if game == 'ssq':
        lines.append(f"\n  📊 核心号池")
        lines.append(f"  红球池 ({len(result['red_pool'])}个): "
                     f"{' '.join(f'{n:02d}' for n in result['red_pool'])}")
        lines.append(f"  蓝球候选: "
                     f"{' '.join(f'{n:02d}' for n in result['blue_candidates'])}")
        lines.append(f"  需要覆盖的5-红组合数: {result['total_red_subsets']}")

        best = result['best']
        if best:
            lines.append(f"\n  🏆 最优方案 (蓝球 {best['blue']:02d})")
            lines.append(f"  覆盖率: {best['coverage']}%")
            lines.append(f"  注数: {best['ticket_count']}注")
            lines.append(f"  总投入: ¥{best['total_cost']:.0f}")
            lines.append(f"  覆盖率/元: {best['coverage_per_yuan']}")
            lines.append(f"")

            for i, bet in enumerate(best['bets'][:20], 1):
                main_str = " ".join(f"{r:02d}" for r in bet['main'])
                lines.append(f"  #{i:2d}  {main_str}  +  {bet['sub'][0]:02d}")

            if len(best['bets']) > 20:
                lines.append(f"  ... 还有 {len(best['bets'])-20} 注")
    else:
        # DLT
        lines.append(f"\n  📊 核心号池")
        lines.append(f"  前区池 ({len(result['front_pool'])}个): "
                     f"{' '.join(f'{n:02d}' for n in result['front_pool'])}")
        lines.append(f"  后区池 ({len(result['back_pool'])}个): "
                     f"{' '.join(f'{n:02d}' for n in result['back_pool'])}")

        lines.append(f"\n  📐 策略A: {result['strategy_a']['desc']}")
        lines.append(f"  注数: {result['strategy_a']['count']} | 投入: ¥{result['strategy_a']['cost']:.0f}")
        for bet in result['strategy_a']['bets'][:5]:
            main_str = " ".join(f"{r:02d}" for r in bet['main'])
            back_str = " ".join(f"{b:02d}" for b in bet['sub'])
            lines.append(f"    {main_str}  +  {back_str}")

        lines.append(f"\n  📐 策略B: {result['strategy_b']['desc']}")
        lines.append(f"  注数: {result['strategy_b']['count']} | 投入: ¥{result['strategy_b']['cost']:.0f}")
        for bet in result['strategy_b']['bets'][:5]:
            main_str = " ".join(f"{r:02d}" for r in bet['main'])
            back_str = " ".join(f"{b:02d}" for b in bet['sub'])
            lines.append(f"    {main_str}  +  {back_str}")

        lines.append(f"\n  📊 总投入: ¥{result['total_cost']:.0f} ({len(result['all_bets'])}注)")

    lines.append(f"\n{'─' * 62}")
    lines.append(f"  📌 策略说明")
    lines.append(f"  基于 H1-H4 假设：运营方倾向选高OPI冷门号")
    lines.append(f"  复合号码覆盖：用最少注数覆盖最多中奖可能")
    lines.append(f"  目标至少三等奖，非追求一等奖")
    lines.append(f"{'─' * 62}")
    return "\n".join(lines)
