"""材料内出题：题型参数化、解析必填、可信出处绑定，保持旧 list 返回值。"""
from __future__ import annotations
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

PROMPT_PATH = Path(__file__).resolve().parent / 'prompts' / 'quiz_generate.txt'
OPTION_LETTERS = 'ABCD'

class QuizUnavailable(RuntimeError):
    """模型不可用或无合格题目，由服务层决定降级或返回409。"""

def _load_prompt() -> str:
    try:
        return PROMPT_PATH.read_text(encoding='utf-8')
    except OSError as exc:
        raise QuizUnavailable('出题提示词缺失') from exc

def generate_quiz_items(conn: sqlite3.Connection, *, session_id: int,
                        knowledge_points: list[dict], count: int,
                        question_types: list[str] | None = None) -> list[dict]:
    """默认单选；判断题 options=[正确,错误]、answer=A/B。短给不虚构题目。

    返回兼容旧调用方的列表；target_count/actual_count 由服务层取卷响应承载。
    """
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 20:
        raise ValueError('count 必须为1至20的整数')
    types = ['single'] if question_types is None else question_types
    if not isinstance(types, list) or not types or any(t not in ('single', 'judge') for t in types):
        raise ValueError('question_types 仅支持非空的 single/judge 列表')
    types = list(dict.fromkeys(types))
    allowed = {}
    for kp in knowledge_points:
        if kp.get('chunk_key') and kp.get('name') and kp.get('definition'):
            key = str(kp['chunk_key'])
            if key not in allowed:
                allowed[key] = {**kp, '_alternatives': []}
            allowed[key]['_alternatives'].append(kp)
    if conn is not None and allowed:
        rows = conn.execute('''SELECT c.chunk_key,c.page_num,c.slide_index FROM chunks c
            JOIN sessions s ON s.session_id=?
            WHERE c.doc_id IN (SELECT value FROM json_each(s.doc_ids))''', (session_id,)).fetchall()
        pages = {r['chunk_key']: r for r in rows}
        allowed = {key: {**kp, 'page': pages[key]['page_num'], 'slide': pages[key]['slide_index']}
                   for key, kp in allowed.items() if key in pages}
    if not allowed:
        raise QuizUnavailable('没有带可信出处的可用知识点')
    from app.agents.pipeline import llm_available
    from app.services.llm import get_llm
    if not llm_available():
        raise QuizUnavailable('未配置模型密钥，Agent 出题不可用')
    payload = {'count': count, 'question_types': types,
               'course_scope': '仅依据给定材料，材料不足时少出并保持真实数量',
               'knowledge_points': [
                   {'name': k['name'], 'definition': k['definition'], 'chunk_key': key,
                    'page': group.get('page') if group.get('page') is not None else group.get('slide')}
                   for key, group in allowed.items() for k in group['_alternatives']]}
    try:
        raw = get_llm().json_call(_load_prompt(), json.dumps(payload, ensure_ascii=False),
                                 default=None, temperature=0.3)
    except Exception as exc:
        raise QuizUnavailable('Agent 出题调用失败') from exc
    result, seen = [], set()
    for item in _extract_items(raw):
        cleaned = _clean(item, allowed)
        if cleaned is None or cleaned['question_type'] not in types:
            continue
        signature = re.sub(r'\s+', '', cleaned['stem'])
        if signature in seen:
            continue
        seen.add(signature)
        result.append(cleaned)
        if len(result) == count:
            break
    if not result:
        raise QuizUnavailable('模型未返回可用题目')
    return result

def _extract_items(raw: Any) -> list[dict]:
    if isinstance(raw, dict):
        raw = next((raw[k] for k in ('items', 'questions', 'data') if isinstance(raw.get(k), list)), [])
    return [x for x in raw if isinstance(x, dict)] if isinstance(raw, list) else []

def _clean(item: dict, allowed: dict[str, dict]) -> dict | None:
    stem, analysis = str(item.get('stem') or '').strip(), str(item.get('analysis') or '').strip()
    kind = item.get('question_type', 'single')
    if not stem or not analysis or kind not in ('single', 'judge'):
        return None
    answer = str(item.get('answer', '')).strip().upper()
    if kind == 'judge':
        if answer in {'TRUE', '正确', '对', '1', 'A'}:
            answer = 'A'
        elif answer in {'FALSE', '错误', '错', '0', 'B'}:
            answer = 'B'
        else:
            return None
        options = ['正确', '错误']
    else:
        options = item.get('options')
        if not isinstance(options, list) or len(options) != 4 or answer not in OPTION_LETTERS:
            return None
        if any(not isinstance(o, str) for o in options):
            return None
        options = [re.sub(r'^[ABCDabcd][.、．)）\s]\s*', '', o.strip()).strip() for o in options]
        if any(not o for o in options) or len(set(options)) != 4:
            return None
    key = str(item.get('evidence_chunk_key') or '').strip()
    name = str(item.get('knowledge_name') or '').strip()
    if key not in allowed:
        matches = [k for k, kp in allowed.items() if any(p['name'] == name for p in kp['_alternatives'])]
        if len(matches) != 1:
            return None
        key = matches[0]
    kp = allowed[key]
    variants = kp['_alternatives']
    if name and not any(p['name'] == name for p in variants):
        return None
    if not name and len(variants) != 1:
        return None
    page = kp.get('page') if kp.get('page') is not None else kp.get('slide')
    return {'knowledge_name': name or kp['name'], 'question_type': kind, 'stem': stem,
            'options': options, 'answer': answer, 'analysis': analysis,
            'evidence_chunk_key': key, 'evidence_page': page}

__all__ = ['QuizUnavailable', 'generate_quiz_items']
