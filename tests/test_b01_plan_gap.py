"""B01 回归：冲刺计划不许静默缺日。

材料只有 2 个知识点时，过去的实现会因为「48 小时不重复」与「最后两天只排高频」
把多天排空，并且 `if picked:` 直接丢掉这些日期——用户看到日期跳号且没有说明。
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.conn import business_db, init_databases  # noqa: E402
from app.services import review_plan  # noqa: E402


def _seed(conn, knowledge_points: int = 2) -> tuple[int, int]:
    conn.execute("INSERT INTO users (username, password_hash, nickname, role) "
                 "VALUES ('b01', 'x', 'b01', 'student')")
    uid = int(conn.execute("SELECT user_id FROM users WHERE username='b01'").fetchone()[0])
    conn.execute("INSERT INTO sessions (user_id, course_name, source_file, status) "
                 "VALUES (?, '软工', 'a.pdf', 'success')", (uid,))
    sid = int(conn.execute("SELECT session_id FROM sessions ORDER BY session_id DESC LIMIT 1")
              .fetchone()[0])
    from app.db import repo_business as repo
    repo.save_note(conn, user_id=uid, session_id=sid, course_name='软工',
                   content_type='note', content='x')
    nid = int(conn.execute("SELECT note_id FROM notes ORDER BY note_id DESC LIMIT 1").fetchone()[0])
    repo.save_note_items(conn, nid, [
        {'name': f'知识点{i}', 'definition': '定义', 'evidence': [], 'importance': 5}
        for i in range(knowledge_points)])
    return uid, sid


def test_plan_days_are_continuous() -> None:
    init_databases()          # 单独跑这个文件时先确保建表
    with business_db() as conn:
        uid, sid = _seed(conn)
        exam = date.today() + timedelta(days=5)
        plan = review_plan.build_plan(conn, user_id=uid, session_id=sid,
                                      exam_date=exam.isoformat(), daily_minutes=60)
    got = [d["date"] for d in plan["days"]]
    expected = [(date.today() + timedelta(days=i)).isoformat()
                for i in range((exam - date.today()).days)]
    assert got == expected, f"日期不连续：期望 {expected}，实际 {got}"
    # 稀疏材料必然触发降级，必须给出说明而不是静默
    assert plan["degraded_days"] >= 1
    notes = [d.get("note") for d in plan["days"] if d.get("note")]
    assert notes, "降级天必须带说明"
    for day in plan["days"]:
        assert len(day["items"]) <= review_plan.MAX_ITEMS_PER_DAY
        for item in day["items"]:
            assert item["reason"], "每条任务都要有理由"


if __name__ == "__main__":
    test_plan_days_are_continuous()
    print("B01 回归通过")
