#!/usr/bin/env python3
"""回测验证入口"""
import sys; sys.path.insert(0, ".")
import argparse
import random
from datetime import datetime
from db.schema import get_connection
from db import repository as repo
from predictor.backtest import full_backtest, accuracy_report
from config import ANALYSIS_OUTPUT_DIR

def main():
    parser = argparse.ArgumentParser(description="回测验证")
    parser.add_argument("--game", default="ssq", choices=["ssq", "dlt"])
    parser.add_argument("--top-n", type=int, default=100)
    parser.add_argument("--samples", type=int, default=500)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    game = args.game

    random.seed(args.seed)
    name = {'ssq': '双色球', 'dlt': '大乐透'}[game]

    conn = get_connection(game)
    rows = repo.get_all_results(conn)
    conn.close()
    records = [dict(r) for r in rows]
    records.reverse()

    print(f"📊 加载 {len(records)} 期{name}数据，回测最近 {args.samples} 期...\n")
    results = full_backtest(records, top_n=args.top_n, sample_size=args.samples, game=game)
    report = accuracy_report(results, game)
    print(report)

    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = ANALYSIS_OUTPUT_DIR / f"backtest_{game}_{now}.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"\n📄 已保存: {path}")

if __name__ == "__main__":
    main()
