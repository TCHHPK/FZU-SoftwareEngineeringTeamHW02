/**
 * 引文定位：把证据引文在原文片段里定位出来，供出处抽屉高亮。
 *
 * 为什么需要单独一个工具：
 *   后端 app/services/query.py 的 quote_in_text() 回答的是「引文能不能在原文里找到」，
 *   返回布尔值；抽屉要的是「在原文的哪个位置」，要拿 start/end 去切字符串。
 *   归一化会改变字符数（全角转半角、空白折叠），直接拿归一化后的下标回原文会错位，
 *   所以这里在归一化的同时记录「每个归一化字符对应原文的哪个下标」。
 *
 * 规则与后端保持一致（改动此处需同步 query.py，否则前后端判定会出现分歧）：
 *   ① 全角 ASCII 转半角、统一小写、连续空白折叠为一个空格、首尾去空白
 *   ② 仍找不到时，去掉一切非中英文数字字符再比一次（容忍标点被改写）
 *   ③ 引文短于 MIN_QUOTE_LEN 不具证据效力（与后端 min_len=5 对齐）
 *
 * 这个文件是纯函数，不依赖 Vue，可单独用 node --test 验证。
 */

/** 与后端 quote_in_text(min_len=5) 对齐：过短的引文不具备证据效力。 */
export const MIN_QUOTE_LEN = 5

/** 归一化时保留的字符：中文、英文、数字。等价于后端 _KEEP。 */
const KEEP_CHAR = /[\u4e00-\u9fffA-Za-z0-9]/
const SPACE = /\s/

function toHalfWidth(ch) {
  const code = ch.charCodeAt(0)
  if (code === 0x3000) return ' ' // 全角空格
  if (code >= 0xff01 && code <= 0xff5e) return String.fromCharCode(code - 0xfee0)
  return ch
}

function lowerChar(ch) {
  const lowered = ch.toLowerCase()
  // 少数语言的小写会变长（如 'İ'），那种情况保留原字符，避免下标错位
  return lowered.length === 1 ? lowered : ch
}

/**
 * 归一化文本，并记录归一化后每个字符回到原文的下标。
 * @returns {{ norm: string, map: number[] }} map[i] 是 norm[i] 在原文中的位置
 */
export function normalizeWithMap(text) {
  const src = String(text ?? '')
  const chars = []
  const map = []
  let lastWasSpace = true // 首部空白直接丢弃，等价于后端的 .strip()

  for (let i = 0; i < src.length; i += 1) {
    let ch = toHalfWidth(src[i])
    if (SPACE.test(ch)) {
      if (lastWasSpace) continue
      lastWasSpace = true
      ch = ' '
    } else {
      lastWasSpace = false
      ch = lowerChar(ch)
    }
    chars.push(ch)
    map.push(i)
  }

  // 尾部空白也去掉
  while (chars.length && chars[chars.length - 1] === ' ') {
    chars.pop()
    map.pop()
  }
  return { norm: chars.join(''), map }
}

/** 归一化再去掉标点符号，同时保留回原文的下标映射。等价于后端 _squash。 */
export function squashWithMap(text) {
  const { norm, map } = normalizeWithMap(text)
  const chars = []
  const squashed = []
  for (let i = 0; i < norm.length; i += 1) {
    if (KEEP_CHAR.test(norm[i])) {
      chars.push(norm[i])
      squashed.push(map[i])
    }
  }
  return { squash: chars.join(''), map: squashed }
}

/**
 * 在原文里定位引文。
 * @param {string} text  原文片段（后端返回的 chunk.text）
 * @param {string} quote 模型给出的引文（evidence.quote）
 * @returns {{start:number,end:number,level:1|2}|null}
 *          level=1 表示归一化后精确命中，level=2 表示去标点后命中（引文被轻微改写）
 */
export function locateQuote(text, quote) {
  const rawText = String(text ?? '')
  const rawQuote = String(quote ?? '')
  if (!rawText || !rawQuote.trim()) return null

  const { norm, map } = normalizeWithMap(rawText)
  const { norm: normQuote } = normalizeWithMap(rawQuote)
  if (!normQuote) return null

  // ① 归一化后精确命中
  const at = norm.indexOf(normQuote)
  if (at >= 0) {
    return { start: map[at], end: map[at + normQuote.length - 1] + 1, level: 1 }
  }

  // ② 去标点后再比一次；引文过短的不给第二次机会（防止词碰巧命中）
  if (normQuote.replace(/\s/g, '').length < MIN_QUOTE_LEN) return null
  const textSquashed = squashWithMap(rawText)
  const { squash: quoteSquashed } = squashWithMap(rawQuote)
  if (quoteSquashed.length < MIN_QUOTE_LEN) return null

  const pos = textSquashed.squash.indexOf(quoteSquashed)
  if (pos < 0) return null
  return {
    start: textSquashed.map[pos],
    end: textSquashed.map[pos + quoteSquashed.length - 1] + 1,
    level: 2
  }
}

/**
 * 把原文切成「引文之前 / 引文 / 引文之后」三段，供模板直接渲染高亮。
 * 定位不到时 hit 为 null，调用方应把它当成「证据异常」提示，而不是当成正常情况。
 * @returns {{before:string, hit:string|null, after:string, level:0|1|2}}
 */
export function splitByQuote(text, quote) {
  const full = String(text ?? '')
  const located = locateQuote(full, quote)
  if (!located) return { before: full, hit: null, after: '', level: 0 }
  return {
    before: full.slice(0, located.start),
    hit: full.slice(located.start, located.end),
    after: full.slice(located.end),
    level: located.level
  }
}
