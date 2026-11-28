"""陈瑀涵模块回归；独立内存库，模型响应仅为测试桩，不代表实测成绩。"""
import json
import sqlite3
from pathlib import Path
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.agents import pipeline, quiz
from app.api import routes_sessions
from app.api.deps import get_db, create_token
from app.db import repo_business as repo
from app.services import quiz as service
from scripts import eval_agent as evaluation

ROOT = Path(__file__).resolve().parents[1]
# 仅供测试按冻结契约建表；不是迁移003，也不替代上游文件。
TRACE_DDL = '''CREATE TABLE session_traces (
 trace_id INTEGER PRIMARY KEY AUTOINCREMENT,
 session_id INTEGER NOT NULL REFERENCES sessions(session_id), seq INTEGER NOT NULL DEFAULT 0,
 stage TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'running',
 message TEXT NOT NULL DEFAULT '', detail_json TEXT NOT NULL DEFAULT '{}',
 started_at TEXT NOT NULL DEFAULT (datetime('now')), ended_at TEXT);
 CREATE INDEX idx_trace_session ON session_traces(session_id,seq);'''

@pytest.fixture
def db():
    conn=sqlite3.connect(':memory:',isolation_level=None,check_same_thread=False)
    conn.row_factory=sqlite3.Row
    conn.executescript((ROOT/'app/db/schema.sql').read_text(encoding='utf-8').partition('-- 二、领域知识库')[0])
    for file in (ROOT/'app/db/migrations').glob('*.sql'):
        conn.executescript(file.read_text(encoding='utf-8'))
    from app.db.conn import _migrate_business
    _migrate_business(conn)
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='session_traces'").fetchone():
        conn.executescript(TRACE_DDL)
    repo.create_user(conn,'cyh','test-only')
    repo.create_user(conn,'other','test-only')
    sid=repo.create_session(conn,user_id=1,course_name='测试',source_file='fixture.pdf',doc_ids=[])
    yield conn,sid
    conn.close()

def single(**extra):
    return {'knowledge_name':'事务','question_type':'single','stem':'事务的定义是什么？',
            'options':['原子操作集合','索引','缓存','目录'],'answer':'A','analysis':'材料明确指出事务是原子操作集合。',
            'evidence_chunk_key':'k1','evidence_page':999,**extra}
KP=[{'name':'事务','definition':'原子操作集合','chunk_key':'k1','page':3}]

def install(monkeypatch,payload):
    class Model:
        def json_call(self,system,user,**kw):
            self.request=json.loads(user)
            return payload
    model=Model()
    monkeypatch.setattr(pipeline,'llm_available',lambda:True)
    monkeypatch.setattr('app.services.llm.get_llm',lambda:model)
    return model

@pytest.mark.parametrize('types', [[],['essay'],'judge'])
def test_invalid_types(types):
    with pytest.raises(ValueError):
        quiz.generate_quiz_items(None,session_id=1,knowledge_points=KP,count=1,question_types=types)

@pytest.mark.parametrize('count', [0,21,True,1.5])
def test_invalid_count(count):
    with pytest.raises(ValueError):
        quiz.generate_quiz_items(None,session_id=1,knowledge_points=KP,count=count)

def test_judge_and_shortfall(monkeypatch):
    model=install(monkeypatch,{'items':[single(question_type='judge',answer=False)]})
    items=quiz.generate_quiz_items(None,session_id=1,knowledge_points=KP,count=5,question_types=['judge'])
    assert model.request['count']==5 and model.request['question_types']==['judge']
    assert len(items)==1 and items[0]['answer']=='B' and items[0]['options']==['正确','错误']
    assert items[0]['evidence_page']==3

def test_dedup_and_filter(monkeypatch):
    install(monkeypatch,{'items':[single(),single(),single(stem='没有解析',analysis=''),
                                  single(stem='重复选项',options=['x']*4)]})
    assert len(quiz.generate_quiz_items(None,session_id=1,knowledge_points=KP,count=5))==1

def test_wrong_knowledge_binding(monkeypatch):
    install(monkeypatch,{'items':[single(knowledge_name='无关知识')]})
    with pytest.raises(quiz.QuizUnavailable):
        quiz.generate_quiz_items(None,session_id=1,knowledge_points=KP,count=1)

def test_db_checks_session_scope(db,monkeypatch):
    conn,sid=db
    install(monkeypatch,{'items':[single()]})
    with pytest.raises(quiz.QuizUnavailable):
        quiz.generate_quiz_items(conn,session_id=sid,knowledge_points=KP,count=1)

