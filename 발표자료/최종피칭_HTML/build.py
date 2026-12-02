import os, shutil, html
from PIL import Image
W="/Users/omju/CJ 올리브네트워크 llm 아카데미/p_대구로컬축제 에이전트/.claude/worktrees/trusting-rhodes-34081b"
Q=W+"/../quirky-franklin-4d801a/발표자료/원페이지"
OUT=W+"/발표자료/최종피칭_HTML"; A=OUT+"/assets"; os.makedirs(A,exist_ok=True)
def img(src,name,w=2200):
    im=Image.open(src)
    if im.width>w: im=im.resize((w,round(im.height*w/im.width)),Image.LANCZOS)
    im.save(A+"/"+name)
img(Q+"/04_S0-S11_단계흐름_PPT.png","stages.png")
img(W+"/발표자료/원페이지/05_커리큘럼_강의내용_원페이지.png","curriculum.png")
D=W+"/대사투!페스티벌 데모 시안/데모_v06/assets_v06"
img(D+"/hero_daekimi.png","dk.png",700); img(D+"/hero_oejimong.png","om.png",700)
G=W+"/캐릭터 정보/goods/"
img(G+"분리형스티커_18종_v02/대키미_외지몽_궁서체_분리형스티커_18종_v02.png","g1.png",800)
img(G+"마그넷_대화짝꿍형_2종_v01/대키미_외지몽_마그넷_상품샘플_v01.png","g2.png",800)
img(G+"얼라별_에코백_확정제작패키지_v01/00_전달파일/01_크림아이보리_확정상품이미지.png","g3.png",800)
img(G+"머리띠_최종사진기준_재현패키지_v02/00_전달파일/DK-HB01_대키미_6방향_기준.png","g4.png",800)

def need(nums,title,desc,cls=""):
    return f'<div class="need {cls}" data-n="{nums}" data-t="{html.escape(title)}"><span>자료 필요 #{nums}</span><b>{title}</b><p>{desc}</p></div>'
def lab(k): return f'<i class="lb {k}">{k}</i>'
slides=[]
def S(sec,title,msg,body,src=""):
    slides.append(f'<section class="slide"><div class="sec">{sec}</div><h2>{title}</h2><div class="msg">{msg}</div><div class="body">{body}</div><div class="src">{src}</div></section>')
def table(rows,cls=""):
    h="".join(f"<th>{c}</th>" for c in rows[0])
    b="".join("<tr>"+"".join(f"<td>{c}</td>" for c in r)+"</tr>" for r in rows[1:])
    return f'<table class="{cls}"><tr>{h}</tr>{b}</table>'
def cards(items,n=3):
    return f'<div class="grid c{n}">'+"".join(f'<div class="card"><h3>{a}</h3>{b}</div>' for a,b in items)+'</div>'
def ag(n,d,c=""): return f'<div class="ag {c}"><code>{n}</code><p>{d}</p></div>'
ARCH=('<div class="arch">'+ag("orchestrator","담당자 요청을 나눠 맡기고 보고를 모아 답한다","top")
 +'<h4>조사 서브에이전트 4</h4><div class="grid c4">'+ag("doc_searcher","세부지침 문서 검색")+ag("data_analyst","축제 수치 표 조회·계산")+ag("web_searcher","외부 사실 웹 검색")+ag("researcher","웹 검색이 못 찾은 것만 재조사")+'</div>'
 +'<h4>단일 작업 에이전트 8</h4><div class="grid c4">'+ag("brief","요청 분류·조건 추출")+ag("planner","기획안 항목 정리")+ag("narrative_writer","기획안 장별 설명 글")+ag("attachment_reader","첨부 문서·이미지 읽기")+ag("concept_translator","컨셉 → 이미지용 영어 구절")+ag("carousel_writer","인스타 캐러셀 문구")+ag("reference_analyst","참고 영상 → 동작 시간표")+ag("goods_recommender","굿즈 품목 후보·이유")+'</div></div>')
E="Ⅰ. 주제와 기획 (20)"; F="Ⅱ. AI·학습 내용 활용 (30)"; R="Ⅲ. 수행 결과와 개선 (30)"; M="Ⅰ. 주제와 기획 · 시장·BM"; Z="Ⅴ. 마무리 (구성·전달 20)"

