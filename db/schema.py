"""统一数据库建表 — ball_1~ball_6 + sub_1~sub_2 通用列名 + 预测存储"""

import sqlite3
import uuid
from datetime import datetime
from typing import Optional

from config import get_game_config, DATA_DIR


# ═══════════════════════════════════════════
# 开奖结果表
# ═══════════════════════════════════════════

CREATE_RESULTS_TABLE = """
CREATE TABLE IF NOT EXISTS results (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    draw_num   TEXT  NOT NULL UNIQUE,
    draw_date  TEXT  NOT NULL,
    main_1     INT   NOT NULL,
    main_2     INT   NOT NULL,
    main_3     INT   NOT NULL,
    main_4     INT   NOT NULL,
    main_5     INT   NOT NULL,
    main_6     INT,
    sub_1      INT   NOT NULL,
    sub_2      INT,
    sales      BIGINT,
    pool       BIGINT,
    first_prize_count   INT,
    first_prize_amount  BIGINT,
    second_prize_count  INT,
    second_prize_amount BIGINT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""

CREATE_INDEX_DRAW_NUM = "CREATE INDEX IF NOT EXISTS idx_draw_num ON results(draw_num)"
CREATE_INDEX_DRAW_DATE = "CREATE INDEX IF NOT EXISTS idx_draw_date ON results(draw_date)"

CREATE_ANALYSIS_TABLE = """
CREATE TABLE IF NOT EXISTS analysis_cache (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    cache_key   TEXT  NOT NULL UNIQUE,
    params      TEXT,
    result      TEXT  NOT NULL,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""

# ═══════════════════════════════════════════
# 预测存储表（ADR-001）
# ═══════════════════════════════════════════

CREATE_PREDICTION_SESSIONS_TABLE = """
CREATE TABLE IF NOT EXISTS prediction_sessions (
    id            TEXT PRIMARY KEY,              -- UUID
    game          TEXT NOT NULL,                 -- 'ssq' / 'dlt'
    draw_num      TEXT NOT NULL,                 -- 期号
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_official   INTEGER DEFAULT 0,             -- 0=测试 1=正式
    notes         TEXT,                          -- 备注
    git_commit    TEXT,                          -- 代码版本
    parameters    TEXT,                          -- 全局参数JSON
    stage_info    TEXT                           -- 运营阶段JSON
)
"""

CREATE_PREDICTIONS_TABLE = """
CREATE TABLE IF NOT EXISTS predictions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      TEXT NOT NULL,
    prediction_type TEXT NOT NULL,               -- 'operator' / 'coverage_single' / 'coverage_compound'
    main_numbers    TEXT NOT NULL,                -- JSON
    sub_numbers     TEXT NOT NULL,                -- JSON
    ticket_count    INTEGER,
    total_cost      REAL,
    avg_opi         REAL,
    opi_breakdown   TEXT,
    strategy_desc   TEXT,
    strategy_params TEXT,

    -- 实际结果（开奖后回填）
    actual_main     TEXT,
    actual_sub      TEXT,
    match_detail    TEXT,
    best_prize      TEXT,
    prize_count     INTEGER DEFAULT 0,
    total_prize     REAL DEFAULT 0,

    checked_at      TIMESTAMP,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES prediction_sessions(id)
)
"""

CREATE_INDEX_PRED_SESSION = "CREATE INDEX IF NOT EXISTS idx_pred_session ON predictions(session_id)"
CREATE_INDEX_PRED_RESULT = "CREATE INDEX IF NOT EXISTS idx_pred_result ON predictions(prediction_type, checked_at)"


def init_database(game='ssq'):
    """初始化数据库，创建所有表和索引"""
    cfg = get_game_config(game)
    db_path = cfg['db_path']
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute(CREATE_RESULTS_TABLE)
    conn.execute(CREATE_INDEX_DRAW_NUM)
    conn.execute(CREATE_INDEX_DRAW_DATE)
    conn.execute(CREATE_ANALYSIS_TABLE)
    conn.execute(CREATE_PREDICTION_SESSIONS_TABLE)
    conn.execute(CREATE_PREDICTIONS_TABLE)
    conn.execute(CREATE_INDEX_PRED_SESSION)
    conn.execute(CREATE_INDEX_PRED_RESULT)
    conn.commit()
    return conn


def get_connection(game='ssq'):
    """获取数据库连接"""
    cfg = get_game_config(game)
    conn = sqlite3.connect(cfg['db_path'])
    conn.row_factory = sqlite3.Row
    return conn


def get_db_path(game='ssq'):
    cfg = get_game_config(game)
    return cfg['db_path']


# ═══════════════════════════════════════════
# Session 工具
# ═══════════════════════════════════════════

def create_session(game: str, draw_num: str, is_official: bool = False,
                   notes: str = "", parameters: str = "",
                   stage_info: str = "") -> str:
    """创建一次预测会话，返回 session_id"""
    session_id = str(uuid.uuid4())[:8]  # 简短UUID
    conn = get_connection(game)
    conn.execute(
        "INSERT INTO prediction_sessions (id, game, draw_num, is_official, notes, parameters, stage_info) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (session_id, game, draw_num, 1 if is_official else 0, notes, parameters, stage_info))
    conn.commit()
    conn.close()
    return session_id


def save_prediction(conn: sqlite3.Connection, session_id: str,
                    prediction_type: str, main_numbers: list, sub_numbers: list,
                    ticket_count: int = None, total_cost: float = None,
                    avg_opi: float = None, opi_breakdown: str = None,
                    strategy_desc: str = None, strategy_params: str = None):
    """保存一条预测结果"""
    import json
    conn.execute(
        """INSERT INTO predictions
           (session_id, prediction_type, main_numbers, sub_numbers,
            ticket_count, total_cost, avg_opi, opi_breakdown,
            strategy_desc, strategy_params)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (session_id, prediction_type,
         json.dumps(main_numbers), json.dumps(sub_numbers),
         ticket_count, total_cost, avg_opi, opi_breakdown,
         strategy_desc, strategy_params))
    conn.commit()
