-- 3번 3차(T26·T27) + 4번 ④: RULE-K01-002 를 대상 지정(차단)에서 전역 지시로 바꾸고, RISS04·05 대상 2개를 뺌. 청크·임베딩은 그대로
delete from kb.rule_targets where rule_id='RULE-K01-002' and chunk_id in ('CHK-K01-RISS04-001','CHK-K01-RISS05-001');
update kb.operating_rules set enforcement='directive', apply_mode='global', condition_text='항상', warning_text=null where rule_id='RULE-K01-002';
