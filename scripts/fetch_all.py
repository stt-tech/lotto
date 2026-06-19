#!/usr/bin/env python3
"""全量抓取历史数据"""
import sys; sys.path.insert(0, ".")
import argparse
from db.schema import init_database, get_connection
from db import repository as repo
from fetcher.fetcher_500 import Fetcher500

def main():
    parser = argparse.ArgumentParser(description="全量抓取历史数据")
    parser.add_argument("--game", default="ssq", choices=["ssq", "dlt"])
    args = parser.parse_args()
    game = args.game
    name = {'ssq': '双色球', 'dlt': '大乐透'}[game]

    print("=" * 60)
    print(f"  {name}历史数据全量抓取")
    print("=" * 60)

    conn = init_database(game)
    existing = repo.count_results(conn)
    if existing > 0:
        print(f"\n数据库已有 {existing} 条记录")
    else:
        print(f"\n数据库为空")

    print(f"\n从 500.com 抓取 {name}数据...")
    fetcher = Fetcher500(game=game)
    records = fetcher.fetch_all()

    if not records:
        print("❌ 未获取到数据")
        conn.close()
        return

    print(f"✅ 获取到 {len(records)} 期数据")

    records.reverse()
    new_recs = []
    skipped = 0
    for rec in records:
        if repo.has_draw_num(conn, rec["draw_num"]):
            skipped += 1
        else:
            new_recs.append(rec)

    if new_recs:
        success, failed = repo.insert_many(conn, new_recs, game)
        print(f"新增 {success} 期" + (f"，失败 {failed}" if failed else ""))
    else:
        print("无新数据")

    total = repo.count_results(conn)
    latest = repo.get_latest_draw_num(conn)
    print(f"\n数据库总期数: {total}, 最新: {latest}")
    conn.close()
    print("✅ 完成")

if __name__ == "__main__":
    main()
