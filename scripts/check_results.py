#!/usr/bin/env python3
"""开奖结果对比 — 对比预测 vs 实际开奖（ADR-003）"""
import sys; sys.path.insert(0, ".")
import argparse
import json
from datetime import datetime
from db.schema import get_connection, init_database
from db import repository as repo
from config import get_game_config, ANALYSIS_OUTPUT_DIR
from scripts.update import ensure_data_fresh


def match_single_ticket(main_pred, sub_pred, main_actual, sub_actual):
    """计算单注匹配结果"""
    main_hits = len(set(main_pred) & set(main_actual))
    sub_hits = len(set(sub_pred) & set(sub_actual))
    return main_hits, sub_hits


def determine_ssq_prize(main_hits, sub_hits):
    """SSQ 奖级判定"""
    if main_hits == 6 and sub_hits == 1: return "一等奖"
    if main_hits == 6 and sub_hits == 0: return "二等奖"
    if main_hits == 5 and sub_hits == 1: return "三等奖"
    if main_hits == 5 and sub_hits == 0: return "四等奖"
    if main_hits == 4 and sub_hits == 1: return "四等奖"
    if main_hits == 4 and sub_hits == 0: return "五等奖"
    if main_hits == 3 and sub_hits == 1: return "五等奖"
    if sub_hits == 1 and main_hits <= 2: return "六等奖"
    return "未中奖"


SSQ_PRIZE_MONEY = {
    "一等奖": 5000000, "二等奖": 200000, "三等奖": 3000,
    "四等奖": 200, "五等奖": 10, "六等奖": 5, "未中奖": 0,
}


def determine_dlt_prize(main_hits, sub_hits):
    """DLT 奖级判定"""
    if main_hits == 5 and sub_hits == 2: return "一等奖"
    if main_hits == 5 and sub_hits == 1: return "二等奖"
    if main_hits == 5 and sub_hits == 0: return "三等奖"
    if main_hits == 4 and sub_hits == 2: return "三等奖"
    if main_hits == 4 and sub_hits == 1: return "四等奖"
    if main_hits == 3 and sub_hits == 2: return "五等奖"
    if main_hits == 4 and sub_hits == 0: return "六等奖"
    if main_hits == 3 and sub_hits == 1: return "七等奖"
    if main_hits == 2 and sub_hits == 2: return "七等奖"
    if main_hits == 3 and sub_hits == 0: return "八等奖"
    if main_hits == 1 and sub_hits == 2: return "八等奖"
    if main_hits == 2 and sub_hits == 1: return "八等奖"
    if main_hits == 0 and sub_hits == 2: return "八等奖"
    return "未中奖"


DLT_PRIZE_MONEY = {
    "一等奖": 5000000, "二等奖": 200000, "三等奖": 10000,
    "四等奖": 3000, "五等奖": 300, "六等奖": 200,
    "七等奖": 100, "八等奖": 15, "未中奖": 0,
}


def get_prize_func(game):
    return determine_ssq_prize if game == 'ssq' else determine_dlt_prize


def get_prize_money(game):
    return SSQ_PRIZE_MONEY if game == 'ssq' else DLT_PRIZE_MONEY


def check_predictions(game='ssq'):
    """对比所有未检查的预测"""
    conn = get_connection(game)
    prize_fn = get_prize_func(game)
    money = get_prize_money(game)

    # 查找所有 checked_at IS NULL 的预测
    rows = conn.execute("""
        SELECT p.id, p.session_id, p.prediction_type,
               p.main_numbers, p.sub_numbers, s.draw_num
        FROM predictions p
        JOIN prediction_sessions s ON p.session_id = s.id
        WHERE p.checked_at IS NULL
        ORDER BY s.draw_num DESC
    """).fetchall()

    if not rows:
        print("📭 没有待对比的预测")
        conn.close()
        return

    # 获取最新开奖结果
    results = {r["draw_num"]: dict(r) for r in repo.get_all_results(conn)}

    updated = 0
    for row in rows:
        r = dict(row)
        draw_num = r["draw_num"]
        actual = results.get(draw_num)
        if not actual:
            continue  # 还没开奖

        main_preds = json.loads(r["main_numbers"])
        sub_preds = json.loads(r["sub_numbers"])
        actual_main = [actual[f"main_{i}"] for i in range(1, get_game_config(game)['main_count'] + 1)]
        actual_sub = [actual[f"sub_{i}"] for i in range(1, get_game_config(game)['sub_count'] + 1) if actual[f"sub_{i}"] is not None]

        # 逐注匹配
        detail = []
        best_prize = "未中奖"
        prize_count = 0
        total_prize = 0

        for mp, sp in zip(main_preds, sub_preds):
            mh, sh = match_single_ticket(mp, sp, actual_main, actual_sub)
            prize = prize_fn(mh, sh)
            amt = money.get(prize, 0)
            detail.append({"main_hits": mh, "sub_hits": sh, "prize": prize, "amount": amt})
            if prize != "未中奖":
                prize_count += 1
                total_prize += amt
            # 更新最高奖级
            prize_rank = list(money.keys()).index(prize) if prize in money else 99
            best_rank = list(money.keys()).index(best_prize) if best_prize in money else 99
            if prize_rank < best_rank:
                best_prize = prize

        conn.execute(
            "UPDATE predictions SET actual_main=?, actual_sub=?, match_detail=?, "
            "best_prize=?, prize_count=?, total_prize=?, checked_at=? WHERE id=?",
            (json.dumps(actual_main), json.dumps(actual_sub), json.dumps(detail),
             best_prize, prize_count, total_prize, datetime.now().isoformat(), r["id"]))
        updated += 1

    conn.commit()
    conn.close()
    print(f"✅ 对比完成: {updated} 条预测已更新")


def print_summary(game='ssq'):
    """打印对比摘要"""
    conn = get_connection(game)
    rows = conn.execute("""
        SELECT s.draw_num, s.is_official, p.prediction_type,
               p.best_prize, p.prize_count, p.total_prize, p.checked_at
        FROM predictions p
        JOIN prediction_sessions s ON p.session_id = s.id
        WHERE p.checked_at IS NOT NULL
        ORDER BY s.draw_num DESC
        LIMIT 20
    """).fetchall()

    if not rows:
        print("📭 无历史对比记录")
        conn.close()
        return

    name = {'ssq': '双色球', 'dlt': '大乐透'}[game]
    print(f"📊 {name} 预测 vs 实际 对比记录")
    print(f"{'期号':<8} {'类型':<18} {'标记':<6} {'最高奖':<8} {'中奖注数':<8} {'中奖金额':<10}")
    print("-" * 60)
    for r in rows:
        r = dict(r)
        tag = "✅正式" if r["is_official"] else "🔬测试"
        prize = r["best_prize"] or "—"
        print(f"{r['draw_num']:<8} {r['prediction_type']:<18} {tag:<6} "
              f"{prize:<8} {r['prize_count']:<8} ¥{r['total_prize']:<8.0f}")
    conn.close()


def main():
    parser = argparse.ArgumentParser(description="开奖结果对比")
    parser.add_argument("--game", default="ssq", choices=["ssq", "dlt"])
    parser.add_argument("--summary", action="store_true", help="仅显示摘要")
    args = parser.parse_args()
    game = args.game

    # 先确保数据最新
    ensure_data_fresh(game)

    if args.summary:
        print_summary(game)
    else:
        check_predictions(game)
        print()
        print_summary(game)


if __name__ == "__main__":
    main()
