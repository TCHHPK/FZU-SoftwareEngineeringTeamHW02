"""线上三处 500 排查：日志堆栈、磁盘、模型配置、服务状态。"""

from __future__ import annotations

import sys

import paramiko

HOST, USER, PWD = "47.114.55.115", "root", "FZU!1234"

CMD = r'''
echo "== 服务 =="
systemctl is-active course-note-agent; systemctl status course-note-agent --no-pager -n 0 | head -6
echo
echo "== 磁盘 =="
df -h / | tail -1
echo
echo "== 数据库大小 =="
ls -lh /root/course-note-agent/storage/ 2>/dev/null | tail -5
echo
echo "== .env 关键项（只显示是否有值）=="
cd /root/course-note-agent
for k in LLM_API_KEY LLM_API_KEYS LLM_BASE_URL LLM_MODEL ALLOWED_EXTENSIONS MAX_UPLOAD_MB SECRET_KEY ADMIN_USER; do
  v=$(grep -E "^$k=" .env 2>/dev/null | head -1 | cut -d= -f2-)
  if [ -n "$v" ]; then echo "  $k = [已配置, ${#v} 字符]"; else echo "  $k = [空]"; fi
done
echo
echo "== 最近 40 行错误日志 =="
journalctl -u course-note-agent --no-pager -n 400 2>/dev/null \
  | grep -A6 -iE "Traceback|Error|Exception" | tail -45
'''

def main() -> int:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PWD, timeout=20)
    _, out, err = c.exec_command(CMD, timeout=180)
    print(out.read().decode("utf-8", "ignore"))
    e = err.read().decode("utf-8", "ignore")
    if e.strip():
        print("--- stderr ---\n", e[:800])
    c.close()
    return 0

if __name__ == "__main__":
    sys.exit(main())
