import { reactive } from 'vue'

/**
 * 出处抽屉的全局开关。
 *
 * 为什么不用 v-model 逐页挂：三处入口（结果页 / 自测页 / 错题页）分属陈佳慧的三个页面文件，
 * 每页各挂一个抽屉就要各改状态、各传 props，改动面大且容易漏。
 * 改成「App.vue 挂一个抽屉 + 各处只调 openEvidence(ev)」后，每个入口的改动只有一行 @click。
 *
 * 传进来的应该是后端 evidence 对象原样：
 *   { chunk_key, source_file, chapter_title, page_num, slide_index, quote }
 */
export const evidenceBus = reactive({
  open: false,
  key: '',
  seed: null,
  from: ''
})

/** 打开抽屉。seed 就是那条 evidence，chunk_key 与 quote 都从它身上取。 */
export function openEvidence(seed, fallbackKey) {
  const source = seed && typeof seed === 'object' ? seed : {}
  const key = source.chunk_key || source.chunkKey || fallbackKey || ''
  evidenceBus.seed = source
  evidenceBus.key = key
  evidenceBus.from = source.source_file || ''
  evidenceBus.open = true
}

export function closeEvidence() {
  evidenceBus.open = false
}
