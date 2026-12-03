"""B02 验收：计划任务可勾选，刷新后状态保留。"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import pymupdf
import requests
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="b02-"))
    env = dict(os.environ)
    env.update({"STORAGE_DIR": str(tmp), "BUSINESS_DB": str(tmp / "b.db"),
                "KB_DB": str(tmp / "k.db"), "AGENT_STUB": "1", "SECRET_KEY": "b02",
                "PYTHONIOENCODING": "utf-8"})
    port, base = 8095, "http://127.0.0.1:8095"
    proc = subprocess.Popen([PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                             "--port", str(port)], cwd=str(ROOT), env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok = True
    try:
        for _ in range(80):
            try:
                if requests.get(f"{base}/api/health", timeout=1).status_code == 200:
                    break
            except requests.RequestException:
                time.sleep(0.5)

        s = requests.Session()
        user = f"b02_{uuid.uuid4().hex[:6]}"
        s.post(f"{base}/api/auth/register",
               json={"username": user, "password": "passw0rd", "nickname": user}, timeout=30)
        s.headers["Authorization"] = "Bearer " + s.post(
            f"{base}/api/auth/login", json={"username": user, "password": "passw0rd"},
            timeout=30).json()["data"]["token"]
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((56, 78), "第3章 软件测试", fontsize=16, fontname="china-s")
        page.insert_textbox(pymupdf.Rect(56, 104, 520, 770),
                            "等价类划分把输入域划分为若干等价类。边界值分析关注边界。",
                            fontsize=12, fontname="china-s")
        pdf = tmp / "a.pdf"
        doc.save(str(pdf)); doc.close()
        with pdf.open("rb") as fp:
            d = s.post(f"{base}/api/uploads", files={"file": (pdf.name, fp, "application/pdf")},
                       data={"course_name": "软件工程"}, timeout=300).json()["data"]["document"]
        sid = s.post(f"{base}/api/sessions", json={"doc_ids": [d["doc_id"]],
                                                   "course_name": "软件工程"},
                     timeout=60).json()["data"]["session_id"]
        for _ in range(120):
            if s.get(f"{base}/api/sessions/{sid}", timeout=30).json()["data"]["status"] in \
                    {"success", "partial", "failed"}:
                break
            time.sleep(1)

        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome", headless=True)
            pg = b.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN").new_page()
            pg.goto(f"{base}/login", wait_until="networkidle")
            pg.fill('input:not([type="password"])', user)
            pg.fill('input[type="password"]', "passw0rd")
            pg.click('button:has-text("登录")'); pg.wait_for_timeout(2000)
            pg.goto(f"{base}/review-pack?session={sid}", wait_until="networkidle")
            pg.wait_for_timeout(1200)
            # 切到「冲刺计划」页签，填考试日期，再点计划卡里的「生成计划」
            pg.locator('.el-tabs__item:has-text("冲刺计划")').first.click()
            pg.wait_for_timeout(600)
            date_input = pg.locator('.plan-form input').first
            date_input.fill('2026-12-20')
            date_input.press('Enter')
            pg.wait_for_timeout(500)
            pg.locator('.plan-form button:has-text("生成计划")').first.click()
            pg.wait_for_timeout(4000)
            body = pg.inner_text('body')
            print('  页面片段：', body[body.find('冲刺计划'):][:220].replace(chr(10),' | '))
            boxes = pg.locator(".plan-item .el-checkbox")
            print(f"  勾选框数量：{boxes.count()}")
            ok &= boxes.count() > 0
            if boxes.count():
                boxes.first.click()
                pg.wait_for_timeout(500)
                pg.reload(wait_until="networkidle")
                pg.wait_for_timeout(1500)
                # 计划本身不落库，刷新后需重新生成，再检查勾选是否还在
                pg.locator('.el-tabs__item:has-text("冲刺计划")').first.click()
                pg.wait_for_timeout(500)
                di = pg.locator('.plan-form input').first
                di.fill('2026-12-20'); di.press('Enter'); pg.wait_for_timeout(400)
                pg.locator('.plan-form button:has-text("生成计划")').first.click()
                pg.wait_for_timeout(4000)
                checked = pg.locator(".plan-item .el-checkbox.is-checked").count()
                print(f"  刷新后仍勾选：{checked}")
                ok &= checked >= 1
            b.close()
        print("B02 验收通过" if ok else "B02 验收失败")
        return 0 if ok else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
