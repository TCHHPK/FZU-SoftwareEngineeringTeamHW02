"""把工具提交合进 main（复用 PR 流程，UTF-8 安全）。"""

from __future__ import annotations

import json
import subprocess
import sys

import requests

REPO = "TCHHPK/FZU-SoftwareEngineeringTeamHW02"
HEAD = "feature/backend-core-xzr"
TITLE = "feat(工具): 一键门禁、契约校验、预合并检查、演示数据、上线核验"

BODY = """## 这次补的是什么

12.02 / 12.03 要用的工具，趁现在做掉，避免当天现补。

| 脚本 | 用途 | 现状 |
| --- | --- | --- |
| `gate.py` | pytest → e2e → 学习闭环 → 契约一致性，一条命令 | 约 16s 全过 |
| `check_contract.py` | 6 端点实现进度、8 条字段承诺、路由遮蔽检查 | 0/6 待交付，字段全落实 |
| `premerge_check.py` | 按归属表检查分支越界 | 已实测抓出越界 |
| `seed_demo.py` | 造演示数据（账号/课件/任务/导图/错题） | 占位实现下跑通 |
| `verify_release.py` | 12.03 上线核验八项 | 对线上 v1.2 基线通过 |
| `verify_migration_003.py` | 老库升级验证 | 两轮幂等通过 |
| `deploy_remote.py`（加固） | 迁移后校验 + 服务未起自动回滚 | 已内置 |

## 两个发现（值得写进博客）

1. **路由遮蔽**：`GET /api/wrong-questions/due` 会先命中 `/{wrong_id}`，登录后返回 422
   （`Input should be a valid integer`）。已实测确认，并写进契约 3.4：新路由必须声明在
   `/{wrong_id}` 之前；`check_contract.py` 加了自动检测。
2. **SPA 回退误判**：线上访问不存在的 `GET /api/xxx` 会返回 200 + HTML（前端路由回退），
   很容易被当成"接口已上线"。核验脚本改为看 Content-Type 与鉴权状态，只有 401/403/422
   才算端点已注册——不改这一点，12.03 的核验会假通过。

## 验证

```
python scripts/gate.py                    -> 四条门禁全过（16s）
python scripts/check_contract.py          -> 字段承诺落实、6 端点待交付、遮蔽检查通过
python scripts/premerge_check.py --staged -> 越界可检出（已用 api_io.py 模拟验证）
python scripts/verify_release.py --base http://47.114.55.115:8000 --expect v1.2
                                          -> 15 项通过，v1.3 端点正确判为未注册
```

## 影响面

只新增脚本与一处契约文字补充；`deploy_remote.py` 的行为变化是「更安全」：
迁移后会校验字段与表，服务起不来会自动还原备份。不改任何接口与表结构。
"""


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
    r = requests.get(f"https://api.github.com/repos/{REPO}/pulls", headers=h,
                     params={"head": f"TCHHPK:{HEAD}", "state": "all"}, timeout=60)
    existing = r.json() if r.status_code == 200 else []
    # 只复用「还开着」的 PR；已合并的说明分支上又有了新提交，必须新开一个
    open_prs = [x for x in (existing or []) if x.get("state") == "open"]
    pr = open_prs[0] if open_prs else None
    if pr is None:
        r = requests.post(f"https://api.github.com/repos/{REPO}/pulls", headers=h,
                          data=json.dumps({"title": TITLE, "head": HEAD, "base": "main",
                                           "body": BODY}).encode("utf-8"), timeout=60)
        if r.status_code >= 300:
            print("[失败] 建 PR:", r.status_code, r.text[:300])
            return 1
        pr = r.json()
        print(f"新建 PR #{pr['number']}")
    else:
        print(f"复用 PR #{pr['number']}")

    if pr.get("merged"):
        print("已合并：", pr["html_url"])
        return 0

    r = requests.put(f"https://api.github.com/repos/{REPO}/pulls/{pr['number']}/merge",
                     headers=h,
                     data=json.dumps({"merge_method": "merge",
                                      "commit_title": "merge: v1.3 集成工具并入主线"}
                                     ).encode("utf-8"), timeout=60)
    if r.status_code >= 300:
        print("[失败] 合并:", r.status_code, r.text[:300])
        return 1
    print(f"已合并 sha={r.json()['sha'][:7]}")
    print(f"PR: {pr['html_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
