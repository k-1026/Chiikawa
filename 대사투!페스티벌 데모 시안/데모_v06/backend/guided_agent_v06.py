"""A bounded planning run: extract user conditions, research, draft, then human review.
No approval is inferred from an AI recommendation. Missing figures remain missing.
"""
import json
import re
from pathlib import Path
from conditions_v06 import require_conditions,UNKNOWN
from plan_schema_v06 import normalize_plan,apply_fixed,apply_conditions,previous_for_ai,schedule_headers,condition_values,is_blank
KEYS=('year','host','concept','programs','scale','theme','period','place','budget_total','target','goal','stay_link')
GUIDE_DIR=Path(__file__).resolve().parent.parent/'ai_v06'/'지침'
# 단계 진행 규칙은 md 에 두고 코드가 읽어 시스템 프롬프트에 넣는다.
RULES='\n'+(GUIDE_DIR/'guided_rules.md').read_text(encoding='utf-8').strip()+'\n'

def extract_brief(orch,w,question,file_context,model=None):
    descriptions={'year':'개최 연도만, 예: 2027. 없으면 생략','host':'주최 또는 주관 기관. 미정이면 미입력','concept':'축제의 핵심 컨셉만. 예: 지역 사투리 체험','programs':'희망 프로그램명만','scale':'운영 규모·예상 관람객. 임의 수치 금지','theme':'주제/테마만','period':'개최 기간','place':'개최 장소','budget_total':'사용자 예산 범위 또는 산정 요청/미입력','target':'관람객 대상 집단','goal':'핵심 목표','stay_link':'사용자가 말한 숙박·상권·체류 장치 내용만. 일반 기획 작업 지시는 이 필드에 넣지 않는다.'}
    props={k:{'type':'string','description':descriptions[k]} for k in KEYS}
    schema={'type':'object','properties':{'intent':{'type':'string','enum':['plan','question']},'conditions':{'type':'object','properties':props,'additionalProperties':False}},'required':['intent','conditions'],'additionalProperties':False}
    prompt='기존 조건:'+json.dumps(w['conditions'],ensure_ascii=False)+'\n이전 대화:'+json.dumps(w['messages'][-12:],ensure_ascii=False)[:20000]+'\n첨부 참고:'+file_context[:60000]+'\n최신 사용자 요청:'+question
    text=(model or orch.MODEL).ask(prompt,system=orch.DEFS['brief']['prompt'],schema=schema)
    data=json.loads(text)
    if not isinstance(data,dict) or data.get('intent') not in ['plan','question'] or not isinstance(data.get('conditions'),dict):raise ValueError('invalid brief')
    return {'intent':data['intent'],'conditions':{k:v[:200] for k,v in data['conditions'].items() if k in KEYS and isinstance(v,str) and v.strip()}}

def research_answer(orch,content,has_files=False,model=None):
    # 첨부가 있으면 웹 검색을 하는 서브에이전트는 부를 수 없다.
    return orch.run(content,extra_system='\n'+RULES,only=['doc_searcher','data_analyst'] if has_files else None,**({'model':model} if model else {}))

def closing(text,next_line):
    # Enforce the product's next action even if the model repeats an old sign-off.
    paragraphs=re.split(r'\n\s*\n',str(text).strip())
    while paragraphs and re.search(r'(편하게\s*말씀|추가로\s*조정하고\s*싶|다른\s*도움이\s*필요|궁금한\s*점이\s*있으시면)',paragraphs[-1]):paragraphs.pop()
    return '\n\n'.join(paragraphs)+'\n\n'+next_line

def run_guided(orch,planner,w,question,file_context,attachments,choice=None):
    model=choice.writer if choice else None
    require_conditions(w['conditions'])
    brief=extract_brief(orch,w,question,file_context,model)
    # AI 가 '미입력' 같은 빈 값을 돌려줘도 담당자가 저장한 조건은 덮지 않는다.
    stated={k:v for k,v in brief['conditions'].items() if not is_blank(v) and v.strip().lower() not in UNKNOWN}
    conditions={**w['conditions'],**stated}
    require_conditions(conditions)
    history='\n'.join(m['role']+': '+m['content'][:2500] for m in w['messages'][-20:])
    content=RULES+'\n실행 모드:'+brief['intent']+'\n조건표:'+json.dumps(conditions,ensure_ascii=False)+'\n선택 굿즈:'+json.dumps(w['goods'],ensure_ascii=False)+'\n현재 초안:'+json.dumps(w['plan'],ensure_ascii=False)[:12000]+'\n이전 대화:'+history+'\n첨부 자료:'+file_context+'\n최신 요청:'+question
    response=research_answer(orch,content,bool(file_context),model);answer=response.get('reply')
    if not answer:raise ValueError('empty agent answer')
    w={**w,'conditions':conditions,'messages':[*w['messages'],{'role':'user','content':question,'attachments':attachments},{'role':'assistant','content':str(answer)}]}
    stages=[{'label':'사용자 요청·조건 정리','status':'done'},{'label':'지침·근거를 참고한 답변 작성','status':'done'}]
    if brief['intent']=='plan':
        selections={'conditions':conditions,'selected_goods':w['goods'],'previous_draft':previous_for_ai(w['plan']),'schedule_days':schedule_headers(condition_values(conditions).get('period','')),'user_attachments_reference_only':file_context,'workflow_rules':RULES,'research_report_reference_only':str(answer)[:30000],'approval_state':'검토용 초안. 담당자가 확정하지 않은 조건·주제·아이디어·예산·최종 승인은 확인 필요로 표시한다.'}
        transcript=[{'role':m['role'],'text':m['content']} for m in w['messages']]
        fields=planner.write_plan(transcript,json.dumps(selections,ensure_ascii=False),**({'choice':choice} if choice else {}))
        if not isinstance(fields,dict):raise ValueError('invalid plan')
        w['plan']=apply_fixed(normalize_plan(dict(apply_conditions(fields,conditions),public=(w['plan'] or {}).get('public'))),generated=True)
        stages.append({'label':'고정 양식 기획안 초안 작성','status':'done'})
        next_action={'page':'review','label':'다음: 담당자 최종 검토','description':'초안 생성을 이어서 완료했습니다. 조건·주제·프로그램·예산의 결정 사항과 미정 항목을 담당자가 최종 검토에서 확인하세요.'}
        try:
            import checks_v06
            found=len(checks_v06.run(w['plan'],conditions)['findings'])
        except Exception:
            found=0   # 검사에 실패해도 만든 초안은 돌려준다
        if found:next_action['description']+=' 자동 검사에서 확인이 필요한 항목이 %d건 있어요. 07 최종 검토 위쪽에서 확인하세요.'%found
    else:
        next_action={'page':'results' if w['plan'] else 'conditions','label':'다음: 기획 결과 확인' if w['plan'] else '다음: 조건 선택','description':'답변을 기존 기획과 대조하세요.' if w['plan'] else '정리한 조건을 확인하고 조사·기획을 이어서 진행하세요.'}
    w['messages'][-1]['content']=closing(answer,next_action['description'])
    w['agent']={'stages':stages,'next':next_action}
    return {'workspace':w,'answer':w['messages'][-1]['content'],'steps':response.get('steps',[]),'next_action':next_action}
