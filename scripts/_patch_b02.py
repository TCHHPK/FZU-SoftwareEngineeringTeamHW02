"""B02：冲刺计划每条任务加完成勾选，状态存 localStorage（不动后端）。"""

from __future__ import annotations

import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "frontend" / "src" / "views" / "ReviewPackView.vue"

OLD_ITEMS = '''                <ul v-else class="plan-items">
                  <li v-for="(it, i) in day.items" :key="i" class="plan-item">
                    <span class="plan-item__name">{{ it.knowledge_name }}</span>
                    <span class="plan-item__minutes">{{ it.minutes }} 分钟</span>
                    <span class="plan-item__reason">{{ it.reason }}</span>
                  </li>
                </ul>'''

NEW_ITEMS = '''                <ul v-else class="plan-items">
                  <li v-for="(it, i) in day.items" :key="i" class="plan-item"
                      :class="{ 'plan-item--done': isDone(day.date, it.knowledge_name) }">
                    <!-- B02：任务可勾选完成。只存本地（localStorage），不引入新的后端接口与表 -->
                    <el-checkbox
                      :model-value="isDone(day.date, it.knowledge_name)"
                      @change="toggleDone(day.date, it.knowledge_name)"
                      style="margin-right: 8px;"
                    />
                    <span class="plan-item__name">{{ it.knowledge_name }}</span>
                    <span class="plan-item__minutes">{{ it.minutes }} 分钟</span>
                    <span class="plan-item__reason">{{ it.reason }}</span>
                  </li>
                </ul>'''

STYLE_ADD = '''
<style scoped>
.plan-item--done .plan-item__name {
  text-decoration: line-through;
  color: var(--c-text-weak, #8390a3);
}
</style>
'''

SCRIPT_ANCHOR = "const plan = ref(null)"
SCRIPT_ADD = '''const plan = ref(null)

// B02：完成状态存 localStorage，键里带 session 与日期，避免不同任务互相污染
const doneMap = ref({})

function doneKey(day, name) {
  return `${sessionId.value}|${day}|${name}`
}
function loadDone() {
  try {
    doneMap.value = JSON.parse(localStorage.getItem('reviewPlanDone') || '{}')
  } catch {
    doneMap.value = {}
  }
}
function isDone(day, name) {
  return Boolean(doneMap.value[doneKey(day, name)])
}
function toggleDone(day, name) {
  const key = doneKey(day, name)
  const next = { ...doneMap.value }
  if (next[key]) delete next[key]
  else next[key] = true
  doneMap.value = next
  localStorage.setItem('reviewPlanDone', JSON.stringify(next))
}'''


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    ok = 0
    if OLD_ITEMS in text:
        text = text.replace(OLD_ITEMS, NEW_ITEMS, 1)
        ok += 1
    else:
        print("  [未匹配] 任务列表")
    if SCRIPT_ANCHOR in text:
        text = text.replace(SCRIPT_ANCHOR, SCRIPT_ADD, 1)
        ok += 1
    else:
        print("  [未匹配] plan 定义")
    if "plan-item--done" not in text.split("<style")[-1] if "<style" in text else True:
        if "</template>" in text and "<style" not in text:
            text = text.replace("</template>", "</template>\n" + STYLE_ADD, 1)
        ok += 1
    # 挂载时读本地状态
    if "onMounted(async () => {" in text:
        text = text.replace("onMounted(async () => {", "onMounted(async () => {\n  loadDone()", 1)
        ok += 1
    TARGET.write_text(text, encoding="utf-8")
    print(f"应用 {ok}/3 处（style 视情况）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
