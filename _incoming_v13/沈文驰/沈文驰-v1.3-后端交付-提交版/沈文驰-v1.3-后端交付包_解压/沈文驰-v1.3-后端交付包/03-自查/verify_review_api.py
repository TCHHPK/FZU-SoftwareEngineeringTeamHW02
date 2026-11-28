"""沈文驰 v1.3.0 后端交付自查（临时脚本，不进仓库）。

覆盖：K1 复习包生成/导出、K2 冲刺计划硬约束、K3 出处鉴权、K4 到期队列与 FSRS 排期。
"""
from __future__ import annotations

import os
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(os.environ.get("CNA_REPO", os.getcwd()))
sys.path.insert(0, str(ROOT))

TMP = tempfile.mkdtemp(prefix="cna-swc-")
os.environ["STORAGE_DIR"] = TMP
os.environ["UPLOAD_DIR"] = str(Path(TMP) / "uploads")
os.environ["BUSINESS_DB"] = str(Path(TMP) / "business.db")
os.environ["KB_DB"] = str(Path(TMP) / "kb.db")
os.environ["AGENT_STUB"] = "1"
os.environ["SECRET_KEY"] = "verify-swc"

import pymupdf  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db.conn import business_db, init_databases  # noqa: E402
from app.main import app  # noqa: E402

init_databases(reset=True)

PAGES = [
    ("第3章 软件测试", "本章讨论软件测试的基本概念与方法。"),
    ("3.1 等价类划分", "等价类划分把输入域划分为若干等价类，从每个等价类中取一个代表值设计用例。"),
    ("3.2 边界值分析", "边界值分析关注输入范围的边界，因为边界附近最容易出现缺陷。"),
    ("3.3 语句覆盖", "语句覆盖要求程序中的每条可执行语句至少执行一次。"),
]

fails: list[str] = []


def check(cond: bool, label: str, detail: str = "") -> None:
    print(f"  {'OK  ' if cond else 'FAIL'} {label}{('　' + str(detail)) if detail else ''}")
    if not cond:
        fails.append(label)


def make_pdf(path: Path) -> Path:
    doc = pymupdf.open()
    for title, body in PAGES:
        page = doc.new_page()
        page.insert_text((60, 80), title, fontsize=16, fontname="china-s")
        page.insert_textbox(pymupdf.Rect(60, 110, 520, 760), body, fontsize=12, fontname="china-s")
    doc.save(str(path))
    doc.close()
    return path


def register(client: TestClient, name: str) -> int:
    r = client.post("/api/auth/register",
                    json={"username": name, "password": "passw0rd", "nickname": name})
    assert r.status_code == 200, r.text
    r = client.post("/api/auth/login", json={"username": name, "password": "passw0rd"})
    assert r.status_code == 200, r.text
    return int(r.json()["data"]["user"]["user_id"])


pdf = make_pdf(Path(TMP) / "demo.pdf")

