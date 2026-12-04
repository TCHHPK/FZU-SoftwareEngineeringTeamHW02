"""线上复现三处故障并立刻抓对应日志。"""

from __future__ import annotations

import io
import sys
import time

import paramiko
import pymupdf
import requests

BASE = "http://47.114.55.115:8000"
HOST, USER, PWD = "47.114.55.115", "root", "FZU!1234"


def pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((56, 78), "数据库技术", fontsize=16, fontname="china-s")
    page.insert_textbox(pymupdf.Rect(56, 104, 520, 770),
                        "数据库技术是研究数据组织、存储与管理的学科。", fontsize=12,
                        fontname="china-s")
    data = doc.tobytes()
    doc.close()
    return data


def main() -> int:
    s = requests.Session()
    r = s.post(f"{BASE}/api/auth/login",
               json={"username": "demo1203", "password": "demo1234"}, timeout=30)
    print("登录:", r.status_code)
    if r.status_code != 200:
        return 1
    s.headers["Authorization"] = "Bearer " + r.json()["data"]["token"]

    print("\n[1] 上传 PDF")
    r = s.post(f"{BASE}/api/uploads",
               files={"file": ("diag.pdf", pdf_bytes(), "application/pdf")},
               data={"course_name": "计算机网络"}, timeout=300)
    print("   ", r.status_code, r.text[:300])

    print("\n[2] 上传 DOCX（用户截图里那种）")
    import docx  # python-docx
    d = docx.Document()
    d.add_paragraph("以太网 MAC 帧格式包含目的地址、源地址、类型与数据字段。")
    buf = io.BytesIO()
    d.save(buf)
    r = s.post(f"{BASE}/api/uploads",
               files={"file": ("mac.docx", buf.getvalue(),
                               "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
               data={"course_name": "计算机网络"}, timeout=300)
    print("   ", r.status_code, r.text[:300])

    print("\n[3] 问答")
    r = s.post(f"{BASE}/api/chat/ask",
               json={"question": "数据库技术是什么"}, timeout=180)
    print("   ", r.status_code, r.text[:300])

    print("\n[4] 自测（单选）")
    sessions = s.get(f"{BASE}/api/sessions", timeout=30).json()["data"]
    sid = sessions[0]["session_id"]
    r = s.post(f"{BASE}/api/self-tests",
               json={"session_id": sid, "question_count": 2}, timeout=60)
    print("   组卷", r.status_code, r.text[:200])
    if r.status_code < 300:
        tid = r.json()["data"]["test_id"]
        for _ in range(40):
            p = s.get(f"{BASE}/api/self-tests/{tid}", timeout=30).json()["data"]
            if p["status"] in {"ready", "failed"}:
                break
            time.sleep(1)
        print("   最终", p["status"], "题数", len(p.get("items") or []),
              "err", repr(p.get("error_message")))

    time.sleep(2)
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, username=USER, password=PWD, timeout=20)
    _, out, _ = client.exec_command(
        "journalctl -u course-note-agent --since '4 min ago' --no-pager | tail -60", timeout=60)
    log = out.read().decode("utf-8", "ignore")
    client.close()
    print("\n=== 对应日志 ===")
    print(log[-2500:] if log else "（无日志）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
