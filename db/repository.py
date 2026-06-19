"""统一数据 CRUD 操作"""

import sqlite3
from typing import Dict, List, Optional, Tuple

from config import get_game_config
from db.schema import get_connection


def _insert_sql(main_count: int, sub_count: int):
    """动态生成 INSERT SQL"""
    main_cols = ', '.join(f'main_{i}' for i in range(1, main_count + 1))
    main_placeholders = ', '.join('?' for _ in range(main_count))
    sub_cols = ', '.join(f'sub_{i}' for i in range(1, sub_count + 1))
    sub_placeholders = ', '.join('?' for _ in range(sub_count))

    all_cols = f'draw_num, draw_date, {main_cols}, {sub_cols}'
    all_placeholders = f'?, ?, {main_placeholders}, {sub_placeholders}'

    return f"""
        INSERT OR IGNORE INTO results
            ({all_cols}, sales, pool,
             first_prize_count, first_prize_amount,
             second_prize_count, second_prize_amount)
        VALUES ({all_placeholders}, ?, ?, ?, ?, ?, ?)
    """


def insert_result(conn: sqlite3.Connection, data: Dict, game='ssq') -> bool:
    """插入一条开奖结果，已存在则忽略"""
    try:
        cfg = get_game_config(game)
        mc, sc = cfg['main_count'], cfg['sub_count']
        sql = _insert_sql(mc, sc)

        values = [data['draw_num'], data['draw_date']]
        values += [data[f'main_{i}'] for i in range(1, mc + 1)]
        values += [data.get(f'sub_{i}') for i in range(1, sc + 1)]
        values += [
            data.get('sales'), data.get('pool'),
            data.get('first_prize_count'), data.get('first_prize_amount'),
            data.get('second_prize_count'), data.get('second_prize_amount'),
        ]

        conn.execute(sql, values)
        conn.commit()
        return True
    except sqlite3.Error as e:
        print(f"  [DB] 插入失败 {data.get('draw_num')}: {e}")
        return False


def insert_many(conn: sqlite3.Connection, records: List[Dict], game='ssq') -> Tuple[int, int]:
    success = 0
    failed = 0
    for rec in records:
        if insert_result(conn, rec, game):
            success += 1
        else:
            failed += 1
    return success, failed


def get_all_results(conn: sqlite3.Connection) -> List[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM results ORDER BY draw_num ASC"
    ).fetchall()


def get_latest_draw_num(conn: sqlite3.Connection) -> Optional[str]:
    row = conn.execute(
        "SELECT draw_num FROM results ORDER BY draw_num DESC LIMIT 1"
    ).fetchone()
    return row["draw_num"] if row else None


def get_result_by_draw_num(conn: sqlite3.Connection, draw_num: str) -> Optional[sqlite3.Row]:
    row = conn.execute(
        "SELECT * FROM results WHERE draw_num = ?", (draw_num,)
    ).fetchone()
    return row


def get_results_in_range(conn: sqlite3.Connection, start: str, end: str) -> List[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM results WHERE draw_num >= ? AND draw_num <= ? ORDER BY draw_num ASC",
        (start, end),
    ).fetchall()


def get_latest_results(conn: sqlite3.Connection, limit: int = 100) -> List[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM results ORDER BY draw_num DESC LIMIT ?", (limit,)
    ).fetchall()


def count_results(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) AS cnt FROM results").fetchone()
    return row["cnt"]


def has_draw_num(conn: sqlite3.Connection, draw_num: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM results WHERE draw_num = ? LIMIT 1", (draw_num,)
    ).fetchone()
    return row is not None
