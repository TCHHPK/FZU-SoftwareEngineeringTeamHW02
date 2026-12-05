"""线上复现智能自测：组卷 → 轮询 → 交卷，把每一步的原始响应打出来。"""

from __future__ import annotations

import json
import sys
import time

import requests

BASE = "http://47.114.55.115:8000"
USER = "demo1203"
PASSWORD = "demo1234"


def main() -> int:
    s = requests.Session()
    r = s.post(f"{BASE}/api/auth/login", json={"username": USER, "password": PASSWORD}, timeout=30)
    if r.status_code != 200:
        print("登录失败", r.status_code, r.text[:200])
        return 1
    s.headers["Authorization"] = "Bearer " + r.json()["data"]["token"]
    print("登录 OK")

    sessions = s.get(f"{BASE}/api/sessions", timeout=30).json()["data"]
    sid = sessions[0]["session_id"]
    print(f"用任务 #{sid}（{sessions[0].get('course_name')}）"

          )

    print("\n[1] 默认参数组卷（不传 question_types）")
    r = s.post(f"{BASE}/api/self-tests", json={"session_id": sid, "question_count": 3}, timeout=60)
    print("    状态码", r.status_code)
    print("    响应", r.text[:300])
    if r.status_code >= 300:
        return 1
    tid = r.json()["data"]["test_id"]

    print("\n[2] 轮询取卷")
    paper = {}
    for i in range(60):
        p = s.get(f"{BASE}/api/self-tests/{tid}", timeout=30)
        paper = p.json().get("data") or {}
        print(f"    {i:>2}s status={paper.get('status')} items={len(paper.get('items') or [])} "
              f"err={paper.get('error_message')!r}")
        if paper.get("status") in {"ready", "failed", "graded"}:
            break
        time.sleep(1)

    if paper.get("status") != "ready":
        print("\n组卷未成功，停止")
        return 1

    print("\n[3] 交卷（全选 A）")
    answers = [{"item_id": it["item_id"], "answer": "A"} for it in paper["items"]]
    r = s.post(f"{BASE}/api/self-tests/{tid}/submit", json={"answers": answers}, timeout=60)
    print("    状态码", r.status_code)
    print("    响应", r.text[:300])

    print("\n[4] 判断题组卷（陈瑀涵新功能）")
    r = s.post(f"{BASE}/api/self-tests",
               json={"session_id": sid, "question_count": 2, "question_types": ["judge"]},
               timeout=60)
    print("    状态码", r.status_code, r.text[:200])
    if r.status_code < 300:
        tid2 = r.json()["data"]["test_id"]
        for i in range(60):
            paper2 = s.get(f"{BASE}/api/self-tests/{tid2}", timeout=30).json().get("data") or {}
            if paper2.get("status") in {"ready", "failed", "graded"}:
                break
            time.sleep(1)
        print(f"    最终 status={paper2.get('status')} err={paper2.get('error_message')!r} "
              f"items={len(paper2.get('items') or [])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
