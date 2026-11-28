"""一次真实Agent出题验收；使用已完成整理的本地session，不保存密钥。"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.agents.pipeline import llm_available
from app.agents.quiz import generate_quiz_items
from app.db.conn import business_db
from app.services.quiz import _load_knowledge_points

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--session-id',type=int,required=True)
    p.add_argument('--count',type=int,default=5)
    p.add_argument('--question-types',nargs='+',choices=['single','judge'],default=['single','judge'])
    p.add_argument('--output',type=Path,default=Path('reports/cyh-real-quiz.json'))
    args=p.parse_args()
    if not llm_available():
        p.exit(2,'未配置模型密钥；本次未执行真实出题。\n')
    with business_db() as conn:
        session=conn.execute('SELECT status FROM sessions WHERE session_id=?',(args.session_id,)).fetchone()
        if session is None or session['status'] not in {'success','partial'}:
            p.exit(2,'请先上传材料并完成整理，提供其真实session-id。\n')
        items=generate_quiz_items(conn,session_id=args.session_id,
            knowledge_points=_load_knowledge_points(conn,args.session_id),count=args.count,
            question_types=args.question_types)
    report={'created_at':datetime.now(timezone.utc).isoformat(),'session_id':args.session_id,
            'target_count':args.count,'actual_count':len(items),'shortfall':len(items)<args.count,
            'question_types':args.question_types,'items':items}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('真实出题完成，实际题数：',len(items),'；结果：',args.output)
if __name__=='__main__': main()
