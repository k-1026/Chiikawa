"""기획안 저장 구조: 기관 → 축제 연도 → 기획안 → 버전(임시저장·저장), 최종 선정은 기관·연도마다 하나.

- 기획안은 '기관'의 것이다. 계정은 작성자(author_id)·담당자(owner_id) 기록으로만 연결한다.
  계정을 사용 중지해도 기획안은 남고, 최고관리자가 담당자를 바꿀 수 있다. 삭제 기능은 없다.
- 저장본은 고치지 않는다. 고치면 새 버전이 생긴다. 임시저장은 같은 버전에 덮어쓴다.
- 보기: 저장본은 같은 기관 모두, 임시저장은 담당자만. 수정: 담당자만. 다른 사람은 복사해서 새로 만든다.
- 외주업체 계정은 자기가 담당자인 기획안만 본다. 기관 직원이 맡기거나(delegate) 되찾는다. 최종 선정은 못 한다.
- 지금 작업 중인 내용은 기존 workspaces 표에 그대로 두고, 저장할 때 그 사본을 버전으로 남긴다.
"""
import json
import re
import secrets

from auth_v06 import Error, now

# 버전에 담는 작업 내용. 옛 대화 보관본(archives)은 버전마다 복사하지 않는다.
SNAPSHOT = ('messages', 'conditions', 'plan', 'goods', 'condition_inputs', 'review', 'agent')
LABELS = {'year': '개최 연도', 'host': '주최·주관', 'concept': '컨셉', 'programs': '프로그램', 'scale': '관람객 규모',
          'theme': '테마', 'period': '개최 기간', 'place': '장소', 'budget_total': '예산', 'target': '대상',
          'partners': '협력기관', 'narr': '설명 글', 'schedule': '일정표', 'budget': '예산표', 'public': '공공데이터 근거',
          'festival_name': '축제 이름', 'goal': '핵심 목표', 'necessity': '필요성', 'visitors': '예상 관람객'}


def _new_id():
    return secrets.token_hex(12)


def _year(w):
    m = re.search(r'20\d\d', str((w.get('conditions') or {}).get('year', '')))
    if not m:
        raise Error('조건·기획봇의 조건에서 개최 연도를 입력·저장한 뒤 저장해 주세요.')
    return int(m[0])


def _changed(old, new):
    """직전 버전과 달라진 항목 이름(최대 4개)."""
    names = []
    for part in ('conditions', 'plan'):
        a, b = old.get(part) or {}, new.get(part) or {}
        for k in list(dict.fromkeys([*a, *b])):
            if a.get(k) != b.get(k):
                label = LABELS.get(k, '기획 내용')
                if label not in names:
                    names.append(label)
    if old.get('goods_ids') != new.get('goods_ids'):
        names.append('굿즈')
    if not names:
        return '바뀐 항목 없음' if old.get('messages') == new.get('messages') else '대화'
    return ', '.join(names[:4]) + (' 외 %d개' % (len(names) - 4) if len(names) > 4 else '') + ' 변경'


def _plan(db, plan_id):
    r = db.execute('SELECT * FROM plans WHERE id=?', (str(plan_id)[:40],)).fetchone()
    return dict(r) if r else None


def _version(store, u, version_id):
    """볼 수 있는 버전만 (기획안, 버전)으로 돌려준다. 권한이 없으면 '없음'과 같게 답한다."""
    with store.db() as db:
        r = db.execute('SELECT * FROM plan_versions WHERE id=?', (str(version_id)[:40],)).fetchone()
        v = dict(r) if r else None
        plan = _plan(db, v['plan_id']) if v else None
    mine = plan and plan['owner_id'] == u['id']
    org_wide = not u.get('agency') and (u['role'] == 'owner' or (plan and plan['org_id'] == u['org_id']))
    visible = plan and (mine or org_wide) and (mine or v['state'] == 'saved')
    if not visible:
        raise Error('기획안을 찾을 수 없습니다.', 404)
    return plan, v


