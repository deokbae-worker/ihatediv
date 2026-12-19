"""디자인 고정·디자인 QA(design_ref.py): 레퍼런스 값과 완성 화면 값을 기계로 비교한다"""
import design_ref

# wavve.com 첫 화면에서 실제로 뽑은 값과 비슷하게 (배경 #1B1B1B, 파랑 포인트, Pretendard, 헤더 74px)
REF = {
    "background": "rgb(27, 27, 27)", "text": "rgb(165, 165, 165)", "font": "Pretendard, sans-serif",
    "accents": ["rgb(0, 80, 255)"], "header_height": 74,
    "regions": [{"y": 0, "h": 74, "imgs": 1}, {"y": 74, "h": 508, "imgs": 6}, {"y": 632, "h": 96, "imgs": 2},
                {"y": 778, "h": 82, "imgs": 8}, {"y": 900, "h": 320, "imgs": 12}],
}


def test_같은_값이면_통과한다():
    score, diffs = design_ref.compare(REF, REF, home=True)
    assert score == 100 and diffs == []


def test_wavve_copy처럼_포인트색이_다르고_헤더가_없으면_미달이고_차이를_값으로_알려준다():
    """wavve-copy 완성 화면: 배경은 비슷(#0F1114), 포인트는 보라 #7B2FF7, 헤더 없음"""
    app = {**REF, "background": "rgb(15, 17, 20)", "text": "rgb(255, 255, 255)", "accents": ["rgb(123, 47, 247)"],
           "header_height": 0, "regions": [{"y": 24, "h": 520, "imgs": 1}, {"y": 580, "h": 320, "imgs": 6}]}
    score, diffs = design_ref.compare(REF, app, home=True)
    assert score < design_ref.PASS_SCORE
    text = "\n".join(diffs)
    assert "포인트 색" in text and "rgb(0, 80, 255)" in text
    assert "헤더" in text and "74" in text
    # 배경은 충분히 가까워 차이로 들지 않는다
    assert "배경" not in text


def test_첫_화면이_아닌_작업은_공통_값만_본다():
    """목록·상세 같은 화면은 레퍼런스에 같은 화면이 없어 색·글꼴·헤더만 맞댄다 (2026-12-19 대표 결정)"""
    app = {**REF, "regions": []}
    score, diffs = design_ref.compare(REF, app, home=False)
    assert score == 100 and diffs == []


def test_글꼴은_첫_계열_이름으로_비교한다():
    assert design_ref.first_font('"Pretendard Variable", Pretendard, sans-serif') == "pretendard variable"
    app = {**REF, "font": "Inter, sans-serif"}
    _, diffs = design_ref.compare(REF, app, home=False)
    assert any("글꼴" in d and "Pretendard" in d for d in diffs)


def test_색_문자열을_읽는다():
    assert design_ref.rgb("rgb(27, 27, 27)") == (27, 27, 27)
    assert design_ref.rgb("rgba(0, 80, 255, 0.9)") == (0, 80, 255)
    assert design_ref.rgb("transparent") is None


def test_디자인_기준_파일은_고정한다():
    """기획자·개발자가 레퍼런스에서 뽑은 기준을 바꾸지 못하게 한다 (wavve-copy #9가 DESIGN.md의 파랑을 보라로 고쳐 썼다)"""
    assert design_ref.locked("docs/DESIGN.md")
    assert design_ref.locked("docs/design/reference.json")
    assert not design_ref.locked("src/app/page.tsx")


def test_레퍼런스_값을_지시에_넣을_요약으로_만든다():
    text = design_ref.summary(REF)
    assert "rgb(27, 27, 27)" in text and "rgb(0, 80, 255)" in text and "74px" in text and "Pretendard" in text


def test_앱_캡처_스크립트는_개발_서버를_띄워_첫_화면을_찍는다():
    script = design_ref.app_script("pnpm")
    assert "pnpm install" in script and "run dev" in script and "capture.js" in script
    assert "3000" in script and "5173" in script


def test_첫_화면_작업을_알아본다():
    assert design_ref.is_home_task("메인: 헤더·배너")
    assert design_ref.is_home_task("홈 화면 카테고리 목록")
    assert not design_ref.is_home_task("목록/탐색: 장르별 영화 목록")
