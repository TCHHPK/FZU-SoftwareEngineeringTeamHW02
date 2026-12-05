"""逐个检查服务器上的模型 key：数量、掩码、DeepSeek 账户余额。"""

from __future__ import annotations

import json
import sys

import paramiko

HOST, USER, PWD = "47.114.55.115", "root", "FZU!1234"

CMD = r'''
cd /root/course-note-agent
./.venv/bin/python - <<'PY'
import os, json, urllib.request, re

def load_env(path=".env"):
    env = {}
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.split("#")[0].strip()
    return env

env = load_env()
raw = env.get("LLM_API_KEYS") or env.get("LLM_API_KEY") or ""
keys = [k.strip() for k in re.split(r"[,\s]+", raw) if k.strip()]
base = env.get("LLM_BASE_URL", "https://api.deepseek.com")
print(f"key 数量: {len(keys)}，base: {base}")
for i, k in enumerate(keys, 1):
    mask = k[:6] + "…" + k[-4:] if len(k) > 12 else k
    url = base.rstrip("/") + "/user/balance"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {k}"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode())
        infos = data.get("balance_infos") or []
        total = sum(float(x.get("total_balance", 0)) for x in infos)
        print(f"  key{i} {mask}: 可用={data.get('is_available')} 余额={total} {infos[0].get('currency','') if infos else ''}")
    except Exception as exc:
        print(f"  key{i} {mask}: 查询失败 {type(exc).__name__}: {str(exc)[:80]}")
PY
'''


def main() -> int:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PWD, timeout=20)
    _, out, err = c.exec_command(CMD, timeout=120)
    print(out.read().decode("utf-8", "ignore"))
    e = err.read().decode("utf-8", "ignore")
    if e.strip():
        print("--- stderr ---\n", e[:600])
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