slides.append(f'<section class="slide cover"><div><div class="sec">팀 먼크이성 · AX 크리에이티브 트랙</div><h1>대사투!<br>순환형 축제 기획<br>AI 에이전트</h1><p>대구 사투리 축제를 해마다 이어서 기획하도록 돕는 에이전트</p></div><div class="chars"><img src="assets/dk.png"><img src="assets/om.png"></div></section>')
S(E,"대구는 스쳐 가는 도시, 축제 결과는 다음 해로 이어지지 않는다","담당자는 해마다 처음부터 다시 기획한다 "+lab("가설"),
 '<div class="grid c3">'+"".join(f'<div class="card num"><em>{v}</em><b>{k}</b><p>{s}</p></div>' for v,k,s in [("-1.5%","체류시간 (전년 대비)","언론 보도 기준(데이터랩 인용) · 원자료 확인 중"),("1.0%","서울 유입 (경북 74.7%)","언론 보도 기준 · 원자료 확인 중"),("93.7%","지역축제 재원 공공 의존","한국문화관광연구원 발표 인용 기사 · 1,266개 축제")])+'</div>'+need("17","통계 원자료","93.7%와 체류·유입 수치의 원보고서 이름·연도·링크","h130"),
 "출처: 경북매일 2026-07-10(데이터랩 인용), 연구원 발표 인용 기사")
S(E,"대상: 우리가 돕는 사람은 축제 기획 담당자다","담당자의 불편을 풀고, 방문객 변화는 결과 지표로 잰다",
 cards([("주 사용자 · 공공기관 축제 기획 담당자","<ul><li>해마다 조사와 기획을 반복</li><li>결과·단가가 다음 해 입력으로 남지 않음</li><li>근거 확인에 드는 수고</li></ul>"+lab("가설")),("결과 지표 · 방문객","<ul><li>1박 이상 비율</li><li>쿠폰 사용 수</li><li>사투리 콘텐츠 조회·공유</li></ul>"+lab("가설"))],2)+need("12","담당자 인터뷰 결과","인원, 날짜, 핵심 발언 2~3개","h170"))
S(E,"왜 사투리인가","고정관념으로 소비되는 자산을 축제의 중심에 둔다",
 cards([("① 고정관념으로 소비","국립국어원 2025: 방언 유지 필요 <b>59.2%</b><br><small>뉴시스 2026-01-27 보도 기준</small>"),("② 축제급 사례가 드묾","안동 사투리 경연, 제주어말하기대회는 경연·학생 단위 "+lab("해석")),("③ 체류·상권의 매개","토론대회·음식·마스코트·온라인 전 영역에 사투리를 연결 "+lab("가설"))])+need("17","59.2% 원보고서","「국민의 언어 의식 조사」 원문의 문항과 쪽수","h150"))
S(E,"결과물: 해마다 이어지는 순환형 에이전트","조건 → 조사 → 기획 → 기획서·마케팅 결과물 → 운영 → 성과·피드백 → 다음 해",
 '<div class="chain">'+"<s>▶</s>".join(f"<span>{x}</span>" for x in ["조건","조사","기획","기획서<br>마케팅 결과물","운영","성과·피드백"])+'<s>↻</s><span class="dk">다음 해</span></div>'+table([["","조건","조사","기획","운영","성과·피드백"],["AI","빠진 입력 질문","자료·근거 정리","초안·평가","운영안 초안","결과 정리·판정 초안"],["사람","조건 확정 (S1)","—","주제(S4)·아이디어(S6)·기획안(S10) 승인","축제 개최","판정 (S11)"]])+need("30","순환 루틴 원페이지","재료가 모이면 제가 이미지로 만듭니다","h130"))
S(E,"왜 이 방법인가: 용역·범용 챗봇과 비교","차이는 기억, 근거, 승인, 검증에 있다",
 table([["비교 축","용역 대행","범용 챗봇","우리 에이전트"],["전년 결과 재사용","계약 범위에 따라 다름","기본 설정으로는 하지 않음","04 결과 · 05 과제 · 단가표 → 다음 해 S0"],["근거 표기","보고서마다 다름","기본 설정으로는 하지 않음","근거 라벨 5종"],["사람 승인","납품 검수","대화마다 사용자 판단","게이트 5곳 (설계)"],["검증","수행사 내부","별도 장치 없음","단계 검증 · 재작업 최대 2회 (설계)"],["비용","건별 계약","구독료","월 구독 31만~156만 원 / B2B 별도 계약"]])+need("21·22","비용 비교 근거","기획 용역 계약 3~5건, 챗봇 구독료","h150"),
 "용역·챗봇 칸은 가안이에요. 확인한 근거로 바꿔야 합니다.")
S(M,"시장: 사투리를 축제의 대표 자산으로 쓰는 자리","사투리 활용 깊이 (0 없음 ~ 4 교류·확산) "+lab("해석"),
 '<div class="two"><div class="bars">'+"".join(f'<div><span>{n}</span><u style="--w:{w}%" class="{c}"></u><b>{v}</b></div>' for n,v,w,c in [("대구치맥페스티벌","0~1",20,""),("한글박물관 특별전","2",50,""),("안동 사투리 경연","3",75,""),("제주어말하기대회","3",75,""),("우리 축제 (설계)","4",100,"me")])+'</div>'+need("33","2축 포지셔닝 맵","콘텐츠 특화도 × 운영 주기. 점수 기준 확정 후 재작도","h400")+'</div>',"출처: 기존 최종 피칭 PDF의 포지셔닝 조사")
