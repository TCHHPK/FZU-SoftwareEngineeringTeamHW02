"""本地验证「历史自测」：做一张卷 → 刷新页面 → 历史列表里能看到并回看。"""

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
OUT = ROOT.parent / "验收截图-自测排查"


def make_pdf(path: Path) -> Path:
    doc = pymupdf.open()
    for t, b in [("第3章 软件测试", "软件测试的目的是发现缺陷。"),
                 ("3.1 等价类划分", "等价类划分把输入域划分为若干等价类，从每个等价类中取一个代表值。"),
                 ("3.2 边界值分析", "边界值分析关注输入范围的边界。")]:
        page = doc.new_page()
        page.insert_text((56, 78), t, fontsize=16, fontname="china-s")
        page.insert_textbox(pymupdf.Rect(56, 104, 520, 770), b, fontsize=12, fontname="china-s")
    doc.save(str(path))
    doc.close()
    return path


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="hist-"))
    env = dict(os.environ)
    env.update({"STORAGE_DIR": str(tmp), "BUSINESS_DB": str(tmp / "b.db"),
                "KB_DB": str(tmp / "k.db"), "AGENT_STUB": "1", "SECRET_KEY": "hist",
                "PYTHONIOENCODING": "utf-8"})
    port = 8091
    base = f"http://127.0.0.1:{port}"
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
        user = f"hist_{uuid.uuid4().hex[:6]}"
        s.post(f"{base}/api/auth/register",
               json={"username": user, "password": "passw0rd", "nickname": user}, timeout=30)
        s.headers["Authorization"] = "Bearer " + s.post(
            f"{base}/api/auth/login", json={"username": user, "password": "passw0rd"},
            timeout=30).json()["data"]["token"]
        pdf = make_pdf(tmp / "h.pdf")
        with pdf.open("rb") as fp:
            doc = s.post(f"{base}/api/uploads", files={"file": (pdf.name, fp, "application/pdf")},
                         data={"course_name": "软件工程"}, timeout=300).json()["data"]["document"]
        sid = s.post(f"{base}/api/sessions", json={"doc_ids": [doc["doc_id"]],
                                                   "course_name": "软件工程"},
                     timeout=60).json()["data"]["session_id"]
        for _ in range(120):
            st = s.get(f"{base}/api/sessions/{sid}", timeout=30).json()["data"]
            if st["status"] in {"success", "partial", "failed"}:
                break
            time.sleep(1)
        tid = s.post(f"{base}/api/self-tests", json={"session_id": sid, "question_count": 2},
                     timeout=60).json()["data"]["test_id"]
        for _ in range(80):
            paper = s.get(f"{base}/api/self-tests/{tid}", timeout=30).json()["data"]
            if paper["status"] in {"ready", "failed"}:
                break
            time.sleep(1)
        s.post(f"{base}/api/self-tests/{tid}/submit",
               json={"answers": [{"item_id": it["item_id"], "answer": "A"}
                                 for it in paper["items"]]}, timeout=60)
        print(f"已准备账号 {user}，卷子 #{tid} 已判分")

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_context(viewport={"width": 1440, "height": 900},
                                       locale="zh-CN").new_page()
            page.goto(f"{base}/login", wait_until="networkidle")
            page.fill('input:not([type="password"])', user)
            page.fill('input[type="password"]', "passw0rd")
            page.click('button:has-text("登录")')
            page.wait_for_timeout(2000)
            page.goto(f"{base}/self-tests", wait_until="networkidle")
            page.wait_for_timeout(1500)

            body = page.inner_text("body")
            has_history = "历史自测" in body
            print("  历史自测区块：", "有" if has_history else "没有")
            ok &= has_history
            page.screenshot(path=str(OUT / "09-历史自测.png"), full_page=False)

            btn = page.locator('button:has-text("查看")')
            if btn.count():
                btn.first.click()
                page.wait_for_timeout(2000)
                body = page.inner_text("body")
                reopened = "逐题对照" in body and "我的答案" in body
                print("  点查看回到逐题对照：", "是" if reopened else "否")
                ok &= reopened
                page.screenshot(path=str(OUT / "10-历史卷回看.png"), full_page=False)
            else:
                print("  没有查看按钮")
                ok = False
            browser.close()
        print("\n" + ("历史自测验收通过" if ok else "历史自测验收失败"))
        return 0 if ok else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