def save(store, u, w, state, goods_ids, title=''):
    """지금 작업(w)을 임시저장 또는 저장한다. 갱신한 작업을 함께 돌려준다."""
    if state not in ('draft', 'saved'):
        raise Error('저장 방식을 선택해 주세요.')
    if state == 'saved' and not w.get('plan'):
        raise Error('저장하려면 기획안 초안이 있어야 합니다. 지금은 임시저장을 이용해 주세요.')
    year = _year(w)
    snap = {k: w.get(k) for k in SNAPSHOT}
    snap['goods_ids'] = list(goods_ids)
    raw = json.dumps(snap, ensure_ascii=False)
    source = w.get('source') or {}
    t = now()
    with store.db() as db:
        db.execute('BEGIN IMMEDIATE')
        plan = _plan(db, source.get('plan_id')) if source.get('plan_id') else None
        # 담당자가 아니거나 연도가 바뀌면 원본은 두고 새 기획안으로 만든다.
        if plan and (plan['owner_id'] != u['id'] or plan['year'] != year):
            plan = None
        if plan is None:
            name = str(title).strip()[:80] or str((w.get('plan') or {}).get('festival_name') or '').strip()[:80] or '대사투 기획안'
            plan = {'id': _new_id()}
            db.execute('INSERT INTO plans(id,org_id,year,title,author_id,owner_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)',
                       (plan['id'], u['org_id'], year, name, u['id'], u['id'], t, t))
            parent, draft, number = None, None, 1
        else:
            rows = [dict(r) for r in db.execute('SELECT id,number,state,parent_id FROM plan_versions WHERE plan_id=? ORDER BY number', (plan['id'],)).fetchall()]
            draft = next((r for r in rows if r['state'] == 'draft'), None)
            # 작성 중인 임시저장이 있는데 다른 저장본을 열어 저장하면, 임시저장을 말없이 덮어쓰지 않는다.
            if draft and source.get('version_id') != draft['id']:
                raise Error('이 기획안에는 작성 중인 임시저장(v%d)이 있어요. 내 기획안에서 그 버전을 이어서 작성해 주세요.' % draft['number'], 409)
            number = draft['number'] if draft else rows[-1]['number'] + 1
            parent = draft['parent_id'] if draft else source.get('version_id')
        base = None
        if parent:
            r = db.execute('SELECT data FROM plan_versions WHERE id=? AND plan_id=?', (parent, plan['id'])).fetchone()
            base = json.loads(r[0]) if r else None
        note = _changed(base, snap) if base else '원본'
        if draft:
            vid = draft['id']
            db.execute('UPDATE plan_versions SET state=?,data=?,change_note=?,updated_at=? WHERE id=?', (state, raw, note, t, vid))
        else:
            vid = _new_id()
            db.execute('INSERT INTO plan_versions(id,plan_id,number,state,data,parent_id,change_note,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',
                       (vid, plan['id'], number, state, raw, parent if base else None, note, u['id'], t, t))
        db.execute('UPDATE plans SET updated_at=? WHERE id=?', (t, plan['id']))
    w['source'] = {'plan_id': plan['id'], 'version_id': vid, 'number': number, 'state': state}
    return store.save_workspace(u['id'], w), {'plan_id': plan['id'], 'version_id': vid, 'number': number, 'state': state}