def test_trace_order_restart_and_private_detail(db):
    conn,sid=db
    p=pipeline.ProgressReporter(conn,sid)
    p.report(5,'读取',detail={'tool':'read','prompt':'private','api_key':'private'})
    pipeline.ProgressReporter(conn,sid).report(50,'校验')
    p.report(100,'完成',status='ok',detail={'dropped_count':2})
    rows=conn.execute('SELECT * FROM session_traces ORDER BY seq').fetchall()
    assert [r['seq'] for r in rows]==[0,1,2]
    assert all(r['status']=='ok' and r['ended_at'] for r in rows)
    assert 'private' not in ''.join(r['detail_json'] for r in rows)
    assert json.loads(rows[-1]['detail_json'])['dropped_count']==2

def test_trace_failure_is_side_channel(db):
    conn,sid=db
    conn.execute('DROP TABLE session_traces')
    calls=[]
    pipeline.ProgressReporter(conn,sid,on_update=lambda *x:calls.append(x)).report(40,'继续')
    assert repo.get_session(conn,sid)['progress']==40 and calls==[(40,'继续')]

def test_trace_does_not_commit_outer_transaction(db):
    conn,sid=db
    conn.execute('BEGIN')
    pipeline.ProgressReporter(conn,sid).report(20,'读取')
    assert conn.in_transaction
    conn.execute('ROLLBACK')
    assert conn.execute('SELECT COUNT(*) FROM session_traces').fetchone()[0]==0

def test_failed_trace_does_not_change_session_state(db):
    conn,sid=db
    p=pipeline.ProgressReporter(conn,sid); p.report(5,'提取')
    p.report(100,'执行失败',status='failed')
    assert repo.get_session(conn,sid)['status']=='running'
    assert {r['status'] for r in conn.execute('SELECT status FROM session_traces')}=={'failed'}

def client_for(conn):
    app=FastAPI(); app.include_router(routes_sessions.router)
    app.dependency_overrides[get_db]=lambda:conn
    return TestClient(app)

def test_trace_http_auth_order_bad_detail(db):
    conn,sid=db
    with client_for(conn) as client:
        url=f'/api/sessions/{sid}/trace'
        assert client.get(url).status_code==401
        assert client.get(url,headers={'Authorization':'Bearer '+create_token(2)}).status_code==404
        headers={'Authorization':'Bearer '+create_token(1)}
        assert client.get(url,headers=headers).json()['data']=={'items':[]}
        pipeline.ProgressReporter(conn,sid).report(10,'开始')
        conn.execute("UPDATE session_traces SET detail_json='bad-json'")
        data=client.get(url,headers=headers).json()['data']['items']
        assert len(data)==1 and data[0]['detail']=={} and data[0]['seq']==0
        conn.execute('DROP TABLE session_traces')
        assert client.get(url,headers=headers).status_code==503

def test_note_complete_has_real_trace(db,monkeypatch):
    conn,sid=db
    monkeypatch.setattr(pipeline,'_doc_chunks',lambda *_:[{'chunk_key':'k1','text':'事务是数据库的原子操作集合。',
        'chapter_title':'事务','page_num':1,'source_file':'fixture.pdf'}])
    conn.execute('UPDATE sessions SET doc_ids=? WHERE session_id=?',('[1]',sid))
    monkeypatch.setattr(pipeline,'use_stub',lambda:True)
    result=pipeline.build_note(conn,sid)
    rows=conn.execute('SELECT * FROM session_traces ORDER BY seq').fetchall()
    assert len(rows)>=4 and rows[-1]['status']=='ok' and rows[-1]['message']=='整理完成'
    assert repo.get_session(conn,sid)['status'] in {'success','partial'}
    assert json.loads(rows[-1]['detail_json'])['dropped_count']==result.dropped_items

class Judge:
    def __init__(self,responses): self.responses=iter(responses)
    def json_call(self,*args,**kw):
        assert kw['temperature']==0
        return next(self.responses)

def test_judge_separate_denominators():
    llm=Judge([{'claims':['正确事实','幻觉']},
               {'items':[{'index':0,'label':1,'reason':'有依据','evidence':'正确事实'},
                         {'index':1,'label':0,'reason':'无依据','evidence':''}]},
               {'items':[{'index':0,'label':1,'reason':'有依据','evidence':'正确事实'}]}])
    result=evaluation.evaluate_judged_case(llm,{'reference_claims':['正确事实']},'回答',[{'text':'正确事实'}])
    assert result['faithfulness']['score']==0.5 and result['context_recall']['score']==1
    summary=evaluation.aggregate_judgments([result])
    assert summary['faithfulness']['denominator']==2

def test_judge_partial_output_excludes_entire_metric():
    llm=Judge([{'items':[{'index':0,'label':1,'reason':'支持','evidence':'a'}]}])
    row=evaluation.judge_claims(llm,['a','b'],[{'text':'a b'}],kind='faithfulness')
    assert row['status']=='error' and row['score'] is None and row['denominator']==0

