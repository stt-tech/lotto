#!/usr/bin/env python3
"""传统统计预测"""
import sys; sys.path.insert(0, ".")
import argparse
import random
from datetime import datetime
from db.schema import get_connection
from db import repository as repo
from predictor.ensemble import predict, format_prediction
from config import get_game_config, ANALYSIS_OUTPUT_DIR

def get_next_draw_num(records, game):
    latest = records[0]["draw_num"]
    year = int(latest[:4])
    seq = int(latest[4:])
    return f"{year}{seq + 1:03d}"

def main():
    parser = argparse.ArgumentParser(description="号码预测")
    parser.add_argument("--game", default="ssq", choices=["ssq", "dlt"])
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--seed", type=int)
    args = parser.parse_args()
    game = args.game

    if args.seed is not None:
        random.seed(args.seed)

    conn = get_connection(game)
    total = repo.count_results(conn)
    rows = repo.get_all_results(conn)
    conn.close()
    records = [dict(r) for r in rows]
    records.reverse()

    print(f"📊 基于 {total} 期历史数据\n")
    next_draw = get_next_draw_num(records, game)
    predictions = predict(records, count=args.count, game=game)
    result = format_prediction(predictions, next_draw, total, game)
    print(result)

    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = ANALYSIS_OUTPUT_DIR / f"prediction_{next_draw}_{now}.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write(result)
    print(f"\n📄 已保存: {path}")

if __name__ == "__main__":
    main()
