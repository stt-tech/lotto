#!/usr/bin/env python3
"""复合号码/复式投注预测 — 目标至少三等奖（自动更新数据 + 预测写入DB）"""
import sys; sys.path.insert(0, ".")
import argparse
import random
import json
from datetime import datetime
from db.schema import get_connection, create_session, save_prediction
from db import repository as repo
from predictor.coverage import (
    generate_coverage, format_coverage_report,
    compound_bet_recommendation, format_compound_report,
)
from predictor.dynamic_controller import full_decision
from config import get_game_config, ANALYSIS_OUTPUT_DIR
from scripts.update import ensure_data_fresh


def get_next_draw_num(records):
    latest = records[0]["draw_num"]
    year = int(latest[:4]); seq = int(latest[4:])
    return f"{year}{seq + 1:03d}"


def main():
    parser = argparse.ArgumentParser(description="复合号码预测（Type1单注 / Type2复式）")
    parser.add_argument("--game", default="ssq", choices=["ssq", "dlt"])
    parser.add_argument("--seed", type=int)
    parser.add_argument("--max-tickets", type=int, default=30)
    parser.add_argument("--budget", type=float, default=200.0)
    parser.add_argument("--type", type=int, default=0, choices=[0, 1, 2])
    parser.add_argument("--official", action="store_true",
                        help="标记为正式预测（计入命中率统计）")
    args = parser.parse_args()

    game = args.game

    # ADR-002: 预测前确保数据最新
    ensure_data_fresh(game)

    if args.seed is not None:
        random.seed(args.seed)

    conn = get_connection(game)
    rows = repo.get_all_results(conn)
    records = [dict(r) for r in rows]
    records.reverse()
    next_draw = get_next_draw_num(records)
    decision = full_decision(records)

    name = {'ssq': '双色球', 'dlt': '大乐透'}[game]

    print("=" * 62)
    print(f"  🎯 {name} {next_draw} 期 · 覆盖预测")
    print(f"  基于 {len(records)} 期历史数据")
    print(f"  当前阶段: {decision['state']['state']}")
    print(f"  奖池: ¥{decision['stats'].get('pool', 0)/1e8:.1f}亿")
    print("=" * 62)

    # ADR-001: 创建 session
    session_id = create_session(
        game=game, draw_num=next_draw, is_official=args.official,
        notes=f"max_tickets={args.max_tickets}, budget={args.budget}",
        parameters=json.dumps({"max_tickets": args.max_tickets, "budget": args.budget, "seed": args.seed}),
        stage_info=json.dumps(decision['state']))

    outputs = []
    show_type1 = args.type in (0, 1)
    show_type2 = args.type in (0, 2)

    # ── Type 1: 单注覆盖预测 ──
    if show_type1:
        from predictor.coverage import generate_coverage, format_coverage_report
        hot_main = _get_hot_main(records, game=game)
        miss_data = _get_miss_data(records, game=game)
        result = generate_coverage(
            records, game=game, hot_main=hot_main,
            miss_data=miss_data, max_tickets=args.max_tickets)
        report1 = format_coverage_report(result, next_draw)

        # 保存到DB
        if result.get('best'):
            best = result['best']
            mains = [b["main"] for b in best.get("bets", [])]
            subs = [b["sub"] for b in best.get("bets", [])]
            save_prediction(
                conn, session_id, "coverage_single", mains, subs,
                ticket_count=best.get("ticket_count"),
                total_cost=best.get("total_cost"),
                strategy_desc=f"单注覆盖 蓝{best.get('blue','?')}",
                strategy_params=json.dumps({
                    "red_pool": result.get("red_pool"),
                    "coverage": best.get("coverage"),
                }))

        outputs.append(report1)

    # ── Type 2: 复式投注推荐 ──
    if show_type2:
        compound = compound_bet_recommendation(
            records, game=game, budget=args.budget)
        report2 = format_compound_report(compound, next_draw)

        # 保存到DB：保存最佳方案
        best_v = compound.get('best_value')
        if best_v:
            if game == 'ssq':
                main_nums = [best_v.get("reds", [])]
                sub_nums = [best_v.get("blues", [])]
            else:
                main_nums = [best_v.get("front", [])]
                sub_nums = [best_v.get("back", [])]

            save_prediction(
                conn, session_id, "coverage_compound", main_nums, sub_nums,
                ticket_count=best_v.get("tickets"),
                total_cost=best_v.get("cost"),
                strategy_desc=f"复式{best_v.get('format','?')}",
                strategy_params=json.dumps({
                    "coverage": best_v.get("approx_third_prize_coverage"),
                    "format": best_v.get("format"),
                }))

        outputs.append(report2)

    conn.close()

    for o in outputs:
        print(o)
        print()

    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    type_tag = "all" if args.type == 0 else f"t{args.type}"
    path = ANALYSIS_OUTPUT_DIR / f"coverage_{type_tag}_{next_draw}_{now}.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(outputs))
    print(f"\n📄 已保存: {path}")
    tag = "✅ 正式" if args.official else "🔬 测试"
    print(f"   Session: {session_id} ({tag})")


def _get_hot_main(records, n=5, game='ssq'):
    from analyzer.popularity_reverse import estimate_main_hot_scores
    scores = estimate_main_hot_scores(records, window=50, game=game)
    return [r for r, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:n]]


def _get_miss_data(records, game='ssq'):
    cfg = get_game_config(game)
    mc = cfg['main_count']
    miss = {n: 0 for n in cfg['main_range']}
    for rec in records:
        hit = {rec[f"main_{i}"] for i in range(1, mc + 1)}
        for n in cfg['main_range']:
            miss[n] = miss.get(n, 0) + 1
            if n in hit:
                miss[n] = 0
    return miss


if __name__ == "__main__":
    main()
