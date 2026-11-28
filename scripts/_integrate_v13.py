"""按依赖顺序把七份交付合进来，每人一次提交，便于单独回滚。

顺序依据（来自陈佳慧的「先看这里」）：
    梁倩(令牌) → 吴雅晴(组件) → 沈文驰(后端) → 陈瑀涵(题型/轨迹) →
    陈佳慧(页面) → 庄剑钇(抽屉与时间线) → 章玲(文档与评测集)

两种合入方式：
    copy  —— 文件包，原样放回仓库对应路径
    patch —— 补丁，先 git apply --check，通过才 apply；失败则记录待手工合并
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "_incoming_v13"


def run(cmd: list[str], *, check=True) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    out = (p.stdout + p.stderr).strip()
    if check and p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} 失败：{out[:400]}")
    return p.returncode, out


def copy_files(srcs: list[Path], base: Path, destroot: Path) -> int:
    n = 0
    for src in srcs:
        rel = src.relative_to(base)
        dst = destroot / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        n += 1
    return n


def subdir(base: Path, pattern: str) -> list[Path]:
    return sorted(p for p in base.rglob(pattern) if p.is_file())


def apply_patch(patch: Path) -> str:
    code, _ = run(["git", "apply", "--check", str(patch)], check=False)
    if code != 0:
        return f"CHECK_FAIL({patch.name})"
    code, out = run(["git", "apply", str(patch)], check=False)
    return f"OK({patch.name})" if code == 0 else f"APPLY_FAIL({patch.name})"


def commit(message: str) -> str:
    run(["git", "add", "-A"])
    code, out = run(["git", "commit", "-q", "-m", message], check=False)
    if code != 0 and "nothing to commit" not in out:
        return f"commit 失败：{out[:200]}"
    _, sha = run(["git", "log", "--oneline", "-1"])
    return sha


def main() -> int:
    log: list[str] = []

    # 1 梁倩
    base = S / "梁倩" / "梁倩-v1.3-交接与代码"
    n = copy_files(subdir(base / "frontend", "*.*"), base, ROOT)
    log.append(f"梁倩：复制 {n} 个前端文件（style.css / BasicLayout / 四个页面 / 两个组件）")
    log.append("      " + commit("feat(前端): 合入梁倩 v1.3 设计令牌与三页视觉收口"))

    # 2 吴雅晴
    base = S / "吴雅晴" / "吴雅晴-v1.3交付"
    mapping = {
        "StatsCard.vue": "frontend/src/components/StatsCard.vue",
        "WeaknessChart.vue": "frontend/src/components/WeaknessChart.vue",
        "wrongStats.js": "frontend/src/utils/wrongStats.js",
        "wrongStats.test.mjs": "frontend/tests/wrongStats.test.mjs",
    }
    for src, rel in mapping.items():
        p = base / src
        if p.exists():
            dst = ROOT / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
    log.append(f"吴雅晴：接入 {len(mapping)} 个文件（统计卡 / 薄弱度图 / 计算 / 单测）")
    log.append("      " + commit("feat(前端): 合入吴雅晴错题统计卡与薄弱度图表"))

    # 3 沈文驰
    base = next((S / "沈文驰").rglob("01-代码"), None)
    if base is None:
        log.append("沈文驰：找不到 01-代码 目录")
        return 1
    n = copy_files(subdir(base / "app", "*.py"), base, ROOT)
    log.append(f"沈文驰：复制 {n} 个后端文件（api_io / review_pack / review_plan / "
               f"routes_review / routes_wrong / wrong_book）")
    log.append("      " + commit("feat(后端): 合入沈文驰 v1.3 复习包、冲刺计划、到期队列与 chunk 接口"))

    # 4 陈瑀涵
    base = S / "陈瑀涵" / "陈瑀涵-v1.3-个人提交包-20261126"
    n = copy_files(subdir(base / "01-个人代码", "*.*"), base / "01-个人代码", ROOT)
    patches = sorted((base / "02-共享文件接入补丁").glob("*.patch"))
    results = [apply_patch(p) for p in patches]
    log.append(f"陈瑀涵：复制 {n} 个文件；共享补丁 " + "、".join(results))
    log.append("      " + commit("feat(Agent): 合入陈瑀涵出题题型参数、轨迹落库与评测指标"))

    # 5 陈佳慧
    base = S / "陈佳慧" / "陈佳慧-v1.3-前端交付-提交版"
    n = copy_files(subdir(base / "01-个人代码" / "frontend", "*.*"),
                   base / "01-个人代码", ROOT)
    log.append(f"陈佳慧：复制 {n} 个页面文件（SelfTest / WrongBook / ReviewPack / Result / router）")
    log.append("      " + commit("feat(前端): 合入陈佳慧自测页答题卡、错题页统计筛选与复习包页"))

    # 6 庄剑钇
    base = S / "庄剑钇" / "庄剑钇-v1.3-前端交付"
    n = copy_files(subdir(base / "01-新增与改动文件" / "frontend", "*.*"),
                   base / "01-新增与改动文件", ROOT)
    patches = sorted((base / "02-需陈佳慧合入").glob("*.patch"))
    results = [apply_patch(p) for p in patches]
    log.append(f"庄剑钇：复制 {n} 个文件；页面补丁 " + "、".join(results))
    log.append("      " + commit("feat(前端): 合入庄剑钇出处抽屉、轨迹时间线、演示向导与导图定位"))

    # 7 章玲
    base = S / "章玲" / "提交文件"
    n = copy_files(subdir(base, "*.*"), base, ROOT)
    log.append(f"章玲：复制 {n} 个文档/评测集文件（含契约校对版、CHANGELOG、eval_cases）")
    log.append("      " + commit("docs: 合入章玲 v1.3 契约校对、评测口径与评测集"))

    print("\n" + "=" * 70)
    for line in log:
        print(line)
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