def funnel(items):
    return '<div class="grid c3">'+"".join(f'<div class="card num"><b>{k}</b><em>{v}</em><p>{c}</p></div>' for k,v,c in items)+'</div>'
S(M,"시장 ① 기획 용역 시장","축제 기획에 쓰는 용역비가 우리가 들어갈 시장 "+lab("추정"),
 funnel([("TAM · 전국 지역축제","약 242.8억","1,214개 × 2,000만 원"),("SAM · 매년 반복·기획문서 작성","약 170억","약 850개 × 2,000만 원"),("SOM · 대구","약 6.4억","32건 × 2,000만 원")])
 +table([["대구에서 우리가 얻는 구독 매출 (Pro 12개월 "+lab("가정")+")","보수 3건","기본 10건","확대 16건"],["우리 매출 (건당 1,140만 원)","3,420만 원","1억 1,400만 원","1억 8,240만 원"],["고객이 아끼는 비용 (건당 860만 원)","2,580만 원","8,600만 원","1억 3,760만 원"]])
 +need("18·19·21","용역비 평균과 축제 수 출처","기획 연구용역 3~5건, 1,214개·850개·32건 원자료. B2B 계약 매출은 금액 미정이라 제외","h130"),"2,000만 원은 광주 북구 1건(2026-11-27 보도, 체결 예정). 모든 대상 축제가 해마다 기획 용역을 쓴다고 가정했어요.")
S(M,"시장 ② 축제 참여 시장","축제에 올 수 있는 사람: 전국 → 영남권 → 대구와 관심 외지인 "+lab("추정"),
 funnel([("TAM · 전국 인구","약 5,108만","2026.08 행정안전부 기준"),("SAM · 영남권 (차로 2~3시간)","약 1,236만","대구·경북·경남·부산·울산 (2026.06 주민등록)"),("SOM · 대구 + 관심 외지인","265만~285만","대구 234.8만 + 외지인 30만~50만 (약 1,000만의 3~5% 가정)")])
 +'<div class="card">SOM은 실제 방문객 예측이 아니라 <b>접근할 수 있는 잠재 인원</b>이에요. 방문객·체류·소비는 개최 후에 측정해요.</div>'
 +need("17·26","인구 원자료와 방문 전환 근거","행정안전부 통계 링크, 외지인 관심층 3~5%의 근거, 목표 방문객 수","h130"),"출처: 기존 최종 피칭 PDF의 TAM·SAM·SOM (원자료 이번에 재확인하지 않음)")
S(M,"BM: 에이전트 구독료","월 구독 요금제 3종 + 공공기관·기업 도입은 B2B 별도 계약",
 table([["요금제","월 구독료 (부가세 별도)","구매자 지불 (부가세 포함)","월 크레딧","추가된 디자인","다 썼을 때 순마진"],["Starter","<s>290,000</s> → <b>₩310,000</b>","₩341,000","<s>650</s> → <b>750</b>","5건","30.8%"],["Pro","<s>860,000</s> → <b>₩950,000</b>","₩1,045,000","<s>2,400</s> → <b>2,800</b>","20건","30.2%"],["기관","<s>1,410,000</s> → <b>₩1,560,000</b>","₩1,716,000","<s>4,100</s> → <b>4,700</b>","30건","30.2%"]],"price")+need("신규","요금 산정 근거","크레딧 1개의 원가, 순마진 계산식, '추가된 디자인'의 뜻, 요금을 바꾼 이유","h170"),"B2B 계약 금액·범위는 미정 · 팀이 정한 요금표 "+lab("가정")+" · 순마진은 크레딧을 모두 썼을 때의 값")
