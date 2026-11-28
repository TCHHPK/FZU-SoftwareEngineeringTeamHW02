"""确认远端 main 上的契约文件是最新版，并列出章玲需要的材料是否齐备。"""

from __future__ import annotations

import subprocess
import sys
from urllib.parse import quote

import requests

REPO = "TCHHPK/FZU-SoftwareEngineeringTeamHW02"


def token() -> str:
    out = subprocess.run(["git", "credential", "fill"],
                         input="protocol=https\nhost=github.com\n\n",
                         capture_output=True, text=True, timeout=30).stdout
    for line in out.splitlines():
        if line.startswith("password="):
            return line[len("password="):]
    raise SystemExit("没取到凭据")


def main() -> int:
    h = {"Authorization": f"Bearer {token()}", "Accept": "application/vnd.github+json"}
    path = "docs/" + quote("契约-v1.3.md")
    r = requests.get(f"https://api.github.com/repos/{REPO}/contents/{path}",
                     headers=h, params={"ref": "main"}, timeout=60)
    if r.status_code != 200:
        print("[失败] 取契约:", r.status_code, r.text[:200])
        return 1
    info = r.json()
    print(f"  契约文件：{info['size']} 字节，sha {info['sha'][:7]}")
    text = requests.get(info["download_url"], timeout=60).text
    checks = [("路由顺序", "路由顺序坑（/due 遮蔽）"),
              ("review-plan", "冲刺计划端点"),
              ("session_traces", "轨迹表说明"),
              ("user_can_access_doc", "chunk 鉴权函数"),
              ("target_count", "A32 新字段"),
              ("fsrs", "fsrs 依赖")]
    for probe, label in checks:
        print(f"  {'OK   ' if probe in text else '缺失 '} {label}")

    commits = requests.get(f"https://api.github.com/repos/{REPO}/commits", headers=h,
                           params={"sha": "main", "per_page": 3}, timeout=60).json()
    print("\n  main 最近提交：")
    for c in commits:
        print(f"    {c['sha'][:7]}  {c['commit']['message'].splitlines()[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
