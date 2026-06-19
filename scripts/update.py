#!/usr/bin/env python3
"""增量更新最新数据 + 数据新鲜度检查"""
import sys; sys.path.insert(0, ".")
import argparse
import time
from datetime import datetime, timedelta
from db.schema import init_database, get_connection
from db import repository as repo
from fetcher.fetcher_500 import Fetcher500

# 各DB的上次更新时间（进程内缓存，避免重复拉取）
_last_update_time = {}


def ensure_data_fresh(game='ssq', max_age_hours: float = 1.0) -> bool:
    """确保数据库数据是最新的，必要时自动增量更新

    参数:
        game: 'ssq' / 'dlt'
        max_age_hours: 允许的最大数据龄期（小时），默认1小时

    返回:
        True=数据已是最新  False=更新失败
    """
    global _last_update_time

    # 进程内缓存：短期不重复拉取
    now = time.time()
    last = _last_update_time.get(game, 0)
    if now - last < max_age_hours * 3600:
        return True  # 刚刚更新过

    conn = get_connection(game)
    latest_db = repo.get_latest_draw_num(conn)
    total = repo.count_results(conn)
    conn.close()

    if latest_db is None:
        # 数据库为空，需要全量拉取
        print(f"[{game}] 数据库为空，自动全量拉取...")
        _do_fetch(game)
        _last_update_time[game] = now
        return True

    # 尝试增量更新
    try:
        fetcher = Fetcher500(game=game)
        all_records = fetcher.fetch_all()
        if not all_records:
            return False

        conn = get_connection(game)
        new_recs = [r for r in all_records if not repo.has_draw_num(conn, r["draw_num"])]
        if new_recs:
            new_recs.reverse()
            ok, fail = repo.insert_many(conn, new_recs, game)
            print(f"[{game}] 自动更新: 新增 {ok} 期")
        conn.close()

        _last_update_time[game] = now
        return True
    except Exception as e:
        print(f"[{game}] 自动更新失败: {e}")
        return False


def _do_fetch(game):
    """全量拉取"""
    conn = get_connection(game)
    fetcher = Fetcher500(game=game)
    records = fetcher.fetch_all()
    if records:
        records.reverse()
        repo.insert_many(conn, records, game)
        print(f"[{game}] 全量拉取 {len(records)} 期")
    conn.close()


def main():
    parser = argparse.ArgumentParser(description="增量更新")
    parser.add_argument("--game", default="ssq", choices=["ssq", "dlt"])
    args = parser.parse_args()
    game = args.game
    name = {'ssq': '双色球', 'dlt': '大乐透'}[game]

    print(f"= {name}数据增量更新 =")
    conn = init_database(game)
    latest_db = repo.get_latest_draw_num(conn)
    total = repo.count_results(conn)
    print(f"数据库: {total} 期, 最新: {latest_db}")
    conn.close()

    fetcher = Fetcher500(game=game)
    all_records = fetcher.fetch_all()
    if not all_records:
        print("❌ 获取失败")
        return

    conn = get_connection(game)
    new_recs = [r for r in all_records if not repo.has_draw_num(conn, r["draw_num"])]
    if not new_recs:
        print("📭 无新数据")
        conn.close()
        return

    new_recs.reverse()
    ok, fail = repo.insert_many(conn, new_recs, game)
    total = repo.count_results(conn)
    latest = repo.get_latest_draw_num(conn)
    print(f"✅ 新增 {ok} 期，共 {total} 期")
    print(f"📅 最新: {latest}")
    conn.close()


if __name__ == "__main__":
    main()