S(M,"우리가 버는 수입 3곳","에이전트 구독료 · 축제 운영 수입 · 굿즈 수입 "+lab("가정"),
 '''<div class="grid c3 calc">
<div class="card"><h3>① 구독료 수입</h3><p>월 구독료 × 구독 건수 × 개월</p><label>요금제 <select id="plan"><option value="31">Starter 31만</option><option value="95" selected>Pro 95만</option><option value="156">기관 156만</option></select></label><label>구독 건수 <output></output><input id="sn" type="range" min="1" max="32" value="10"></label><label>이용 개월 <output></output><input id="sm" type="range" min="1" max="12" value="12"></label><em id="r1"></em></div>
<div class="card"><h3>② 축제 운영 수입</h3><p>우리가 받는 플리마켓 수수료(5.3%) + 기업 후원</p><label>셀러 수 <output></output><input id="a" type="range" min="10" max="200" value="50"></label><label>셀러당 매출(만 원) <output></output><input id="b" type="range" min="10" max="500" value="100" step="10"></label><label>후원사 수 <output></output><input id="e" type="range" min="0" max="20" value="10"></label><label>후원 기준액(만 원) <output></output><input id="f" type="range" min="10" max="1000" value="100" step="10"></label><em id="r2"></em></div>
<div class="card"><h3>③ 굿즈 수입</h3><p>판매량 × (판매가 − 원가)</p><label>판매량(개) <output></output><input id="c" type="range" min="100" max="10000" value="1000" step="100"></label><label>개당 이익(원) <output></output><input id="d" type="range" min="500" max="10000" value="3000" step="500"></label><em id="r3"></em></div></div>
<div class="total">연간 합계 시나리오 <b id="rt"></b></div>'''+need("24","수입 근거","구독 건수, 셀러 수·매출, 후원 기준액, 굿즈 원가·판매가","slim"),"슬라이더 기본값은 임시 가정이며 예측이 아니에요. 플리마켓 수수료율 5.3%만 C파트 확정값 · 사투리 축제 운영 수입은 우리 팀이 받는 구조 · 구독료와 운영 수입은 비용을 빼기 전 금액이에요.")
S(M,"손익: 운영비까지 넣으면","축제 운영비를 누가 내느냐에 따라 흑자와 적자가 갈려요 "+lab("가정"),
 '<div class="calc pl"><label class="bud">축제 총예산 '+lab("추정")+' <select id="bud"><option value="39480">1안 39,480만</option><option value="66675" selected>2안 66,675만</option><option value="97545">3안 97,545만</option></select></label>'
 +table([["항목 (연간, 만 원)","주최 예산이 운영비 부담","우리가 운영비 전액 부담"],["구독 이익 (구독료 × 순마진 <span id=\'mg\'></span>%)","<span class=\'p1\'></span>","<span class=\'p1\'></span>"],["축제 운영 수입 (수수료 + 후원)","<span class=\'p2\'></span>","<span class=\'p2\'></span>"],["굿즈 이익","<span class=\'p3\'></span>","<span class=\'p3\'></span>"],["축제 운영비","0","<span id=\'pc\'></span>"],["<b>남는 금액</b>","<b id=\'pa\'></b>","<b id=\'pb\'></b>"]],"plt")
 +'<div class="total">우리가 낼 수 있는 운영비의 한계 <b id="be"></b></div></div>'
 +need("신규","운영비 부담 구조와 우리 고정비","운영비를 내는 곳(주최 예산·보조금·우리), 인건비·서버·영업비, 운영 수입을 얻는 데 드는 비용","h130"),
 "앞 장의 슬라이더 값과 연동 · 순마진은 요금표의 '크레딧을 다 썼을 때' 값 · 팀 고정비와 세금은 빼지 않았어요 · 총예산은 2027 기획안의 추정 3안이에요.")
S(M,"비용: 기획 용역과 우리 계약 구조","공공기관·기업은 월 구독과 별도로 B2B 계약",
 table([["참고 사례","금액","성격","확인 상태"],["광주 북구 · 대표축제 발굴 기본계획 연구용역","2,000만 원","기획 연구","2026-11-27 보도, 체결 예정 · 부가세 표기 없음"],["군산 · 사후평가 용역","1,800만 원","평가","이전 조사값 · 원문 재확인 필요"],["대구 남구 · 문화관광재단 기본계획 연구용역","4,700만 원 (부가세 포함)","축제 기획 아님","검색 요약만 확인"],["대구포크페스티벌 · 운영 용역","7,240만 원 (부가세 포함)","운영 대행","검색 요약만 확인"]])
 +table([["우리 계약","금액"],["월 구독 (부가세 별도)","Starter 31만 · Pro 95만 · 기관 156만 원"],["B2B 별도 계약","미정"]])
 +need("21","기획 용역 사례 추가와 B2B 계약안","기획 용역 원문 3~5건(나라장터), B2B 계약 단위·금액·제공 범위","h130"),"성격이 다른 용역은 평균에 섞지 않아요. 지금 기획 연구 사례는 1건이라 평균을 내지 않았어요.")
