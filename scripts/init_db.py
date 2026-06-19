#!/usr/bin/env python3
"""初始化数据库"""
import sys; sys.path.insert(0, ".")
import argparse
from db.schema import init_database, get_connection

def main():
    parser = argparse.ArgumentParser(description="初始化数据库")
    parser.add_argument("--game", default="ssq", choices=["ssq", "dlt"])
    args = parser.parse_args()

    game = args.game
    conn = init_database(game)
    cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]
    print(f"[{game}] 已创建表: {', '.join(tables)}")
    conn.close()

if __name__ == "__main__":
    main()
