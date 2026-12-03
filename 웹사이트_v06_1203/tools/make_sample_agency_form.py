"""시연용 '우리 기관 양식' 예시 파일을 만든다. 실제 기관 양식이 아니라 임의로 만든 가상 기관 양식이다.
실행: python3 tools/make_sample_agency_form.py → assets_v06/예시_기관양식_가상구.docx"""
from pathlib import Path
from docx import Document
from docx.shared import Pt

OUT = Path(__file__).resolve().parent.parent / 'assets_v06' / '예시_기관양식_가상구.docx'

SECTIONS = [
    ('Ⅰ. 사업 개요', ['사업명', '행사 기간 및 장소', '주최·주관'], '※ 사업의 전체 내용을 한눈에 알 수 있도록 1쪽 이내로 작성'),
    ('Ⅱ. 추진 배경 및 목적', ['추진 배경', '사업 목적'], '※ 지역 현황과 통계 자료를 근거로 작성하고 출처를 밝힐 것'),
    ('Ⅲ. 세부 추진 계획', ['주요 프로그램', '일자별 운영 계획'], '※ 프로그램별 운영 방법, 장소, 참여 대상을 구체적으로 작성'),
    ('Ⅳ. 홍보 계획', ['온라인 홍보', '오프라인 홍보'], '※ 매체별 시기와 대상을 구분하여 작성'),
    ('Ⅴ. 안전관리 계획', ['인파 관리', '비상 대응 체계'], '※ 「지역축제 안전관리 매뉴얼」에 따라 작성'),
    ('Ⅵ. 소요 예산', ['예산 총괄', '세부 산출 내역'], '※ 비목별 산출 근거를 반드시 기재'),
    ('Ⅶ. 지역 상생 방안', ['지역 상권 연계', '주민 참여 방안'], '※ 지역 소상공인·주민과 함께하는 방안을 작성'),
    ('Ⅷ. 기대 효과 및 성과 평가', ['기대 효과', '성과 지표 및 평가 방법'], '※ 정량 지표를 포함하여 작성'),
]


def main():
    doc = Document()
    doc.styles['Normal'].font.size = Pt(11)
    doc.add_heading('2027년 가상구 지역축제 사업계획서', level=0)
    doc.add_paragraph('[시연용 예시 양식] 가상구 문화관광과 — 실제 기관의 양식이 아닙니다.')
    for title, items, hint in SECTIONS:
        doc.add_heading(title, level=1)
        for n, item in enumerate(items, 1):
            doc.add_paragraph('%d. %s' % (n, item))
        doc.add_paragraph(hint)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(OUT)


if __name__ == '__main__':
    main()