S(F,"에이전트 구성: 13개","웹 서비스 v06 기준 · 오케스트레이터 1 + 조사 서브 4 + 단일 작업 8",ARCH,"출처: 데모_v06/ai_v06/정의 13개 파일 (대화형 안내 대키미는 개수에서 제외)")
S(F,"S0 ~ S11 단계 흐름 (설계)","업무 절차 설계 · 사람 확인 게이트 5곳: S1 · S4 · S6 · S10 · S11",'<img class="fit" src="assets/stages.png">')
S(F,"파트 지도: 11개 세부지침안","에이전트가 근거로 삼는 파트별 지침",
 '<div class="grid c4 parts">'+"".join(f'<div class="card"><h3>{a}</h3>{b}</div>' for a,b in [("A 사투리","토론 · 골든벨 · 뮤지컬"),("B 10미·7구","부스 · 원조 매장"),("C 플리마켓","선정 · 수수료"),("D 굿즈","IP 검수 · 발주"),("E 부대행사","후보 · 시간대"),("F 홍보","온라인 · 오프라인"),("G 관광 연계","동선 · 쿠폰 · 숙박"),("H 운영","예산 · 인력 · 안전"),("I 성과","KPI · 판정"),("J 사투리 검수","사전 · 표기"),("K 웹","기능 명세 · DB")])+'</div>')
S(F,"대표 파트 ① A 사투리 토론대회","지침서가 실제 프로그램으로 바뀌는 예",'<div class="grid c3">'+need("31","A 파트 원페이지","재디자인본","h520")+need("2","토론대회 사진","2~3장","h520")+need("2","토론대회 영상","30초 이내","h520")+'</div>')
S(F,"처음 계획과 지금의 아키텍처","무엇을 바꿨고 왜 바꿨는지",'<div class="two">'+need("6","처음 그린 아키텍처","원본 이미지","h520")+'<div class="card"><h3>지금: 웹 에이전트 13개</h3><p>orchestrator 1<br>조사 서브 4<br>단일 작업 8</p></div></div>'+need("32","변화 비교표","처음 vs 지금, 바꾼 이유","h110"))
S(F,"AI를 어디까지 믿는가: 근거 라벨 5종","라벨 없는 수치와 주장은 쓰지 않는다",
 table([["라벨","뜻","함께 적는 것"],[lab("확인"),"출처 있는 사실","출처"],[lab("해석"),"자료 기반 의미","근거 자료"],[lab("가설"),"검증이 필요한 것","검증 방법"],[lab("추정"),"계산·가정 기반 수치","계산식"],[lab("가정"),"팀이 넣어 준 가정값","출처 파일 경로"]]),"출처: 순환형축제에이전트/지침/근거규칙.md")
S(F,"배운 것을 프로젝트에 적용하기","6주 커리큘럼이 에이전트의 각 부분이 되었다",
 '<div class="two"><img class="fit" src="assets/curriculum.png">'+table([["배운 것","쓴 곳"],["지역 자산 조사·교차검증","S2 조사, 근거 라벨"],["페르소나·세계관","대키미·외지몽"],["BM·시장 검증","TAM·SAM·SOM, 포지셔닝"],["컨텍스트·스킬 설계","세부지침안, 스킬"],["에이전틱 코딩","데모 웹 v06"],["에이전트 자동화·사람 검토","게이트·단계 검증 설계"]])+'</div>'+need("15","하단 학습 출처 줄","수업 목록은 확보. 매핑 표가 맞는지 팀 확인","h110"))
S(R,"시연 ① 기획 에이전트가 일하는 모습","입력 → 실행 → 확인·승인",need("1","기획 에이전트 작동 녹화","입력 → 실행 → 확인·승인 화면. 영상 파일을 받으면 여기서 재생","h520")+'<p class="link">라이브: <a href="https://daesatu-festival-v06.vercel.app" target="_blank">daesatu-festival-v06.vercel.app</a> (기관 로그인 필요)</p>'+need("8","2027 시연 백업 녹화","링크 확인과 녹화 파일","h110"))
S(R,"결과 ① 2026 가상 데이터로 만든 산출물","실제 축제 실적이 아닌 시연용 가상 데이터 결과 "+lab("가정"),
 '<div class="grid c3">'+need("26","2026 가상 KPI","입력값과 계산식","h420")+need("7","기획안 화면","기획안 11장 중 대표 화면","h420")+'<div class="card"><h3>예산 3안 (만 원) '+lab("추정")+'</h3><div class="big">39,480<br>66,675<br>97,545</div></div></div>'+need("25","단가표·예비비","단가표가 비어 있음. 예비비 5%/10% 확정","h110"),"출처: 대사투/2027 03 기획안")
