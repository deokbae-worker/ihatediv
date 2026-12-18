"""착수 단계의 문답 형식(kickoff.py): 객관식 질문, 답변, 진행 상태"""
import kickoff
from task_types import ANSWER_HEADER, KICKOFF_STARTED, PLAN_HEADER, QUESTION_HEADER

Q = [{"question": "목록을 어떻게 나눌까요?", "options": ["페이지 번호", "더 보기 버튼"], "recommended": 1}]


def test_model_questions_are_limited_and_cleaned():
    """질문은 3개까지, 보기는 2~4개. 보기가 모자란 문항은 버리고 추천이 틀리면 첫 보기로 둔다"""
    raw = """<think>생각</think>```json
[{"question": "A?", "options": ["1", "2", "3", "4", "5"], "recommended": 9},
 {"question": "보기 하나", "options": ["1"]},
 {"question": "B?", "options": ["x", "x", "y"], "recommended": 1},
 {"question": "C?", "options": ["a", "b"]},
 {"question": "D?", "options": ["a", "b"]}]
```"""
    got = kickoff.parse_model_questions(raw)
    assert [q["question"] for q in got] == ["A?", "B?", "C?"]
    assert got[0]["options"] == ["1", "2", "3", "4"] and got[0]["recommended"] == 0
    assert got[1]["options"] == ["x", "y"] and got[1]["recommended"] == 1


def test_no_questions_when_model_says_none_or_breaks_format():
    assert kickoff.parse_model_questions("NONE") == []
    assert kickoff.parse_model_questions("1. 그냥 서술형 질문?") == []
    assert kickoff.parse_model_questions("[{깨진 JSON") == []


def test_question_comment_round_trips_and_shows_recommendation():
    """질문 코멘트는 사람이 읽는 목록(추천 표시)과 화면이 읽는 표식을 함께 담는다"""
    tricky = [{"question": "화살표 --> 포함?", "options": ["a > b", "c"], "recommended": 0}]
    body = kickoff.render_question_comment(Q + tricky)
    assert body.startswith(QUESTION_HEADER) and "- 더 보기 버튼 (추천)" in body
    # 표식 밖에서 주석이 일찍 끝나지 않는다
    assert body.count("-->") == 2 and body.rstrip().endswith("-->")
    assert kickoff.read_questions(body) == Q + tricky
    assert kickoff.pending_from(body) == Q + tricky and kickoff.pending_from("다른 코멘트") == []


def test_state_follows_question_answer_plan_and_rework():
    c = lambda body: {"body": body}
    comments = [c(f"{KICKOFF_STARTED}: 시작")]
    assert kickoff.state(comments) == {"asked": False, "waiting": False, "question": "", "last": "start"}
    question = kickoff.render_question_comment(Q)
    comments.append(c(question))
    s = kickoff.state(comments)
    assert s["asked"] and s["waiting"] and s["question"] == question
    comments.append(c(kickoff.render_answer_comment(Q, ["더 보기 버튼"])))
    s = kickoff.state(comments)
    assert s["asked"] and not s["waiting"] and s["last"] == "answer"
    comments.append(c(f"{PLAN_HEADER}\n\n목표"))
    comments.append(c("## ↩️ 대기로 돌려보냈어요\n\n**사유:** CI 실패"))
    s = kickoff.state(comments)
    # 재작업으로 다시 착수해도 질문은 다시 하지 않는다
    assert s["asked"] and not s["waiting"] and s["last"] == "rework"
    assert kickoff.rework_reasons(comments) == ["CI 실패"] and kickoff.latest_plan(comments) == "목표"


def test_answer_comment_pairs_question_with_answer():
    body = kickoff.render_answer_comment(Q, [" 직접 적은 답 "])
    assert body.startswith(ANSWER_HEADER) and "1. 목록을 어떻게 나눌까요?" in body and "- 답: 직접 적은 답" in body
    assert "목록을 어떻게 나눌까요?" in kickoff.answers_text([{"body": body}])