with TestClient(app) as client:
    print("== 0. 元信息开关 ==")
    meta = client.get("/api/meta").json()["data"]
    check(meta["features"]["review_pack"] is True, "features.review_pack")
    check(meta["features"]["review_plan"] is True, "features.review_plan")
    check(meta["features"]["wrong_schedule"] is True, "features.wrong_schedule")

    print("== 1. 注册 / 上传 / 整理 ==")
    alice = register(client, "swc_alice")
    with pdf.open("rb") as fp:
        up = client.post("/api/uploads", files={"file": (pdf.name, fp, "application/pdf")},
                         data={"course_name": "软件工程"})
    check(up.status_code == 200, "上传解析", up.status_code)
    doc_id = up.json()["data"]["document"]["doc_id"]
    created = client.post("/api/sessions", json={"doc_ids": [doc_id], "course_name": "软件工程"})
    check(created.status_code == 202, "创建整理任务", created.status_code)
    sid = created.json()["data"]["session_id"]
    st = client.get(f"/api/sessions/{sid}").json()["data"]
    check(st["status"] in {"success", "partial"}, "整理完成", st["status"])

    print("== 2. K3 出处原文 ==")
    with business_db() as conn:
        chunk = conn.execute(
            "SELECT chunk_key FROM chunks WHERE doc_id = ? ORDER BY seq LIMIT 1", (doc_id,)
        ).fetchone()
    key = chunk["chunk_key"]
    r = client.get(f"/api/chunks/{key}")
    check(r.status_code == 200 and r.json()["code"] == 0, "取自己的 chunk", r.status_code)
    data = r.json()["data"]
    check(bool(data["text"]) and data["source_file"] == "demo.pdf"
          and "before" in data and "after" in data, "chunk 字段齐", list(data))
    check(client.get("/api/chunks/d999-p9-c9").status_code == 404, "不存在的 chunk 404")
    register(client, "swc_bob")
    check(client.get(f"/api/chunks/{key}").status_code == 404, "越权 chunk 404")
    check(client.post(f"/api/sessions/{sid}/review-pack").status_code == 404,
          "越权 review-pack 404")
    check(client.post(f"/api/sessions/{sid}/review-plan",
                      json={"exam_date": str(date.today() + timedelta(days=5)),
                            "daily_minutes": 60}).status_code == 404,
          "越权 review-plan 404")

    # 回到 alice：重新登录（上面的 register 已切到 bob）
    client.post("/api/auth/login", json={"username": "swc_alice", "password": "passw0rd"})

    print("== 3. K1 复习包 ==")
    r = client.post(f"/api/sessions/{sid}/review-pack")
    check(r.status_code == 200 and r.json()["code"] == 0, "生成复习包", r.status_code)
    pack = r.json()["data"]
    keys = [c["key"] for c in pack["chapters"]]
    check(keys == ["notes", "points", "mindmap", "quiz", "wrong"], "五章顺序", keys)
    check(pack["chapters"][0]["item_count"] > 0, "笔记章非空", pack["chapters"][0])
    check(isinstance(pack["pack_id"], int) and bool(pack["generated_at"]), "pack_id/generated_at")
    pack_id = pack["pack_id"]

    r = client.get(f"/api/review-packs/{pack_id}/export", params={"fmt": "docx"})
    check(r.status_code == 200 and r.content[:2] == b"PK", "导出 docx",
          f"{len(r.content)} bytes")
    disp = r.headers.get("content-disposition", "")
    check("filename*=UTF-8''" in disp and ".docx" in disp, "Content-Disposition", disp[:80])
    check(client.get(f"/api/review-packs/{pack_id}/export", params={"fmt": "md"}).status_code == 400,
          "fmt=md 返回 400")
    check(client.get("/api/review-packs/999999/export").status_code == 404, "不存在 pack 404")

    # 空章：include_mindmap=false 时导图章 empty
    r = client.post(f"/api/sessions/{sid}/review-pack", json={"include_mindmap": False})
    mm = next(c for c in r.json()["data"]["chapters"] if c["key"] == "mindmap")
    check(mm["empty"] is True and mm["item_count"] == 0, "include_mindmap=false 空章", mm)

    # 409：手工插一行 generating
    with business_db() as conn:
        conn.execute(
            "INSERT INTO review_packs (user_id, session_id, status) VALUES (?, ?, 'generating')",
            (alice, sid),
        )
    check(client.post(f"/api/sessions/{sid}/review-pack").status_code == 409,
          "生成中再次请求 409")
    with business_db() as conn:
        conn.execute("DELETE FROM review_packs WHERE status = 'generating'")

    print("== 4. 自测全错 → K4 到期队列 ==")
    r = client.post("/api/self-tests", json={"session_id": sid, "question_count": 3})
    test_id = r.json()["data"]["test_id"]
    for _ in range(40):
        paper = client.get(f"/api/self-tests/{test_id}").json()["data"]
        if paper["status"] == "ready":
            break
    with business_db() as conn:
        rows = conn.execute(
            "SELECT item_id, answer FROM self_test_items WHERE test_id = ?", (test_id,)
        ).fetchall()
    wrong_answers = [{"item_id": int(x["item_id"]),
                      "answer": "A" if x["answer"] != "A" else "B"} for x in rows]
    r = client.post(f"/api/self-tests/{test_id}/submit", json={"answers": wrong_answers})
    check(r.status_code == 200, "交卷", r.status_code)

    r = client.get("/api/wrong-questions/due")
    check(r.status_code == 200, "GET /wrong-questions/due", r.status_code)
    due = r.json()["data"]
    check(due["total"] >= 3 and len(due["items"]) >= 3, "到期队列有条目", due["total"])
    first = due["items"][0]
    for field in ("state", "due_at", "review_count", "is_due"):
        check(field in first, f"due 项含 {field}")
    check(first["is_due"] is True and first["due_at"] is None, "新错题未排期且到期",
          f"{first['state']}/{first['due_at']}")
    check(client.get("/api/wrong-questions").json()["data"]["items"][0]["is_due"] is True,
          "既有列表也新增四字段")

    # 重做一次（答对）→ FSRS 排期，due_at 进入未来，离开今日队列
    wrong_id = int(first["wrong_id"])
    correct = next((x["answer"] for x in rows
                    if int(x["item_id"]) == int(first["source_id"])), "A")
    r = client.post(f"/api/wrong-questions/{wrong_id}/retry", json={"answer": correct})
    check(r.status_code == 200 and r.json()["data"]["is_correct"] is True, "重做答对", r.status_code)
    with business_db() as conn:
        rec = conn.execute(
            "SELECT state, stability, difficulty, due_at, review_count, last_review_at"
            "  FROM wrong_questions WHERE wrong_id = ?", (wrong_id,)).fetchone()
    check(rec["state"] in {"learning", "review", "relearning"}, "FSRS state", rec["state"])
    check(rec["due_at"] and rec["review_count"] == 1 and rec["last_review_at"],
          "FSRS 排期字段", dict(rec))
    due_after = client.get("/api/wrong-questions/due").json()["data"]
    check(all(int(x["wrong_id"]) != wrong_id for x in due_after["items"]),
          "排到未来后离开今日队列", due_after["total"])

    print("== 5. K2 冲刺计划 ==")
    exam = str(date.today() + timedelta(days=10))
    r = client.post(f"/api/sessions/{sid}/review-plan",
                    json={"exam_date": exam, "daily_minutes": 40})
    check(r.status_code == 200 and r.json()["code"] == 0, "生成冲刺计划", r.status_code)
    plan = r.json()["data"]
    check(plan["exam_date"] == exam and plan["weights"]["weakness"] == 0.5, "计划头字段")
    check(len(plan["days"]) > 0, "有排期天", len(plan["days"]))
    ok_days = all(
        len(d["items"]) <= 5 and d["total_minutes"] <= 40
        and all(i["reason"] and i["minutes"] > 0 for i in d["items"])
        for d in plan["days"])
    check(ok_days, "每天≤5项、总时长≤上限、每条带 reason")
    gap_ok = True
    last_seen: dict[str, date] = {}
    for d in plan["days"]:
        day = date.fromisoformat(d["date"])
        for i in d["items"]:
            name = i["knowledge_name"]
            if name in last_seen and (day - last_seen[name]).days < 2:
                gap_ok = False
            last_seen[name] = day
    check(gap_ok, "同一知识点 48 小时不重复")
    past = str(date.today() - timedelta(days=1))
    check(client.post(f"/api/sessions/{sid}/review-plan",
                      json={"exam_date": past, "daily_minutes": 60}).status_code == 400,
          "exam_date 早于今天 400")
    check(client.post(f"/api/sessions/{sid}/review-plan",
                      json={"exam_date": "2026/12/20", "daily_minutes": 60}).status_code == 400,
          "exam_date 格式错误 400")
    check(client.post(f"/api/sessions/{sid}/review-plan",
                      json={"exam_date": exam, "daily_minutes": 0}).status_code == 400,
          "daily_minutes=0 400")

    print("== 6. 鉴权 ==")
check_anon = None
with TestClient(app) as anon:
    check(anon.get("/api/chunks/x").status_code == 401, "未登录 chunk 401")
    check(anon.get("/api/wrong-questions/due").status_code == 401, "未登录 due 401")
    check(anon.post("/api/sessions/1/review-pack").status_code == 401, "未登录 review-pack 401")

print("\n" + "=" * 60)
print("全部通过" if not fails else f"{len(fails)} 项失败：{fails}")
sys.exit(0 if not fails else 1)
