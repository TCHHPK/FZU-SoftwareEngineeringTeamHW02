/**
 * 出处抽屉的演示数据。
 *
 * 后端 GET /api/chunks/{chunk_key}（沈文驰 K3，11.28 交付）尚未上线，
 * 这里按契约先把字段形状固定下来：{ chunk_key, text, page_num, source_file }。
 * 接口一到，删掉 useMock 分支即可，组件其余部分不用改。
 *
 * 几份数据是刻意设计的，演示时可以按顺序讲：
 *   mock:c1  正常命中——引文在原文里原样存在
 *   mock:c2  正常命中——长引文，标点完整
 *   mock:c3  正常命中——含公式符号，验证归一化
 *   mock:c4  引文被改写——去标点后才命中（level=2），抽屉会提示「按语义匹配」
 *   mock:c5  引文在原文里不存在——模拟模型编造，抽屉显示「无法定位」警示
 *
 * 这个「定位失败」的分支不是防御性代码，而是产品设计的一部分：
 * 抽屉的存在意义就是让「这句话到底是不是原文说的」可被当场核对。
 */

export const MOCK_CHUNKS = {
  'mock:c1': {
    chunk_key: 'mock:c1',
    source_file: '高等数学_第三章_导数与微分.pdf',
    page_num: 14,
    text:
      '函数 y=f(x) 在点 x0 处的导数 f\'(x0)，在几何上表示曲线 y=f(x) 在点 (x0, f(x0)) 处的切线斜率。' +
      '因此，若 f\'(x0)>0，曲线在该点附近单调递增；若 f\'(x0)<0，曲线在该点附近单调递减。' +
      '需要强调的是，可导必连续，但连续不一定可导：例如 y=|x| 在 x=0 处连续，左右导数分别为 -1 和 1，故在该点不可导。'
  },
  'mock:c2': {
    chunk_key: 'mock:c2',
    source_file: '软件工程_第4章_软件配置管理.pdf',
    page_num: 8,
    text:
      '软件实体包括以下内容：项目、文档、设计、程序、测试用例、需求规格说明等。' +
      '软件实体应该被放于配置管理之下，以便于对其进行变更控制和版本管理。' +
      '软件配置管理的主要任务包括配置标识、版本控制、变更控制、配置审计和状态报告五个方面。' +
      '其中配置审计又分为功能配置审计与物理配置审计两类，前者验证一致性，后者验证完整性。'
  },
  'mock:c3': {
    chunk_key: 'mock:c3',
    source_file: '线性代数_第五章_特征值与特征向量.pdf',
    page_num: 22,
    text:
      '设 A 是 n 阶方阵，如果存在数 λ 和非零列向量 x，使得 Ax = λx 成立，则称 λ 是矩阵 A 的特征值，' +
      'x 是 A 对应于 λ 的特征向量。特征多项式 |λE - A| = 0 的根即为 A 的全部特征值。' +
      'n 阶方阵在复数域内恰有 n 个特征值（重根按重数计算），且所有特征值之和等于矩阵的迹。'
  },
  'mock:c4': {
    chunk_key: 'mock:c4',
    source_file: '线性代数_第五章_特征值与特征向量.pdf',
    page_num: 22,
    text:
      '设 A 是 n 阶方阵，如果存在数 λ 和非零列向量 x，使得 Ax = λx 成立，则称 λ 是矩阵 A 的特征值，' +
      'x 是 A 对应于 λ 的特征向量。特征多项式 |λE - A| = 0 的根即为 A 的全部特征值。' +
      'n 阶方阵在复数域内恰有 n 个特征值（重根按重数计算），且所有特征值之和等于矩阵的迹。',
    // 演示用：调用方传入的 quote 会被下面这条覆盖，模拟「模型改写了标点」
    mock_quote: '特征多项式λE-A=0的根即为A的全部特征值'
  },
  'mock:c5': {
    chunk_key: 'mock:c5',
    source_file: '高等数学_第三章_导数与微分.pdf',
    page_num: 14,
    text:
      '函数 y=f(x) 在点 x0 处的导数 f\'(x0)，在几何上表示曲线 y=f(x) 在点 (x0, f(x0)) 处的切线斜率。' +
      '因此，若 f\'(x0)>0，曲线在该点附近单调递增；若 f\'(x0)<0，曲线在该点附近单调递减。' +
      '需要强调的是，可导必连续，但连续不一定可导：例如 y=|x| 在 x=0 处连续，左右导数分别为 -1 和 1，故在该点不可导。',
    // 演示用：这句话原文里没有，用来展示「证据校验失败」长什么样
    mock_quote: '导数就是函数的积分'
  }
}

/** chunk_key 是否走本地假数据（mock: 前缀）。接口上线后这个判断可以整体删除。 */
export function isMockChunkKey(key) {
  return typeof key === 'string' && key.startsWith('mock:')
}

/** 模拟一次网络往返，让三态在演示时是真实可见的，而不是一闪而过。 */
export function fetchMockChunk(key, delay = 320) {
  const hit = MOCK_CHUNKS[key]
  return new Promise((resolve, reject) => {
    setTimeout(() => {
      if (!hit) {
        const err = new Error('证据不存在或不属于当前账号')
        err.response = { status: 404 }
        reject(err)
        return
      }
      resolve({ ...hit })
    }, delay)
  })
}
