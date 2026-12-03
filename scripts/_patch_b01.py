"""修 B01：冲刺计划不再静默缺日。

根因：build_plan 里 `if picked:` 才 append，某天排不出任务就整条日期消失，
用户看到的是「12.2—12.7 只返回 2、4、6 日」，没有任何说明。

修法：
    1 每一天都出现在结果里（连续，不跳号）；
    2 排不出任务时逐级放宽规则，并在 reason / note 里说明放宽了什么；
    3 全部放宽后仍无任务，保留该天并写 note「材料知识点不足，当天无可排任务」；
    4 计划级新增 degraded_days 计数，前端可提示「N 天降级」。
"""

from __future__ import annotations

import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "app" / "services" / "review_plan.py"

OLD = '''        for item in picked:
            last_used[item["knowledge_name"]] = day_index
        if picked:
            days.append({
                "date": day.isoformat(),
                "total_minutes": used_minutes,
                "items": picked,
            })

    return {
        "days": days,
        "exam_date": exam.isoformat(),
        "weights": dict(WEIGHTS),
    }'''

NEW = '''        degraded = ""
        if not picked:
            # 第二轮：放宽 48 小时间隔（材料知识点少时，间隔规则会把天排空）
            for candidate in candidates:
                if len(picked) >= MAX_ITEMS_PER_DAY:
                    break
                if used_minutes + per_item > int(daily_minutes):
                    break
                name = candidate["knowledge_name"]
                if any(x["knowledge_name"] == name for x in picked):
                    continue
                picked.append({
                    "knowledge_name": name,
                    "minutes": per_item,
                    "reason": _reason(candidate, last_two=last_two)
                              + "（材料知识点不足，已放宽 48 小时间隔）",
                })
                used_minutes += per_item
            degraded = "放宽间隔"

        if not picked and last_two:
            # 第三轮：最后两天再放宽「只排高频/高重要度」，否则末期常常整天空白
            for candidate in candidates:
                if len(picked) >= MAX_ITEMS_PER_DAY:
                    break
                if used_minutes + per_item > int(daily_minutes):
                    break
                name = candidate["knowledge_name"]
                if day_index - last_used.get(name, -10 ** 6) < GAP_DAYS:
                    continue
                picked.append({
                    "knowledge_name": name,
                    "minutes": per_item,
                    "reason": _reason(candidate, last_two=False)
                              + "（冲刺末期放宽高频/重要度限制）",
                })
                used_minutes += per_item
            degraded = "放宽末期约束"

        for item in picked:
            last_used[item["knowledge_name"]] = day_index

        entry: dict = {
            "date": day.isoformat(),
            "total_minutes": used_minutes,
            "items": picked,
        }
        if not picked:
            # 依然排不出来：保留这一天并说明原因，绝不静默丢掉
            entry["note"] = "材料知识点不足，当天无可排任务（可在「本周必做」里补练）"
            degraded_days += 1
        elif degraded:
            entry["note"] = f"降级：{degraded}，当日任务可能重复出现同一知识点"
            degraded_days += 1
        days.append(entry)

    return {
        "days": days,
        "exam_date": exam.isoformat(),
        "weights": dict(WEIGHTS),
        # 契约 3.3 的附加字段：前端可提示「N 天因材料不足降级」
        "degraded_days": degraded_days,
    }'''

INIT_OLD = '''    per_item = max(1, int(daily_minutes) // MAX_ITEMS_PER_DAY)'''
INIT_NEW = '''    per_item = max(1, int(daily_minutes) // MAX_ITEMS_PER_DAY)
    degraded_days = 0'''


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    ok = 0
    if INIT_OLD in text:
        text = text.replace(INIT_OLD, INIT_NEW, 1)
        ok += 1
    else:
        print("  [未匹配] degraded_days 初始化")
    if OLD in text:
        text = text.replace(OLD, NEW, 1)
        ok += 1
    else:
        print("  [未匹配] days 构造")
    TARGET.write_text(text, encoding="utf-8")
    print(f"应用 {ok}/2 处")
    return 0 if ok == 2 else 1


if __name__ == "__main__":
    sys.exit(main())
