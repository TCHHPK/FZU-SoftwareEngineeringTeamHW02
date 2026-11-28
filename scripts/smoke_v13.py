"""v1.3 六个新端点的 HTTP 冒烟（占位实现，不调用真实模型）。

覆盖契约里的每条：
    POST /sessions/{id}/review-pack      五章结构、空章标记
    GET  /review-packs/{id}/export       docx 非空
    POST /sessions/{id}/review-plan      连续任务表、每条带 reason
    GET  /wrong-questions/due            到期队列字段
    GET  /chunks/{key}                   出处原文 + 上下文 + 越权 404
    GET  /sessions/{id}/trace            轨迹事件 ≥6 条

用法：python scripts/smoke_v13.py [--port 8082]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import pymupdf
import requests

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
PASS, FAIL = [], []


def check(label: str, ok: bool, detail: str = "") -> None:
    (PASS if ok else FAIL).append(label)
    print(f"  {'OK  ' if ok else 'FAIL'} {label}" + (f"　{detail}" if detail else ""))


def make_pdf(path: Path) -> Path:
    doc = pymupdf.open()
    pages = [
        ("第3章 软件测试", "软件测试的目的是发现软件中的缺陷。等价类划分把输入域划分为若干等价类。"),
        ("3.1 等价类划分", "等价类划分从每个等价类中取一个代表值设计用例，有效与无效都要覆盖。"),
        ("3.2 边界值分析", "边界值分析关注输入范围的边界，边界附近最容易出现缺陷。"),
        ("3.3 语句覆盖", "语句覆盖要求程序中的每条可执行语句至少执行一次。"),
        ("第4章 需求工程", "需求工程包括需求获取、分析、规约、验证与需求管理五个活动。"),
    ]
    for title, body in pages:
        page = doc.new_page()
        page.insert_text((56, 78), title, fontsize=16, fontname="china-s")
        page.insert_textbox(pymupdf.Rect(56, 104, 520, 770), body, fontsize=12,
                            fontname="china-s", lineheight=1.6)
    doc.save(str(path))
    doc.close()
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8082)
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"

    tmp = Path(tempfile.mkdtemp(prefix="smoke13-"))
    env = dict(os.environ)
    env.update({
        "STORAGE_DIR": str(tmp), "UPLOAD_DIR": str(tmp / "uploads"),
        "BUSINESS_DB": str(tmp / "business.db"), "KB_DB": str(tmp / "kb.db"),
        "AGENT_STUB": "1", "SECRET_KEY": "smoke-v13", "PYTHONIOENCODING": "utf-8",
    })
    print(f"[1/7] 启动服务 :{args.port}")
    proc = subprocess.Popen([PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                             "--port", str(args.port)], cwd=str(ROOT), env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            try:
                if requests.get(f"{base}/api/health", timeout=1).status_code == 200:
                    break
            except requests.RequestException:
                time.sleep(0.5)

        s = requests.Session()
        user = f"v13_{uuid.uuid4().hex[:6]}"
        s.post(f"{base}/api/auth/register",
               json={"username": user, "password": "passw0rd", "nickname": user},
               timeout=30).raise_for_status()
        s.headers["Authorization"] = "Bearer " + s.post(
            f"{base}/api/auth/login",
            json={"username": user, "password": "passw0rd"}, timeout=30
        ).json()["data"]["token"]

        print("[2/7] 造基础数据：上传 → 整理 → 导图 → 自测（含错题）")
        pdf = make_pdf(tmp / "v13.pdf")
        with pdf.open("rb") as fp:
            up = s.post(f"{base}/api/uploads", files={"file": (pdf.name, fp, "application/pdf")},
                        data={"course_name": "软件工程"}, timeout=300).json()["data"]["document"]
        sid = s.post(f"{base}/api/sessions",
                     json={"doc_ids": [up["doc_id"]], "course_name": "软件工程"},
                     timeout=60).json()["data"]["session_id"]
        for _ in range(120):
            st = s.get(f"{base}/api/sessions/{sid}", timeout=30).json()["data"]
            if st["status"] in {"success", "partial", "failed"}:
                break
            time.sleep(1)
        s.post(f"{base}/api/sessions/{sid}/mindmap/build", timeout=120)
        tid = s.post(f"{base}/api/self-tests",
                     json={"session_id": sid, "question_count": 3}, timeout=60).json()["data"]["test_id"]
        paper = {}
        for _ in range(80):
            paper = s.get(f"{base}/api/self-tests/{tid}", timeout=30).json()["data"]
            if paper["status"] in {"ready", "failed"}:
                break
            time.sleep(1)
        if paper.get("items"):
            s.post(f"{base}/api/self-tests/{tid}/submit",
                   json={"answers": [{"item_id": it["item_id"], "answer": "D"}
                                     for it in paper["items"]]}, timeout=60)
        print(f"      session={sid} test={tid} 状态={st['status']}")

        print("[3/7] 复习包：生成 + 五章结构")
        r = s.post(f"{base}/api/sessions/{sid}/review-pack", json={}, timeout=180)
        check("生成复习包 200", r.status_code == 200, f"HTTP {r.status_code} {r.text[:120]}")
        pack = r.json().get("data") or {} if r.status_code == 200 else {}
        chapters = pack.get("chapters") or []
        check("chapters 五章", len(chapters) == 5,
              "、".join(f"{c.get('key')}({c.get('item_count')})" for c in chapters))
        empty = [c["key"] for c in chapters if c.get("empty")]
        print(f"      空章：{empty or '无'}")
        pack_id = pack.get("pack_id")

        print("[4/7] 复习包导出 docx")
        r = s.get(f"{base}/api/review-packs/{pack_id}/export", params={"fmt": "docx"}, timeout=180)
        check("导出 docx", r.status_code == 200 and len(r.content) > 5000,
              f"{r.status_code}，{len(r.content)} 字节")

        print("[5/7] 冲刺计划")
        exam = (time.localtime())
        exam_date = time.strftime("%Y-%m-%d", time.localtime(time.time() + 14 * 86400))
        r = s.post(f"{base}/api/sessions/{sid}/review-plan",
                   json={"exam_date": exam_date, "daily_minutes": 60}, timeout=120)
        check("生成计划 200", r.status_code == 200, f"HTTP {r.status_code} {r.text[:120]}")
        plan = r.json().get("data") or {} if r.status_code == 200 else {}
        days = plan.get("days") or []
        check("有连续任务表", len(days) > 0, f"{len(days)} 天")
        if days:
            items = [i for d in days for i in d.get("items") or []]
            check("每条任务带 reason", all(i.get("reason") for i in items), f"{len(items)} 条任务")
            per_day = [len(d.get("items") or []) for d in days]
            check("每天不超过 5 项", max(per_day) <= 5, f"最多 {max(per_day)} 项")

        print("[6/7] 到期队列 + 出处原文 + 执行轨迹")
        r = s.get(f"{base}/api/wrong-questions/due", params={"limit": 20}, timeout=60)
        check("到期队列 200", r.status_code == 200, f"HTTP {r.status_code}")
        due = r.json().get("data") or {} if r.status_code == 200 else {}
        items = due.get("items") or []
        check("队列字段齐全", all("is_due" in i and "state" in i for i in items),
              f"{len(items)} 条")

        tree = s.get(f"{base}/api/sessions/{sid}/mindmap", timeout=60).json()["data"]
        key = next((n["evidence_chunk_key"] for n in tree.get("nodes") or []
                    if n.get("level") == 3 and n.get("evidence_chunk_key")), "")
        r = s.get(f"{base}/api/chunks/{key}", timeout=60)
        check("出处原文 200", r.status_code == 200 and key, f"key={key} HTTP {r.status_code}")
        chunk = r.json().get("data") or {} if r.status_code == 200 else {}
        check("含上下文与页码", bool(chunk.get("text")) and "before" in chunk and "after" in chunk,
              f"page={chunk.get('page_num')}")

        r = s.get(f"{base}/api/sessions/{sid}/trace", timeout=60)
        check("轨迹 200", r.status_code == 200, f"HTTP {r.status_code}")
        traces = (r.json().get("data") or {}).get("items") or [] if r.status_code == 200 else []
        check("轨迹 ≥6 条", len(traces) >= 6, f"{len(traces)} 条：" +
              "、".join(str(t.get("stage")) for t in traces[:6]))

        print("[7/7] 越权：chunk 与轨迹都要 404")
        other = requests.Session()
        user2 = f"v13b_{uuid.uuid4().hex[:6]}"
        other.post(f"{base}/api/auth/register",
                   json={"username": user2, "password": "passw0rd", "nickname": user2}, timeout=30)
        other.headers["Authorization"] = "Bearer " + other.post(
            f"{base}/api/auth/login",
            json={"username": user2, "password": "passw0rd"}, timeout=30
        ).json()["data"]["token"]
        check("他人 chunk → 404", other.get(f"{base}/api/chunks/{key}", timeout=30).status_code == 404)
        check("他人轨迹 → 404",
              other.get(f"{base}/api/sessions/{sid}/trace", timeout=30).status_code == 404)

        print("\n" + "=" * 66)
        print(f"通过 {len(PASS)} 项，失败 {len(FAIL)} 项")
        if FAIL:
            print("失败：" + "、".join(FAIL))
        print("=" * 66)
        return 0 if not FAIL else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