def listing(store, u):
    """우리 기관의 기획안 목록(내용은 빼고). 최고관리자는 모든 기관을 본다."""
    everything = u['role'] == 'owner' and not u.get('agency')
    with store.db() as db:
        if u.get('agency'):   # 외주: 지금 맡은 기획안만
            sql, args = 'SELECT * FROM plans WHERE owner_id=? AND org_id=?', (u['id'], u['org_id'])
        else:
            sql, args = 'SELECT * FROM plans' + ('' if everything else ' WHERE org_id=?'), (() if everything else (u['org_id'],))
        plans = [dict(r) for r in db.execute(sql + ' ORDER BY year DESC,updated_at DESC', args).fetchall()]
        finals = {(r['org_id'], r['year']): r['version_id'] for r in db.execute('SELECT org_id,year,version_id FROM plan_finals').fetchall()}
        people = {r['id']: dict(r) for r in db.execute('SELECT id,name,org_id,status,agency FROM users').fetchall()}
        out = []
        for plan in plans:
            mine = plan['owner_id'] == u['id']
            rows = [dict(r) for r in db.execute('SELECT id,number,state,parent_id,change_note,updated_at FROM plan_versions WHERE plan_id=? ORDER BY number', (plan['id'],)).fetchall()]
            numbers = {r['id']: r['number'] for r in rows}
            final_id = finals.get((plan['org_id'], plan['year']))
            versions = [{'id': r['id'], 'number': r['number'], 'state': r['state'], 'note': r['change_note'],
                         'from_number': numbers.get(r['parent_id']), 'updated_at': r['updated_at'], 'final': r['id'] == final_id}
                        for r in rows if mine or r['state'] == 'saved']
            if not versions:
                continue
            owner, author = people.get(plan['owner_id'], {}), people.get(plan['author_id'], {})
            out.append({'id': plan['id'], 'org_id': plan['org_id'], 'year': plan['year'], 'title': plan['title'], 'mine': mine,
                        'owner_name': owner.get('name', '이전 담당자'), 'author_name': author.get('name', '이전 담당자'),
                        'owner_active': owner.get('status') == 'approved', 'owner_agency': owner.get('agency') or '',
                        'can_take_back': bool(owner.get('agency')) and not u.get('agency') and u['role'] != 'owner' and (plan.get('delegated_by') or 0) in (0, u['id']),   # 최고관리자는 담당자 변경으로
                        'versions': versions})
    result = {'plans': out}
    if everything:
        result['people'] = [{'id': i, 'name': r['name'], 'org_id': r['org_id']} for i, r in people.items() if r['status'] == 'approved' and not r.get('agency')]
    return result


def view(store, u, version_id):
    """버전 내용을 읽기만 한다(작업 화면은 바꾸지 않는다). 버전 나란히 비교에 쓴다."""
    from plan_schema_v06 import normalize_plan
    plan, v = _version(store, u, version_id)
    snap = json.loads(v['data'])
    return {'plan_id': plan['id'], 'version_id': v['id'], 'number': v['number'], 'state': v['state'],
            'note': v['change_note'], 'updated_at': v['updated_at'], 'plan': normalize_plan(snap.get('plan')) if snap.get('plan') else None}


def open_version(store, u, version_id, current):
    """버전을 작업 화면으로 가져온다. 담당자면 이어서 작성, 아니면 복사본(새 기획안)이 된다."""
    plan, v = _version(store, u, version_id)
    snap = json.loads(v['data'])
    mine = plan['owner_id'] == u['id']
    w = {k: snap[k] for k in SNAPSHOT if snap.get(k) is not None}
    if u.get('agency') and plan['author_id'] != u['id']:
        # 외주에게 맡긴 기획안: 기관 직원의 AI 대화·첨부 기록은 넘기지 않고 기획 내용만 준다
        w.pop('messages', None)
        w.pop('agent', None)
    w.setdefault('plan', None)
    w['archives'] = current.get('archives', [])
    if mine:
        w['source'] = {'plan_id': plan['id'], 'version_id': v['id'], 'number': v['number'], 'state': v['state']}
    else:
        w['review'] = None  # 남의 검토 확인을 내 확인으로 쓰지 않는다
        w['source'] = None
    full = {'messages': [], 'conditions': {}, 'plan': None, 'goods': []}
    full.update(w)
    import marketing_v06
    marketing_v06.keep(current, full)
    return store.save_workspace(u['id'], full), (snap.get('goods_ids') or []) if mine else None


def set_final(store, u, version_id):
    """저장본 하나를 그 기관·연도의 최종 선정본으로 표시한다(이전 표시는 옮겨진다)."""
    plan, v = _version(store, u, version_id)
    if u.get('agency'):
        raise Error('최종 선정은 기관 담당자가 해요.', 403)
    holder = store.user(plan['owner_id']) or {}
    agency_plan = bool(holder.get('agency')) and plan['org_id'] == u['org_id']   # 외주가 맡은 기획안은 같은 기관 직원이 고른다
    if plan['owner_id'] != u['id'] and u['role'] != 'owner' and not agency_plan:
        raise Error('최종 선정은 담당자만 할 수 있어요.', 403)
    if v['state'] != 'saved':
        raise Error('저장한 버전만 최종 선정할 수 있어요.')
    with store.db() as db:
        db.execute('INSERT OR REPLACE INTO plan_finals(org_id,year,version_id,set_by,set_at) VALUES(?,?,?,?,?)',
                   (plan['org_id'], plan['year'], v['id'], u['id'], now()))
    return {'plan_id': plan['id'], 'version_id': v['id']}


