"""继续复现：组卷 → 逐题作答 → 交卷 → 逐题对照，抓交卷请求与结果。"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://47.114.55.115:8000"
USER = "demo1203"
PASSWORD = "demo1234"
OUT = Path(r"C:\Users\20378\Desktop\新建文件夹 (2)\验收截图-自测排查")


def main() -> int:
    logs: list[str] = []
    errors: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_context(viewport={"width": 1440, "height": 900},
                                   device_scale_factor=2, locale="zh-CN").new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(f"[{m.type}] {m.text}")
                if m.type == "error" else None)
        page.on("requestfailed", lambda r: logs.append(f"FAILED {r.method} {r.url}"))

        def on_resp(r):
            if "/api/self-tests" in r.url and r.request.method == "POST":
                try:
                    logs.append(f"{r.status} POST {r.url.rsplit('/', 1)[-1]} -> {r.text()[:160]}")
                except Exception:
                    logs.append(f"{r.status} POST {r.url}")

        page.on("response", on_resp)

        page.goto(f"{BASE}/login", wait_until="networkidle")
        page.fill('input:not([type="password"])', USER)
        page.fill('input[type="password"]', PASSWORD)
        page.click('button:has-text("登录")')
        page.wait_for_timeout(2000)

        page.goto(f"{BASE}/self-tests", wait_until="networkidle")
        page.wait_for_timeout(1500)
        page.locator(".el-select").first.click()
        page.wait_for_timeout(600)
        page.locator(".el-select-dropdown__item").first.click()
        page.wait_for_timeout(400)
        page.click('button:has-text("生成自测")')
        page.wait_for_timeout(7000)
        page.screenshot(path=str(OUT / "04-作答前.png"), full_page=False)

        # 逐题选择第一个选项
        for q in range(8):
            radios = page.locator(".el-radio")
            if not radios.count():
                radios = page.locator("[class*=option]")
            if radios.count():
                try:
                    radios.first.click(timeout=2000)
                except Exception:
                    pass
            nxt = page.locator('button:has-text("下一题")')
            if nxt.count() and nxt.first.is_enabled():
                nxt.first.click()
                page.wait_for_timeout(500)
            else:
                break
        page.screenshot(path=str(OUT / "05-作答后.png"), full_page=False)

        body = page.inner_text("body")
        print("作答后是否还有未答：", "已答" in body and "未答" in body)
        print("页面片段：", body[-300:].replace("\n", " | ")[:300])

        # 交卷按钮
        submit = page.locator('button:has-text("交卷")')
        print(f"交卷按钮数量：{submit.count()}")
        if submit.count():
            submit.first.click()
            page.wait_for_timeout(2500)
            # 可能有确认框
            for t in ("确定", "确认", "交卷"):
                dlg = page.locator(f'.el-message-box button:has-text("{t}")')
                if dlg.count():
                    dlg.first.click()
                    page.wait_for_timeout(2500)
                    break
            page.wait_for_timeout(2000)
        page.screenshot(path=str(OUT / "06-交卷后.png"), full_page=False)
        body = page.inner_text("body")
        print("\n=== 交卷后页面 ===")
        print(body[:600].replace("\n", " | "))

        print("\n=== 请求 ===")
        for line in logs[-10:]:
            print("  " + line)
        print("\n=== 前端报错 ===")
        for line in errors[-10:]:
            print("  " + line)
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
