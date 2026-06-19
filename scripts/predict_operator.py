#!/usr/bin/env python3
"""运营方假设预测入口（自动更新数据 + 预测写入DB）"""
import sys; sys.path.insert(0, ".")
import argparse
import random
import json
from datetime import datetime
from db.schema import get_connection, create_session, save_prediction
from db import repository as repo
from predictor.operator_model import generate_candidates
from predictor.dynamic_controller import full_decision
from analyzer.popularity_reverse import estimate_main_hot_scores
from config import get_game_config, ANALYSIS_OUTPUT_DIR
from scripts.update import ensure_data_fresh


def get_next_draw_num(records):
    latest = records[0]["draw_num"]
    year = int(latest[:4])
    seq = int(latest[4:])
    return f"{year}{seq + 1:03d}"


def get_hot_main(records, n=5, game='ssq'):
    scores = estimate_main_hot_scores(records, window=50, game=game)
    return [r for r, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:n]]


def get_miss_data(records, game='ssq'):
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


def format_prediction(records, predictions, decision, next_draw, game='ssq'):
    cfg = get_game_config(game)
    name = cfg['name']
    mc = cfg['main_count']
    lines = []
    lines.append("=" * 62)
    lines.append(f"  🎯 {name} {next_draw} 期预测（运营方假设模式）")
    lines.append(f"  基于 {len(records)} 期历史数据")
    lines.append("=" * 62)

    state = decision["state"]
    lines.append(f"\n  当前运营阶段判定: {state['state']}")
    lines.append(f"    {state['description']}")
    lines.append(f"    奖池: ¥{decision['stats'].get('pool', 0)/1e8:.1f}亿 | "
                 f"距上次头奖: {decision['stats']['periods_since_last_win']}期 | "
                 f"销量趋势: {decision['stats']['sales_trend']}")
    lines.append(f"    OPI 目标区间: {decision['opi_range']}")
    lines.append(f"")

    for i, p in enumerate(predictions[:5], 1):
        main_str = " ".join(f"{r:02d}" for r in p["main"])
        sub_str = " ".join(f"{b:02d}" for b in p["sub"])
        lines.append(f"  #{i}  {main_str}  +  {sub_str}  OPI: {p['opi']}")
        lines.append(f"     审美:{p['aesthetic']:.0f} 生日:{p['birthday']:.0f} "
                     f"心理:{p['psychology']:.0f} | {p['breakdown']}")
        odds = sum(1 for r in p["main"] if r % 2 == 1)
        bigs = sum(1 for r in p["main"] if r >= cfg['big_threshold'])
        s = sum(p["main"])
        lines.append(f"     形态: {odds}奇{mc-odds}偶 {bigs}大{mc-bigs}小 和值{s}")

    lines.append(f"\n{'─' * 62}")
    lines.append(f"  预期头奖注数: {state['expected_winners']} 注")
    lines.append(f"{'─' * 62}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="运营方假设预测")
    parser.add_argument("--game", default="ssq", choices=["ssq", "dlt"])
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--holiday", action="store_true")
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

    decision = full_decision(records, is_holiday=args.holiday)
    hot_main = get_hot_main(records, game=game)
    miss_data = get_miss_data(records, game=game)
    predictions = generate_candidates(
        count=args.count, hot_main=hot_main, miss_data=miss_data, game=game)

    # ADR-001: 保存到DB
    session_id = create_session(
        game=game, draw_num=next_draw, is_official=args.official,
        notes=f"operator_count={args.count}",
        parameters=json.dumps({"count": args.count, "seed": args.seed, "holiday": args.holiday}),
        stage_info=json.dumps(decision['state']))

    mains = [p["main"] for p in predictions]
    subs = [p["sub"] for p in predictions]
    save_prediction(
        conn, session_id, "operator", mains, subs,
        ticket_count=len(predictions), total_cost=len(predictions) * 2.0,
        avg_opi=sum(p["opi"] for p in predictions) / len(predictions) if predictions else 0,
        strategy_desc="运营方假设OPI模型",
        strategy_params=json.dumps({"opi_weights": {"alpha": 0.34, "beta": 0.33, "gamma": 0.33}}))
    conn.close()

    output = format_prediction(records, predictions, decision, next_draw, game)
    print(output)

    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = ANALYSIS_OUTPUT_DIR / f"prediction_operator_{next_draw}_{now}.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write(output)
    print(f"\n📄 已保存: {path}")
    tag = "✅ 正式" if args.official else "🔬 测试"
    print(f"   Session: {session_id} ({tag})")


if __name__ == "__main__":
    main()
