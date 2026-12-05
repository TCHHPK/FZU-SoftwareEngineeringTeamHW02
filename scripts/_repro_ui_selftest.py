"""用 Playwright 在线上复现「智能自测」页面故障，抓控制台与网络。"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://47.114.55.115:8000"
USER = "demo1203"
PASSWORD = "demo1234"
OUT = Path(r"C:\Users\20378\Desktop\新建文件夹 (2)\验收截图-自测排查")
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    errors: list[str] = []
    network: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_context(viewport={"width": 1440, "height": 900},
                                   device_scale_factor=2, locale="zh-CN").new_page()
        page.on("console", lambda m: errors.append(f"[{m.type}] {m.text}") if m.type in
                {"error", "warning"} else None)
        page.on("pageerror", lambda e: errors.append(f"[pageerror] {e}"))
        page.on("response", lambda r: network.append(f"{r.status} {r.request.method} {r.url}")
                if "/api/" in r.url else None)

        page.goto(f"{BASE}/login", wait_until="networkidle")
        page.fill('input:not([type="password"])', USER)
        page.fill('input[type="password"]', PASSWORD)
        page.click('button:has-text("登录")')
        page.wait_for_timeout(2500)

        print("打开 /self-tests")
        page.goto(f"{BASE}/self-tests", wait_until="networkidle")
        page.wait_for_timeout(2000)
        page.screenshot(path=str(OUT / "01-自测页初始.png"), full_page=False)

        body = page.inner_text("body")
        print(f"页面文字片段：{body[:200]!r}")

        # 尝试选择任务
        selects = page.locator(".el-select")
        print(f"下拉框数量：{selects.count()}")
        if selects.count():
            selects.first.click()
            page.wait_for_timeout(800)
            options = page.locator(".el-select-dropdown__item")
            print(f"下拉选项数量：{options.count()}")
            if options.count():
                options.first.click()
                page.wait_for_timeout(500)
        page.screenshot(path=str(OUT / "02-选好任务.png"), full_page=False)

        # 点组卷
        btns = page.locator("button")
        labels = []
        for i in range(min(btns.count(), 12)):
            try:
                labels.append(btns.nth(i).inner_text().strip())
            except Exception:
                labels.append("?")
        print("按钮：", [x for x in labels if x])
        for name in ("生成自测", "开始自测", "组卷", "开始答题"):
            b = page.locator(f'button:has-text("{name}")')
            if b.count():
                print(f"点击「{name}」")
                b.first.click()
                break
        page.wait_for_timeout(6000)
        page.screenshot(path=str(OUT / "03-组卷后.png"), full_page=False)
        body = page.inner_text("body")
        print(f"组卷后页面片段：{body[:400]!r}")

        print("\n=== 网络（/api）===")
        for line in network[-15:]:
            print("  " + line)
        print("\n=== 控制台 ===")
        for line in errors[-15:]:
            print("  " + line)

        browser.close()
    print(f"\n截图：{OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