S(R,"시연 ② 마케팅 에이전트가 만드는 과정","버튼 하나에서 영상·사진·캐러셀·굿즈 시안까지",'<div class="two">'+need("3","생성 과정 녹화","버튼을 눌러 생성되는 화면","h520")+need("4","생성 결과 원본","완성 영상·사진·캐러셀","h520")+'</div>'+need("30","마케팅 아키텍처 원페이지","제가 만들 예정","h110"))
S(R,"결과 ② 캐릭터와 굿즈 시안","대키미 · 외지몽 IP를 상품 시안으로",'<div class="gal">'+"".join(f'<img src="assets/g{i}.png">' for i in range(1,5))+'</div>'+need("13","굿즈 견적","원가·판매가","h130"),"시안 이미지이며 실물 제작·판매 실적이 아니에요.")
S(R,"홍보와 KPI","게시한 것과 측정한 것을 구분한다",'<div class="grid c3">'+need("5","업로드 캡처","인스타·유튜브, 계정과 날짜 표시","h420")+need("10","게시물 실측 KPI","조회·좋아요·댓글·저장·게시물 수·기간","h420")+need("11","트렌드 분석","대상·기간·건수·결과 화면","h420")+'</div>'+need("27","KPI 목표·비교 기준","실측이 없으면 이 장은 '측정 계획'으로 바꿔요","h110"))
S(R,"확인·검증: 무엇이 실제로 돌았나","11/18 신구조 1회 실행 기준",
 table([["기능","상태"],["문서 생성 · 합계 검사","실행"],["근거 라벨·출처 · 기록·재개","일부"],["승인 대기(게이트) · 모의 데이터 → 다음 해 · 단계 검증","설계"]])+table([["가설","판정(안)"],["근거 없는 숫자를 만들지 않는다 (임의 생성 0건)","지지"],["지침과 기획안의 불일치를 찾는다 (4건)","지지"],["합계·검산이 통과한다","지지"],["게이트 · 재개 · 다음 해 반영","보류"]])+need("29","불일치 4건 내용","무엇이 어긋났고 어떻게 처리했는지","h110"),"1회 실행 결과라 일반화할 수 없어요. 판정은 팀 확정 전 초안.")
S(R,"개선 과정: 문제 → 수정 → 달라진 점","평가 비중이 큰 장. 큰 개선 1~2개를 화면으로",'<div class="two">'+need("7","개선 전 화면","문제가 보이는 캡처","h360")+need("7","개선 후 화면","같은 위치의 캡처","h360")+'</div><div class="grid c2">'+need("14","받은 피드백 목록","누가, 무엇을, 언제","h170")+need("28","개선 전·후 수치","건수·시간·통과율 등 측정한 것","h170")+'</div>')
S(R,"한계와 다음에 높일 곳","아직 못 한 것을 그대로 말한다",table([["지금의 한계","다음에 할 일"],["웹에는 단계 검증·게이트·순환이 아직 없음","설계한 절차를 서비스에 연결"],["통계 일부가 언론 보도 기준","원자료 확인"],["담당자 인터뷰 미확정","인터뷰로 문제 가설 검증"],["수입·단가 값이 비어 있음","견적·단가표 누적"],["축제를 연 실적 없음","개최 후 KPI 측정·판정"]]))
S(Z,"배운 점","이번 과정에서 얻은 것 3가지",'<div class="grid c3">'+"".join(need("직접",f"배운 점 {i}","직접 작성","h420") for i in (1,2,3))+'</div>')
S(Z,"팀 먼크이성","파트와 담당자",'<div class="grid c4">'+"".join(need("9",f"팀원 {i}","사진 · 이름 · 역할","h420") for i in range(1,5))+'</div>',"인원 수에 맞게 칸을 조정해요.")
S(Z,"요청드립니다","다음 단계를 위한 한 가지",need("16","요청사항 한 문장","예: 실제 축제 기획 담당자 1명과의 인터뷰 연결 (가안)","h360")+'<p class="link">데모: <a href="https://daesatu-festival-v06.vercel.app" target="_blank">daesatu-festival-v06.vercel.app</a></p>')
S("작업용 · 발표 전 삭제","자료 필요 목록","상자를 클릭하면 해당 장으로 이동해요",'<div id="todo"></div>',"번호는 정리해 둔 '부족한 자료' 목록의 번호예요. '직접'은 직접 작성할 칸이에요.")

