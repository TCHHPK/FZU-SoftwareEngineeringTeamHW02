"""生产环境截图 v1.3：结果页抽屉、复习包、错题统计、执行轨迹。"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://47.114.55.115:8000"
USER = sys.argv[1] if len(sys.argv) > 1 else "demo1203"
PASSWORD = sys.argv[2] if len(sys.argv) > 2 else "demo1234"
OUT = Path(r"C:\Users\20378\Desktop\新建文件夹 (2)\验收截图-线上v1.3")
OUT.mkdir(parents=True, exist_ok=True)

import requests  # noqa: E402

s = requests.Session()
r = s.post(f"{BASE}/api/auth/login", json={"username": USER, "password": PASSWORD}, timeout=30)
if r.status_code != 200:
    print("登录失败", r.status_code, r.text[:120])
    raise SystemExit(1)
s.headers["Authorization"] = "Bearer " + r.json()["data"]["token"]
sessions = s.get(f"{BASE}/api/sessions", timeout=30).json()["data"]
sid = sessions[0]["session_id"]
print(f"账号 {USER}，任务 #{sid}，共 {len(sessions)} 个任务")

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_context(viewport={"width": 1440, "height": 900},
                               device_scale_factor=2, locale="zh-CN").new_page()

    page.goto(f"{BASE}/login", wait_until="networkidle")
    page.fill('input:not([type="password"])', USER)
    page.fill('input[type="password"]', PASSWORD)
    page.click('button:has-text("登录")')
    page.wait_for_timeout(2500)
    print("  已登录")

    # 1 结果页 + 抽屉
    page.goto(f"{BASE}/sessions/{sid}/result", wait_until="networkidle")
    page.wait_for_timeout(1500)
    page.screenshot(path=str(OUT / "01-结果页.png"), full_page=False)
    chips = page.locator(".el-tag").filter(has_text="页")
    for i in range(min(chips.count(), 5)):
        try:
            chips.nth(i).click(timeout=2000)
            page.wait_for_timeout(800)
            if "原文" in page.inner_text("body"):
                break
        except Exception:
            continue
    page.screenshot(path=str(OUT / "02-出处抽屉.png"), full_page=False)
    print("  抽屉 OK")

    # 2 复习包
    page.goto(f"{BASE}/review-pack?session={sid}", wait_until="networkidle")
    page.wait_for_timeout(2000)
    try:
        page.locator('button:has-text("生成")').first.click(timeout=4000)
        page.wait_for_timeout(6000)
    except Exception:
        pass
    page.screenshot(path=str(OUT / "03-复习包.png"), full_page=False)
    print("  复习包 OK")

    # 3 错题本统计
    page.goto(f"{BASE}/wrong-book", wait_until="networkidle")
    page.wait_for_timeout(1800)
    page.screenshot(path=str(OUT / "04-错题本统计.png"), full_page=False)
    print("  错题本 OK")

    # 4 轨迹
    page.goto(f"{BASE}/sessions/{sid}/result", wait_until="networkidle")
    page.wait_for_timeout(1000)
    btn = page.locator('button:has-text("查看执行轨迹")')
    if btn.count():
        btn.first.click()
        page.wait_for_timeout(3500)
    page.screenshot(path=str(OUT / "05-执行轨迹.png"), full_page=False)
    print("  轨迹 OK")

    browser.close()

print(f"截图目录：{OUT}")