def assign(store, u, plan_id, user_id):
    """담당자 인계(최고관리자). 처음 작성자 기록은 남긴다."""
    if u['role'] != 'owner':
        raise Error('담당자 변경은 최고관리자만 할 수 있어요.', 403)
    target = store.user(user_id if isinstance(user_id, int) else 0)
    with store.db() as db:
        db.execute('BEGIN IMMEDIATE')
        plan = _plan(db, plan_id)
        if not plan:
            raise Error('기획안을 찾을 수 없습니다.', 404)
        if not target or target['status'] != 'approved' or target['org_id'] != plan['org_id']:
            raise Error('같은 기관의 승인된 사용자를 선택해 주세요.')
        t = now()
        db.execute('UPDATE plans SET owner_id=?,delegated_by=0,updated_at=? WHERE id=?', (target['id'], t, plan['id']))
        # 인계받은 임시저장은 넘긴 날부터 다시 보관한다.
        db.execute("UPDATE plan_versions SET updated_at=? WHERE plan_id=? AND state='draft'", (t, plan['id']))
    before = store.user(plan['owner_id']) or {}
    if before.get('agency') and before['id'] != target['id']:
        _withdraw(store, before, plan['id'])
    return {'plan_id': plan['id'], 'owner_id': target['id']}


def _withdraw(store, holder, plan_id):
    """외주 작업 화면에 열어 둔 기획안 사본을 거둔다(되찾은 뒤에는 볼 수 없게)."""
    hw = store.workspace(holder['id'])
    if (hw.get('source') or {}).get('plan_id') == plan_id:
        store.save_workspace(holder['id'], {'messages': [], 'conditions': {}, 'plan': None, 'goods': [], 'archives': hw.get('archives', []), 'source': None})


def delegate(store, u, plan_id, user_id):
    """기관 직원이 기획안을 같은 기관의 외주 계정에 맡기거나, 외주에게 맡긴 기획안을 되찾는다."""
    store.require_staff(u)
    target = store.user(user_id if type(user_id) is int else 0)
    with store.db() as db:
        db.execute('BEGIN IMMEDIATE')
        plan = _plan(db, plan_id)
        if not plan or (u['role'] != 'owner' and plan['org_id'] != u['org_id']):
            raise Error('기획안을 찾을 수 없습니다.', 404)
        holder = store.user(plan['owner_id']) or {}
        held_by_agency = bool(holder.get('agency'))
        # 맡긴 기획안은 맡긴 사람(또는 최고관리자)만 되찾거나 다른 외주로 옮긴다. 외주가 직접 만든 기획안은 같은 기관 직원 누구나.
        delegator = plan.get('delegated_by') or 0
        may_move = u['role'] == 'owner' or (held_by_agency and delegator in (0, u['id']))
        if not (plan['owner_id'] == u['id'] or may_move):
            raise Error('내가 담당하거나 내가 맡긴 기획안만 옮길 수 있어요.', 403)
        handing = bool(target and target.get('agency'))
        taking_back = bool(target and target['id'] == u['id'] and held_by_agency)
        if not target or target['org_id'] != plan['org_id'] or not (handing or taking_back):
            raise Error('같은 기관의 외주 계정을 선택해 주세요.')
        if handing:
            try:
                store.require_access(target)
            except Error:
                raise Error('이용 기간이 남은 승인된 외주 계정에만 맡길 수 있어요.') from None
        t = now()
        db.execute('UPDATE plans SET owner_id=?,delegated_by=?,updated_at=? WHERE id=?',
                   (target['id'], (delegator if held_by_agency and delegator else u['id']) if handing else 0, t, plan['id']))
        db.execute("UPDATE plan_versions SET updated_at=? WHERE plan_id=? AND state='draft'", (t, plan['id']))
    if held_by_agency:
        _withdraw(store, holder, plan['id'])
    store.event(u['id'], 'plan_delegate' if handing else 'plan_take_back', target['id'], plan['id'])
    return {'plan_id': plan['id'], 'owner_id': target['id']}
