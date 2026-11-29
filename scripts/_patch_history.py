"""给自测页加「历史自测」列表：刷新后能找到做过的卷子并回看逐题对照。

背景：后端一直有 GET /api/self-tests（列表），但页面没用起来；
用户做完卷子刷新后就"看不到自测了"，观感上就是「功能用不了」。
"""

from __future__ import annotations

import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "frontend" / "src" / "views" / "SelfTestView.vue"

TEMPLATE_ANCHOR = """      <EmptyState
        v-if="!loadingSessions && sessions.length === 0"
        state="empty"
        text="还没有已完成的整理任务：先到「上传课件」上传并整理一份课件，再来做自测"
      >
        <el-button type="primary" @click="router.push('/upload')">去上传课件</el-button>
      </EmptyState>
    </el-card>
"""

TEMPLATE_NEW = """      <EmptyState
        v-if="!loadingSessions && sessions.length === 0"
        state="empty"
        text="还没有已完成的整理任务：先到「上传课件」上传并整理一份课件，再来做自测"
      >
        <el-button type="primary" @click="router.push('/upload')">去上传课件</el-button>
      </EmptyState>

      <!-- 历史自测：刷新页面后也能找回做过的卷子，点「查看」直接回到逐题对照 -->
      <div v-if="history.length" style="margin-top: 24px;">
        <el-divider content-position="left">历史自测</el-divider>
        <el-table :data="history" size="small" style="width: 100%;">
          <el-table-column label="#" width="70">
            <template #default="{ row }">#{{ row.test_id }}</template>
          </el-table-column>
          <el-table-column prop="course_name" label="课程" min-width="140" />
          <el-table-column label="题量" width="80">
            <template #default="{ row }">{{ row.question_count }} 题</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag size="small" :type="row.status === 'graded' ? 'success' : 'info'">
                {{ row.status === 'graded' ? '已判分' : (row.status === 'ready' ? '待作答' : row.status) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="得分" width="80">
            <template #default="{ row }">{{ row.status === 'graded' ? row.score : '—' }}</template>
          </el-table-column>
          <el-table-column label="操作" width="120">
            <template #default="{ row }">
              <el-button size="small" :disabled="row.status !== 'graded'"
                         @click="openHistory(row)">查看</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-card>
"""

SCRIPT_ANCHOR = "const sessions = ref([])"
SCRIPT_NEW = """const sessions = ref([])
const history = ref([])          // 历史自测列表（GET /api/self-tests）"""

OPEN_HISTORY = """
// 打开一份历史卷：get_test 在 graded 状态下会带 user_answer / correct_answer，
// 直接塞进 paper 与 result 就能复用现有的「逐题对照」渲染。
async function openHistory(row) {
  try {
    const data = await http.get(`/self-tests/${row.test_id}`)
    paper.value = data
    result.value = data
  } catch (e) {
    ElMessage.error('打开历史自测失败：' + (e?.response?.data?.message || e?.message || '网络错误'))
  }
}

async function loadHistory() {
  try {
    history.value = (await http.get('/self-tests')) || []
  } catch {
    history.value = []
  }
}
"""


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    changed = 0

    if TEMPLATE_ANCHOR in text:
        text = text.replace(TEMPLATE_ANCHOR, TEMPLATE_NEW, 1)
        changed += 1
    else:
        print("  [未匹配] 模板插入点")

    if SCRIPT_ANCHOR in text:
        text = text.replace(SCRIPT_ANCHOR, SCRIPT_NEW, 1)
        changed += 1
    else:
        print("  [未匹配] sessions 定义")

    # 在 reset 前插入函数
    anchor = "function reset() {"
    if anchor in text:
        text = text.replace(anchor, OPEN_HISTORY.lstrip() + "\n" + anchor, 1)
        changed += 1
    else:
        print("  [未匹配] reset 函数")

    # onMounted 里加 loadHistory
    if "onMounted(loadSessions)" in text:
        text = text.replace("onMounted(loadSessions)",
                            "onMounted(() => {\n  loadSessions()\n  loadHistory()\n})", 1)
        changed += 1
    else:
        print("  [未匹配] onMounted")

    # 交卷成功后刷新历史
    if "ElMessage.success('交卷成功')" in text:
        text = text.replace("ElMessage.success('交卷成功')",
                            "ElMessage.success('交卷成功')\n      loadHistory()", 1)
        changed += 1

    TARGET.write_text(text, encoding="utf-8")
    print(f"应用 {changed}/5 处")
    return 0 if changed == 5 else 1


if __name__ == "__main__":
    sys.exit(main())
