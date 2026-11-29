"""复现两个最可能的「用不了」场景：
    A 新账号、没有任何已完成任务时，点「生成自测」会怎样
    B 只勾「判断题」组卷，能否成功（后端无模型时会不会 409）
"""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

BASE = "http://47.114.55.115:8000"
OUT = Path(r"C:\Users\20378\Desktop\新建文件夹 (2)\验收截图-自测排查")
OUT.mkdir(parents=True, exist_ok=True)


def fresh_account() -> tuple[str, str]:
    name = f"fresh_{uuid.uuid4().hex[:6]}"
    r = requests.post(f"{BASE}/api/auth/register",
                      json={"username": name, "password": "passw0rd", "nickname": "新同学"},
                      timeout=30)
    print(f"  注册新账号 {name}: {r.status_code}")
    return name, "passw0rd"


def main() -> int:
    print("[A] 新账号（无历史任务）")
    user, pwd = fresh_account()
    logs: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
        page = ctx.new_page()
        page.on("response", lambda r: logs.append(f"{r.status_code} {r.request.method} {r.url}")
                if "/api/self-tests" in r.url else None)

        page.goto(f"{BASE}/login", wait_until="networkidle")
        page.fill('input:not([type="password"])', user)
        page.fill('input[type="password"]', pwd)
        page.click('button:has-text("登录")')
        page.wait_for_timeout(2500)
        page.goto(f"{BASE}/self-tests", wait_until="networkidle")
        page.wait_for_timeout(1500)
        page.screenshot(path=str(OUT / "07-新账号自测页.png"), full_page=False)
        body = page.inner_text("body")
        print("  页面：", body.replace("\n", " | ")[:260])

        page.click('button:has-text("生成自测")')
        page.wait_for_timeout(2500)
        body = page.inner_text("body")
        tips = [t for t in ("请先", "请选择", "没有", "失败", "任务") if t in body]
        print("  点生成后提示：", tips, "| 页面尾部：", body[-180:].replace("\n", " | "))
        page.screenshot(path=str(OUT / "08-新账号点生成.png"), full_page=False)
        print("  请求：", logs or "无 self-tests 请求（前端就拦住了）")
        browser.close()

    print("\n[B] 判断题路径（demo1203 有任务）")
    s = requests.Session()
    r = s.post(f"{BASE}/api/auth/login",
               json={"username": "demo1203", "password": "demo1234"}, timeout=30)
    s.headers["Authorization"] = "Bearer " + r.json()["data"]["token"]
    sid = s.get(f"{BASE}/api/sessions", timeout=30).json()["data"][0]["session_id"]
    r = s.post(f"{BASE}/api/self-tests",
               json={"session_id": sid, "question_count": 2, "question_types": ["judge"]},
               timeout=60)
    print("  组卷：", r.status_code, r.text[:120])
    if r.status_code < 300:
        tid = r.json()["data"]["test_id"]
        import time
        for _ in range(60):
            paper = s.get(f"{BASE}/api/self-tests/{tid}", timeout=30).json()["data"]
            if paper["status"] in {"ready", "failed"}:
                break
            time.sleep(1)
        print("  结果：", paper["status"], "题数", len(paper.get("items") or []),
              "err", repr(paper.get("error_message")))
        for it in (paper.get("items") or [])[:2]:
            print("    -", it["question_type"], "|", it["stem"][:36], "|", it["options"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
