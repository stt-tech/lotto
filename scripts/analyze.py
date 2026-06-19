#!/usr/bin/env python3
"""运行全部分析"""
import sys; sys.path.insert(0, ".")
import argparse
from datetime import datetime
from db.schema import get_connection
from db import repository as repo
from analyzer.report import format_report
from config import ANALYSIS_OUTPUT_DIR

def main():
    parser = argparse.ArgumentParser(description="数据分析")
    parser.add_argument("--game", default="ssq", choices=["ssq", "dlt"])
    args = parser.parse_args()
    game = args.game
    name = {'ssq': '双色球', 'dlt': '大乐透'}[game]

    print(f"= {name}数据分析 =")
    conn = get_connection(game)
    total = repo.count_results(conn)
    print(f"总期数: {total}\n")

    rows = repo.get_all_results(conn)
    conn.close()
    records = [dict(r) for r in rows]
    records.reverse()

    report = format_report(records, game)
    print(report)

    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = ANALYSIS_OUTPUT_DIR / f"analysis_report_{game}_{now}.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"\n📄 已保存: {path}")

if __name__ == "__main__":
    main()
