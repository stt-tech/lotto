#!/usr/bin/env python3
"""导出预测数据 → web/data/*.JSON，供前端展示"""
import sys; sys.path.insert(0, ".")
import json
import os
from datetime import datetime
from db.schema import get_connection
from config import ROOT_DIR

WEB_DATA_DIR = ROOT_DIR / "web" / "data"
os.makedirs(WEB_DATA_DIR, exist_ok=True)


def _fetch_latest_of_type(conn, game, ptype):
    """获取指定类型的最新一条预测"""
    row = conn.execute("""
        SELECT p.*, s.draw_num, s.is_official, s.stage_info, s.created_at as session_created
        FROM predictions p
        JOIN prediction_sessions s ON p.session_id = s.id
        WHERE s.game=? AND p.prediction_type=?
        ORDER BY s.created_at DESC LIMIT 1
    """, (game, ptype)).fetchone()
    if not row:
        return None
    row = dict(row)
    try:
        row["main_numbers"] = json.loads(row["main_numbers"]) if row["main_numbers"] else []
        row["sub_numbers"] = json.loads(row["sub_numbers"]) if row["sub_numbers"] else []
    except:
        row["main_numbers"] = []
        row["sub_numbers"] = []
    return row


def _fetch_latest(conn, game):
    """获取各类型最新预测，合并为一个结果"""
    result = {
        "draw_num": "",
        "is_official": False,
        "stage": "",
    }

    # 获取阶段信息（从最新session）
    session = conn.execute("""
        SELECT stage_info, draw_num FROM prediction_sessions
        WHERE game=? ORDER BY created_at DESC LIMIT 1
    """, (game,)).fetchone()
    if session:
        session = dict(session)
        result["draw_num"] = session.get("draw_num", "")
        try:
            result["stage"] = json.loads(session["stage_info"]).get("state", "")
        except:
            pass

    # 各类型最新
    for ptype in ["operator", "coverage_single", "coverage_compound"]:
        p = _fetch_latest_of_type(conn, game, ptype)
        if not p:
            continue

        if ptype == "operator":
            # operator: main_numbers/sub_numbers 是列表的列表
            tickets = []
            for m, s in zip(p.get("main_numbers", []), p.get("sub_numbers", [])):
                tickets.append({"main": m, "sub": s, "opi": p.get("avg_opi")})
            result["operator"] = tickets
            if p.get("avg_opi"):
                result["operator_avg_opi"] = round(p["avg_opi"], 1)

        elif ptype == "coverage_single":
            bets = []
            for m, s in zip(p.get("main_numbers", []), p.get("sub_numbers", [])):
                bets.append({"main": m, "sub": s})
            result["coverage_single"] = {
                "bets": bets,
                "ticket_count": p["ticket_count"],
                "total_cost": p["total_cost"],
            }

        elif ptype == "coverage_compound":
            result["coverage_compound"] = {
                "main": p["main_numbers"][0] if p["main_numbers"] else [],
                "sub": p["sub_numbers"][0] if p["sub_numbers"] else [],
                "ticket_count": p["ticket_count"],
                "total_cost": p["total_cost"],
                "strategy": p.get("strategy_desc", ""),
            }

        result["is_official"] = result["is_official"] or bool(p["is_official"])
        if p.get("draw_num"):
            result["draw_num"] = p["draw_num"]

    return result


def _fetch_status(conn, game):
    """获取当前状态"""
    rows = conn.execute("SELECT * FROM results ORDER BY draw_num DESC LIMIT 1").fetchone()
    if not rows:
        return {"draw_num": "", "stage": "", "pool_yi": 0}
    rows = dict(rows)

    # 获取最新 session 的阶段信息
    session = conn.execute("""
        SELECT stage_info FROM prediction_sessions
        WHERE game=? ORDER BY created_at DESC LIMIT 1
    """, (game,)).fetchone()

    stage = ""
    if session:
        try:
            stage = json.loads(session["stage_info"]).get("state", "")
        except:
            pass

    pool = rows.get("pool") or 0
    pred_count = conn.execute(
        "SELECT COUNT(*) FROM predictions p JOIN prediction_sessions s ON p.session_id = s.id WHERE s.game=?",
        (game,)).fetchone()[0]

    return {
        "draw_num": rows["draw_num"],
        "stage": stage,
        "pool_yi": round(pool / 1e8, 1),
        "prediction_count": pred_count,
    }


def export_all():
    """导出所有游戏的数据"""
    status = {}
    for game in ["ssq", "dlt"]:
        conn = get_connection(game)
        status[game] = _fetch_status(conn, game)
        latest = _fetch_latest(conn, game)
        conn.close()

        if latest:
            path = WEB_DATA_DIR / f"{game}_latest.json"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(latest, f, ensure_ascii=False, indent=2)
            print(f"  ✅ {path}")
        else:
            print(f"  ⚠️  {game}: 无数据")

    # 状态
    status["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(WEB_DATA_DIR / "status.json", "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=2)
    print(f"  ✅ {WEB_DATA_DIR / 'status.json'}")

    # history: 所有已对比的预测
    history = []
    for game in ["ssq", "dlt"]:
        conn = get_connection(game)
        rows = conn.execute("""
            SELECT s.draw_num, s.is_official, p.prediction_type,
                   p.best_prize, p.prize_count, p.total_prize, p.checked_at
            FROM predictions p
            JOIN prediction_sessions s ON p.session_id = s.id
            WHERE p.checked_at IS NOT NULL
            ORDER BY s.draw_num DESC LIMIT 50
        """).fetchall()
        for r in rows:
            r = dict(r)
            r["game"] = game
            r["is_official"] = bool(r["is_official"])
            history.append(r)
        conn.close()

    with open(WEB_DATA_DIR / "history.json", "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)
    print(f"  ✅ {WEB_DATA_DIR / 'history.json'} ({len(history)} 条)")


if __name__ == "__main__":
    export_all()
    print("\n✅ Web 数据导出完成")