CSS="""
*{box-sizing:border-box;margin:0;padding:0}
:root{--bg:#ffffff;--ink:#133a2c;--g:#0a8f3f;--deep:#123c2a;--mint:#e4f5ec;--line:#cfe6da}
body{background:#fff;overflow:hidden;font-family:"Apple SD Gothic Neo","Noto Sans KR",sans-serif;color:var(--ink);word-break:keep-all}
#stage{position:fixed;left:50%;top:50%;width:1920px;height:1080px;transform-origin:0 0}
.slide{position:absolute;inset:0;background:var(--bg);padding:60px 90px 40px;display:none;flex-direction:column}
.slide.on{display:flex}
.sec{color:var(--g);font-weight:800;font-size:22px}
h2{font-size:52px;margin:10px 0 18px;letter-spacing:-1px}
.msg{background:#f3faf7;border-left:8px solid var(--g);border-radius:10px;padding:14px 24px;font-size:28px;font-weight:600}
.body{flex:1;display:flex;flex-direction:column;justify-content:center;gap:22px;min-height:0;padding:18px 0}
.src{font-size:18px;color:#5d776b;min-height:24px;padding-right:130px}
.grid{display:grid;gap:22px}.c2{grid-template-columns:repeat(2,1fr)}.c3{grid-template-columns:repeat(3,1fr)}.c4{grid-template-columns:repeat(4,1fr)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:26px;align-items:center;min-height:0}
.card{background:#fff;border:2px solid var(--line);border-radius:20px;padding:28px;font-size:24px;line-height:1.6;min-width:0}
.card h3{font-size:28px;margin-bottom:10px;color:var(--g)}ul{padding-left:24px}
.num em{display:block;font-style:normal;font-size:70px;font-weight:900;color:var(--g)}.num b{font-size:28px}.num p{font-size:20px;color:#5d776b}
.parts .card{padding:22px 26px;font-size:22px}
.need{border:3px dashed #d98a00;background:repeating-linear-gradient(45deg,#fff8e8,#fff8e8 18px,#fff2d6 18px,#fff2d6 36px);border-radius:18px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:14px 24px;gap:6px;flex-shrink:0}
.need span{background:#d98a00;color:#fff;border-radius:99px;padding:2px 14px;font-size:17px;font-weight:800}
.need b{font-size:27px}.need p{font-size:19px;color:#6d5320}
.h110{height:128px}.slim{height:104px;padding:6px 20px;gap:2px}.h130{height:140px}.h150{height:150px}.h170{height:180px}.h360{height:380px}.h400{height:420px}.h420{height:430px}.h520{height:500px}
table{width:100%;border-collapse:collapse;background:#fff;font-size:23px}
th{background:var(--deep);color:#fff;text-align:left;padding:11px 18px}td{padding:11px 18px;border:1px solid var(--line)}td:first-child{font-weight:700;background:var(--mint)}
.lb{font-style:normal;font-size:.7em;font-weight:800;border-radius:6px;padding:1px 9px;background:var(--mint);color:var(--g);border:1px solid var(--g);white-space:nowrap}
.chain{display:flex;align-items:center;justify-content:space-between}.chain span{background:#fff;border:3px solid var(--g);border-radius:16px;height:110px;min-width:190px;display:flex;align-items:center;justify-content:center;text-align:center;font-size:27px;font-weight:800;padding:0 14px}.chain .dk{background:var(--deep);color:#fff;border-color:var(--deep)}.chain s{text-decoration:none;color:var(--g);font-size:28px}
.bars div{display:grid;grid-template-columns:270px 1fr 70px;gap:16px;align-items:center;font-size:24px;margin:24px 0}.bars u{height:22px;border-radius:9px;background:linear-gradient(90deg,#9fd3b8 var(--w),#e5efe9 var(--w))}.bars u.me{background:var(--g)}
.fit{width:100%;height:100%;object-fit:contain;flex:1;min-height:0;max-height:720px}.sm{max-height:420px}
.two>.fit{max-height:540px}
label{display:block;font-size:21px;margin-top:14px;font-weight:700}output{float:right;color:var(--g)}input{width:100%;accent-color:var(--g);height:30px}
.calc.c3 .card{padding:16px 26px;line-height:1.35}.calc.c3 h3{margin-bottom:2px}.calc.c3 label{margin-top:4px;font-size:19px;clear:both;display:flow-root}.calc.c3 input{height:20px;display:block}.calc.c3 select{font-size:18px}.calc.c3 em{font-size:36px;margin-top:4px}.calc.c3+.total{padding:8px 28px}.calc label{margin-top:10px}.calc em{display:block;font-style:normal;font-size:42px;font-weight:900;color:var(--g);margin-top:10px}
.pl{display:flex;flex-direction:column;gap:14px}.pl .bud{margin:0;font-size:24px}.pl select{float:none;margin-left:14px}.plt td{text-align:right;padding:10px 24px}.plt td:first-child{text-align:left}.plt b{font-size:32px}.neg{color:#c0392b}
.total{background:var(--deep);color:#fff;border-radius:16px;padding:16px 28px;font-size:28px;display:flex;justify-content:space-between}.total b{font-size:40px}
select{font-size:22px;float:right;padding:4px}.price td{font-size:25px;padding:20px 18px}.price s{color:#8aa297}
.arch h4{font-size:24px;color:var(--g);margin:20px 0 10px}.ag{background:#fff;border:2px solid var(--line);border-radius:16px;padding:20px}.ag code{font-size:25px;font-weight:800}.ag p{font-size:20px;margin-top:6px;color:#4b665a}.ag.top{background:var(--deep);color:#fff;text-align:center}.ag.top p{color:#bfe3d0}
.big{font-size:60px;font-weight:900;line-height:1.5;text-align:center}
.gal{display:grid;grid-template-columns:repeat(4,1fr);gap:20px}.gal img{width:100%;height:480px;object-fit:contain;background:#fff;border-radius:18px;border:2px solid var(--line)}
.link{font-size:26px;text-align:center}.link a{color:var(--g);font-weight:800}
.cover{flex-direction:row;align-items:center;justify-content:space-between;background:#fff;color:var(--ink)}.cover.on{display:flex}.cover h1{font-size:100px;line-height:1.15;margin:20px 0 30px}.cover p{font-size:32px;color:#4b665a}.cover .sec{color:var(--g)}
.chars{display:flex;gap:20px;align-items:flex-end}.chars img{width:360px;height:600px;object-fit:contain}
#todo{columns:2;column-gap:30px}#todo a{display:flex;gap:12px;background:#fff;border:1px solid var(--line);border-radius:8px;padding:3px 14px;margin-bottom:5px;font-size:16.5px;cursor:pointer;break-inside:avoid}#todo b{color:#b26f00;min-width:92px}#todo i{margin-left:auto;font-style:normal;color:#5d776b}
#pg{position:fixed;right:18px;bottom:12px;color:#fff;background:#0008;border-radius:99px;padding:5px 14px;font-size:14px}
@media print{@page{size:1920px 1080px;margin:0}body{overflow:visible;background:#fff;-webkit-print-color-adjust:exact;print-color-adjust:exact}#stage{position:static;transform:none!important;height:auto}.slide{display:flex!important;position:relative;width:1920px;height:1080px;break-after:page;overflow:hidden}#pg{display:none}}
"""
JS="""
const sl=[...document.querySelectorAll('.slide')];let n=0;
function go(i){n=Math.max(0,Math.min(sl.length-1,i));sl.forEach((s,k)=>s.classList.toggle('on',k==n));pg.textContent=(n+1)+' / '+sl.length;history.replaceState(null,'','#'+(n+1))}
function fit(){const s=Math.min(innerWidth/1920,innerHeight/1080);stage.style.transform=`scale(${s}) translate(-50%,-50%)`}
addEventListener('resize',fit);fit();
addEventListener('keydown',e=>{if(['INPUT','SELECT'].includes(e.target.tagName))return;if(['ArrowRight','PageDown',' '].includes(e.key)){e.preventDefault();go(n+1)}if(['ArrowLeft','PageUp'].includes(e.key))go(n-1);if(e.key=='Home')go(0);if(e.key=='End')go(sl.length-1)});
stage.addEventListener('click',e=>{if(e.target.closest('input,a,label,.calc,#todo'))return;go(n+(e.clientX<innerWidth/3?-1:1))});
sl.forEach((s,k)=>s.querySelectorAll('.need').forEach(x=>{const a=document.createElement('a');a.innerHTML=`<b>#${x.dataset.n}</b>${x.dataset.t}<i>${k+1}쪽</i>`;a.onclick=()=>go(k);todo.append(a)}));
const f=v=>Math.round(v).toLocaleString('ko-KR');
function calc(){document.querySelectorAll('input[type=range]').forEach(x=>x.previousElementSibling.textContent=f(+x.value));const v=id=>+document.getElementById(id).value;
const w=v('plan')*v('sn')*v('sm'),x=v('a')*v('b')*0.053+v('e')*v('f'),y=v('c')*v('d')/10000;r1.textContent=f(w)+'만 원';r2.textContent=f(x)+'만 원';r3.textContent=f(y)+'만 원';rt.textContent=f(w+x+y)+'만 원';
const m=v('plan')==31?30.8:30.2,s=w*m/100,t=s+x+y,B=v('bud'),all=(c,z)=>document.querySelectorAll(c).forEach(e=>e.textContent=f(z));
mg.textContent=m;all('.p1',s);all('.p2',x);all('.p3',y);pc.textContent='−'+f(B);pa.textContent=f(t);pb.textContent=(t<B?'−':'')+f(Math.abs(t-B));pb.className=t<B?'neg':'';be.textContent='총예산의 '+Math.min(100,t/B*100).toFixed(1)+'% ('+f(Math.min(t,B))+'만 원)'
}
document.addEventListener('input',calc);calc();go((+location.hash.slice(1)||1)-1);
"""
open(OUT+"/index.html","w").write(f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>대사투 최종 피칭</title><style>{CSS}</style></head><body><div id="stage">{"".join(slides)}</div><div id="pg"></div><script>{JS}</script></body></html>')
print(len(slides))
