"""上服务器查事实：各账号的任务状态、失败的自测记录、最近的接口报错。"""

from __future__ import annotations

import sys

import paramiko

HOST = "47.114.55.115"
USER = "root"
PWD = "FZU!1234"
REMOTE = "/root/course-note-agent"

SCRIPT = r'''
cd /root/course-note-agent && ./.venv/bin/python - <<'PY'
import sqlite3, json
c = sqlite3.connect('storage/business.db')
c.row_factory = sqlite3.Row
print("== 用户 ==")
for r in c.execute("SELECT user_id, username, role FROM users ORDER BY user_id"):
    print(f"  {r['user_id']:>2} {r['username']:<22} {r['role']}")
print("\n== 每个用户的任务状态 ==")
for r in c.execute("""
    SELECT u.username, s.status, COUNT(*) n
      FROM sessions s JOIN users u ON u.user_id = s.user_id
     GROUP BY u.username, s.status ORDER BY u.username, s.status"""):
    print(f"  {r['username']:<22} {r['status']:<10} {r['n']}")
print("\n== 最近 10 张自测 ==")
for r in c.execute("""SELECT t.test_id, u.username, t.status, t.question_count, t.score,
                             t.error_message
                        FROM self_tests t JOIN users u ON u.user_id=t.user_id
                       ORDER BY t.test_id DESC LIMIT 10"""):
    print(f"  #{r['test_id']:<3} {r['username']:<20} {r['status']:<8} "
          f"q={r['question_count']} score={r['score']} err={r['error_message']!r}")
print("\n== 有多少任务处于 success/partial ==")
row = c.execute("SELECT COUNT(*) FROM sessions WHERE status IN ('success','partial')").fetchone()
print("  可自测任务数:", row[0])
PY

echo "== 最近接口报错（self-test 相关）=="
journalctl -u course-note-agent --since "24 hours ago" --no-pager 2>/dev/null \
  | grep -iE "self.?test|submit|Traceback|ERROR|500 " | tail -25
echo "== 服务状态 =="
systemctl is-active course-note-agent
curl -s -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:8000/api/health
'''


def main() -> int:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, username=USER, password=PWD, timeout=20)
    stdin, stdout, stderr = client.exec_command(SCRIPT, timeout=120)
    out = stdout.read().decode("utf-8", "ignore")
    err = stderr.read().decode("utf-8", "ignore")
    print(out)
    if err.strip():
        print("--- stderr ---")
        print(err[:1500])
    client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
