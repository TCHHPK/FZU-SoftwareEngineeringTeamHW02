"""自测页空态分情况：有任务但全失败时，说清原因并给出下一步，而不是一句"还没有任务"。"""

from __future__ import annotations

import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "frontend" / "src" / "views" / "SelfTestView.vue"

OLD = """      <EmptyState
        v-if="!loadingSessions && sessions.length === 0"
        state="empty"
        text="还没有已完成的整理任务：先到「上传课件」上传并整理一份课件，再来做自测"
      >
        <el-button type="primary" @click="router.push('/upload')">去上传课件</el-button>
      </EmptyState>
"""

NEW = """      <!-- 空态分两种：真没任务 vs 有任务但都失败了。
           后者只说「还没有已完成的任务」会让人以为功能坏了（admin 账号就是 6 个 failed）。 -->
      <EmptyState
        v-if="!loadingSessions && sessions.length === 0 && !hasAnyTask"
        state="empty"
        text="还没有整理任务：先上传一份课件并整理完成，再来做自测"
      >
        <el-button type="primary" @click="router.push('/upload')">去上传课件</el-button>
      </EmptyState>

      <el-alert
        v-else-if="!loadingSessions && sessions.length === 0"
        type="warning"
        :closable="false"
        show-icon
        :title="`你有 ${taskStats.total} 个整理任务，但没有一个处于可自测状态`"
        style="margin-top: 12px;"
      >
        <div style="margin-bottom: 8px;">
          失败 {{ taskStats.failed }} 个、整理中 {{ taskStats.running }} 个。
          自测只能基于<b>整理成功</b>的任务出题。
        </div>
        <el-button size="small" @click="router.push('/sessions')">去历史任务查看失败原因</el-button>
        <el-button size="small" type="primary" @click="router.push('/upload')">重新上传课件</el-button>
      </el-alert>
"""

ANCHOR = "const history = ref([])          // 历史自测列表（GET /api/self-tests）"
ADD = """const history = ref([])          // 历史自测列表（GET /api/self-tests）
const allSessions = ref([])      // 全部任务（含失败/进行中），用于把空态说清楚

const hasAnyTask = computed(() => allSessions.value.length > 0)
const taskStats = computed(() => {
  const list = allSessions.value || []
  return {
    total: list.length,
    failed: list.filter(s => s.status === 'failed').length,
    running: list.filter(s => !['success', 'partial', 'failed'].includes(s.status)).length,
  }
})"""


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    ok = 0
    if OLD in text:
        text = text.replace(OLD, NEW, 1)
        ok += 1
    else:
        print("  [未匹配] 空态块")
    if ANCHOR in text:
        text = text.replace(ANCHOR, ADD, 1)
        ok += 1
    else:
        print("  [未匹配] history 定义")

    # loadSessions 里保存全量
    old_load = """    const list = await http.get('/sessions')
    // 只有整理完成（success / partial）的任务才能做自测
    sessions.value = (list || []).filter(s => ['success', 'partial'].includes(s.status))"""
    new_load = """    const list = await http.get('/sessions')
    allSessions.value = list || []
    // 只有整理完成（success / partial）的任务才能做自测
    sessions.value = (list || []).filter(s => ['success', 'partial'].includes(s.status))"""
    if old_load in text:
        text = text.replace(old_load, new_load, 1)
        ok += 1
    else:
        print("  [未匹配] loadSessions 主体")

    TARGET.write_text(text, encoding="utf-8")
    print(f"应用 {ok}/3 处")
    return 0 if ok == 3 else 1


if __name__ == "__main__":
    sys.exit(main())
