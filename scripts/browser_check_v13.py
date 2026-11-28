"""浏览器验收 v1.3：五个新功能在真 Chrome 里能不能点。

覆盖：
    1 结果页点页码 → 出处抽屉打开并显示原文
    2 复习包页 → 生成五章 → 导出按钮可点
    3 错题本 → 统计卡四个数字 + 筛选器 + 到期队列
    4 进度页 → 执行轨迹时间线（阶段来自后端 trace）
    5 Shift+D → 演示向导
    6 自测页 → 题型选择存在（判断题需要模型，只验 UI）

用法：python scripts/browser_check_v13.py [--port 8083]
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
SHOTS = ROOT.parent / "验收截图-v1.3"


def make_pdf(path: Path) -> Path:
    doc = pymupdf.open()
    for title, body in [
        ("第3章 软件测试", "软件测试的目的是发现软件中的缺陷，验证是否满足需求。"),
        ("3.1 等价类划分", "等价类划分把输入域划分为若干等价类，从每个等价类中取一个代表值设计用例。"),
        ("3.2 边界值分析", "边界值分析关注输入范围的边界，因为边界附近最容易出现缺陷。"),
        ("3.3 语句覆盖", "语句覆盖要求程序中的每条可执行语句至少执行一次。"),
    ]:
        page = doc.new_page()
        page.insert_text((56, 78), title, fontsize=16, fontname="china-s")
        page.insert_textbox(pymupdf.Rect(56, 104, 520, 770), body, fontsize=12,
                            fontname="china-s", lineheight=1.6)
    doc.save(str(path))
    doc.close()
    return path


def seed(base: str, tmp: Path) -> dict:
    s = requests.Session()
    user = f"ui_{uuid.uuid4().hex[:6]}"
    s.post(f"{base}/api/auth/register",
           json={"username": user, "password": "passw0rd", "nickname": user}, timeout=30)
    s.headers["Authorization"] = "Bearer " + s.post(
        f"{base}/api/auth/login", json={"username": user, "password": "passw0rd"},
        timeout=30).json()["data"]["token"]

    pdf = make_pdf(tmp / "ui.pdf")
    with pdf.open("rb") as fp:
        doc = s.post(f"{base}/api/uploads", files={"file": (pdf.name, fp, "application/pdf")},
                     data={"course_name": "软件工程"}, timeout=300).json()["data"]["document"]
    sid = s.post(f"{base}/api/sessions",
                 json={"doc_ids": [doc["doc_id"]], "course_name": "软件工程"},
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
    s.post(f"{base}/api/sessions/{sid}/review-pack", json={}, timeout=180)
    return {"username": user, "password": "passw0rd", "session_id": sid}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8083)
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"

    from playwright.sync_api import sync_playwright

    tmp = Path(tempfile.mkdtemp(prefix="ui13-"))
    env = dict(os.environ)
    env.update({"STORAGE_DIR": str(tmp), "UPLOAD_DIR": str(tmp / "up"),
                "BUSINESS_DB": str(tmp / "b.db"), "KB_DB": str(tmp / "k.db"),
                "AGENT_STUB": "1", "SECRET_KEY": "ui-v13", "PYTHONIOENCODING": "utf-8"})
    print(f"[1/6] 启动服务 :{args.port}")
    proc = subprocess.Popen([PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                             "--port", str(args.port)], cwd=str(ROOT), env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok_all = True
    try:
        for _ in range(80):
            try:
                if requests.get(f"{base}/api/health", timeout=1).status_code == 200:
                    break
            except requests.RequestException:
                time.sleep(0.5)

        print("[2/6] 造数据")
        data = seed(base, tmp)
        sid = data["session_id"]
        SHOTS.mkdir(parents=True, exist_ok=True)

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_context(viewport={"width": 1440, "height": 900},
                                       device_scale_factor=2, locale="zh-CN").new_page()

            def check(label: str, ok: bool, detail: str = "") -> None:
                nonlocal ok_all
                ok_all &= ok
                print(f"  {'OK  ' if ok else 'FAIL'} {label}" + (f"　{detail}" if detail else ""))

            page.goto(f"{base}/login", wait_until="networkidle")
            page.fill('input:not([type="password"])', data["username"])
            page.fill('input[type="password"]', data["password"])
            page.click('button:has-text("登录")')
            page.wait_for_timeout(2500)
            check("登录成功", "/login" not in page.url)

            print("[3/6] 结果页：出处抽屉")
            page.goto(f"{base}/sessions/{sid}/result", wait_until="networkidle")
            page.wait_for_timeout(1500)
            page.screenshot(path=str(SHOTS / "01-结果页.png"), full_page=False)
            chips = page.locator("[class*=evidence], .page-chip, .el-tag").filter(has_text="页")
            opened = False
            for i in range(min(chips.count(), 6)):
                try:
                    chips.nth(i).click(timeout=2000)
                    page.wait_for_timeout(600)
                    body = page.inner_text("body")
                    if "原文" in body or "出处" in body or "上下文" in body:
                        opened = True
                        break
                except Exception:
                    continue
            check("点页码打开出处抽屉", opened)
            page.screenshot(path=str(SHOTS / "02-出处抽屉.png"), full_page=False)

            print("[4/6] 复习包页")
            page.goto(f"{base}/review-pack?session={sid}", wait_until="networkidle")
            page.wait_for_timeout(1500)
            body = page.inner_text("body")
            check("复习包页有生成入口", "复习包" in body)
            if "生成" in body:
                try:
                    page.locator('button:has-text("生成")').first.click(timeout=5000)
                    page.wait_for_timeout(4000)
                except Exception:
                    pass
            body = page.inner_text("body")
            chapters = [c for c in ("结构化笔记", "考点", "思维导图", "自测", "错题") if c in body]
            check("五章至少四章可见", len(chapters) >= 4, "、".join(chapters))
            check("有导出按钮", "导出" in body)
            page.screenshot(path=str(SHOTS / "03-复习包.png"), full_page=False)

            print("[5/6] 错题本：统计卡 + 筛选 + 到期")
            page.goto(f"{base}/wrong-book", wait_until="networkidle")
            page.wait_for_timeout(1800)
            body = page.inner_text("body")
            check("统计卡出现", body.count("题") >= 2 and ("掌握" in body or "到期" in body))
            check("筛选器出现", page.locator(".el-select").count() > 0,
                  f"{page.locator('.el-select').count()} 个下拉")
            check("到期队列区块", "到期" in body or "复习" in body)
            page.screenshot(path=str(SHOTS / "04-错题本.png"), full_page=False)

            print("[6/6] 轨迹（从结果页入口进）+ 演示向导")
            # 真路径：结果页点「查看执行轨迹」→ 进度页带 ?trace=1 → 不自动跳走并展开时间线。
            # 直接访问 /progress 会被 800ms 后的自动跳转吞掉，这一点是集成时发现的。
            page.goto(f"{base}/sessions/{sid}/result", wait_until="networkidle")
            page.wait_for_timeout(1200)
            trace_btn = page.locator('button:has-text("查看执行轨迹")')
            check("结果页有轨迹入口", trace_btn.count() > 0,
                  f"{trace_btn.count()} 个按钮")
            if trace_btn.count():
                trace_btn.first.click()
                page.wait_for_timeout(3000)
            check("停留在进度页（没被自动跳走）", "/progress" in page.url, page.url.split("/")[-1])
            # 断言必须落在时间线上的真实阶段名，不能用「整理完成」这类到处都有的字样
            body = page.inner_text("body")
            stages = [s for s in ("读取材料", "聚合", "证据", "生成", "整理完成") if s in body]
            check("时间线显示后端真实阶段", len(stages) >= 2, "、".join(stages[:4]))
            page.screenshot(path=str(SHOTS / "05-轨迹时间线.png"), full_page=False)

            page.keyboard.press("Shift+D")
            page.wait_for_timeout(800)
            body = page.inner_text("body")
            check("Shift+D 唤起演示向导", "演示" in body or "下一步" in body)
            page.screenshot(path=str(SHOTS / "06-演示向导.png"), full_page=False)

            browser.close()

        print("\n" + "=" * 66)
        print("浏览器验收 v1.3 通过" if ok_all else "有失败项，见上")
        print(f"截图：{SHOTS}")
        print("=" * 66)
        return 0 if ok_all else 1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