def test_judge_fabricated_evidence_rejected():
    llm=Judge([{'items':[{'index':0,'label':1,'reason':'支持','evidence':'捏造'}]}])
    assert evaluation.judge_claims(llm,['a'],[{'text':'a'}],kind='faithfulness')['status']=='error'

def test_empty_context_zero_and_refusal_null():
    assert evaluation.judge_claims(None,['事实'],[],kind='context_recall')['score']==0
    row=evaluation.evaluate_judged_case(Judge([{'claims':[]}]),{'reference_claims':[]},'无法回答',[])
    assert row['faithfulness']['score'] is None and row['context_recall']['score'] is None

def test_eval_dataset_validation_and_no_key(monkeypatch):
    folder=ROOT/'scripts/eval_cases'
    data=evaluation.evaluate_cases(folder,limit=5,validate_only=True)
    assert data['case_count']==5 and data['document_count']==5 and data['metrics'] is None
    monkeypatch.setattr(pipeline,'llm_available',lambda:False)
    data=evaluation.evaluate_cases(folder,limit=5)
    assert data['status']=='blocked_missing_model_key' and data['metrics'] is None

def test_qa_observer_is_actual_search(monkeypatch):
    from app.services.query import SearchResult
    found=SearchResult()
    monkeypatch.setattr(pipeline,'search_chunks',lambda *a,**kw:found)
    seen=[]
    answer=pipeline.answer_question(None,question='问题',doc_ids=[7],retrieval_observer=seen.append)
    assert seen==[found] and answer.insufficient

# 下列用例验证交给徐张睿/沈文驰的共享文件补丁。
@pytest.mark.parametrize('correct,answer,expected',[('A','B',False),('B','A',False),('A','正确',True),
    ('B','错误',True),('A','胡乱',False),('胡乱','胡乱',False)])
def test_integration_judge_scoring(correct,answer,expected):
    assert service._judge('judge',correct,answer) is expected

def test_integration_shortfall(db,monkeypatch):
    conn,sid=db
    conn.execute("UPDATE sessions SET status='success' WHERE session_id=?",(sid,))
    repo.save_note(conn,user_id=1,session_id=sid,course_name='测试',content_type='note',content='事务')
    nid=conn.execute('SELECT note_id FROM notes').fetchone()[0]
    repo.save_note_items(conn,nid,[{'name':'事务','definition':'原子操作集合','evidence':[]}])
    tid=service.create_test(conn,user_id=1,session_id=sid,question_count=5)
    monkeypatch.setattr(service,'_agent_items',lambda *a,**kw:[single(question_type='judge',options=['正确','错误'])])
    service.build_items(conn,tid,question_types=['judge'])
    paper=service.get_test(conn,test_id=tid,user_id=1)
    assert (paper['target_count'],paper['actual_count'],paper['shortfall'])==(5,1,True)
    assert paper['items'][0]['question_type']=='judge' and 'answer' not in paper['items'][0]
    result=service.submit_test(conn,test_id=tid,user_id=1,answers=[{'item_id':paper['items'][0]['item_id'],'answer':'B'}])
    assert result['score']==0

def test_multiple_knowledge_points_share_one_chunk(monkeypatch):
    points=KP+[{'name':'隔离性','definition':'并发事务互不干扰','chunk_key':'k1','page':3}]
    install(monkeypatch,{'items':[single(),single(knowledge_name='隔离性',stem='隔离性说明什么？')]})
    items=quiz.generate_quiz_items(None,session_id=1,knowledge_points=points,count=2)
    assert {x['knowledge_name'] for x in items}=={'事务','隔离性'}

def test_cases_use_pdf_and_actual_retrieval(monkeypatch):
    class Model:
        usage=type('Usage',(),{'summary':lambda self:{'test_double':True}})()
        def json_call(self,system,user,**kw):
            payload=json.loads(user)
            if '只根据contexts' in system:
                return {'items':[{'index':i,'label':0,'reason':'测试桩未判定支持','evidence':''}
                                 for i,_ in enumerate(payload['claims'])]}
            if '原子事实主张' in system:
                return {'claims':['这是测试桩回答']}
            assert 'reference' not in payload and 'reference_claims' not in payload
            return {'answer':'这是测试桩回答','citations':[e['chunk_key'] for e in payload.get('evidence',[])][:1]}
    model=Model()
    monkeypatch.setattr(pipeline,'llm_available',lambda:True)
    monkeypatch.setattr(pipeline,'get_llm',lambda:model)
    monkeypatch.setattr('app.services.llm.get_llm',lambda:model)
    record=evaluation.evaluate_cases(ROOT/'scripts/eval_cases',limit=1)
    assert len(record['records'])==1
    row=record['records'][0]
    assert row['status']=='ok' and row['retrieved_contexts']
    assert row['faithfulness']['score']==0
    assert record['metadata']['doc_map']['se-testing']>0
