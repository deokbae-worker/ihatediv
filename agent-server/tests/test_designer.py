"""디자이너(gemma) 지시·판정과, 기획 단계가 디자이너의 디자인 지시로 바뀌는지"""
from unittest.mock import AsyncMock, Mock, patch

import pytest

import designer
from agents.plan_design import PlanDesignAgent


def test_instructions_put_korean_first_and_use_absolute_capture_path():
    task = designer.design_doc_task(["https://example.com"])
    assert task.startswith(designer._KOREAN) and task.rstrip().endswith(designer._KOREAN)
    assert "https://example.com" in task and "/task/shots/" in task and designer.DESIGN_PATH in task


def test_review_starts_app_and_asks_for_verdict_line():
    task = designer.review_task("영화 목록 화면", "pnpm")
    assert "pnpm run dev" in task and "/tmp/dev.log" in task and designer.PASS in task and designer.FAIL in task


@pytest.mark.parametrize("result, passed", [
    ("판정: 통과\n좋습니다", True),
    ("판정: 수정 필요\n- 버튼 대비가 낮음", False),
    # 판정 표식이 없거나 결과가 없으면 검수 때문에 작업을 막지 않는다
    ("그냥 소감", True),
    ("", True),
])
def test_verdict(result, passed):
    assert designer.verdict(result)[0] is passed


def test_final_review_retries_once_and_empty_result_is_not_a_pass():
    """마지막 검수는 결과가 비면 한 번 다시 하고, 그래도 비면 통과가 아니다 (거짓 통과 방지)"""
    empty = Mock(result="")
    with patch("designer._run", return_value=empty) as run, \
         patch("designer._workspace.ensure_repo"), patch("designer.local_check.package_manager", return_value="pnpm"):
        assert designer.final_review("o/r") == (False, "")
    assert run.call_count == 2

    with patch("designer._run", side_effect=[empty, Mock(result="판정: 통과\n좋음")]), \
         patch("designer._workspace.ensure_repo"), patch("designer.local_check.package_manager", return_value="pnpm"):
        assert designer.final_review("o/r") == (True, "판정: 통과\n좋음")


def test_design_doc_too_short_is_rejected():
    with patch.object(designer, "_run", return_value=Mock(result="오류")):
        assert designer.write_design_doc("o/r", []) is None
    with patch.object(designer, "_run", return_value=Mock(result="# 디자인 기준\n" + "가" * 400)):
        assert designer.write_design_doc("o/r", []).startswith("# 디자인 기준")


def _github():
    gh = Mock()
    gh.get_issue = Mock(return_value={"title": "영화 목록 화면", "body": "포스터 격자", "labels": []})
    return gh


@pytest.mark.asyncio
async def test_plan_stage_uses_designer_brief_instead_of_text_docs():
    llm = Mock()
    llm.chat = AsyncMock()
    gh = _github()
    with patch("agent_runner.enabled", return_value=True), patch.object(designer, "write_brief", return_value="격자 3열, 카드는 DESIGN.md 토큰"):
        result = await PlanDesignAgent(llm, gh).execute({"repo": "o/r", "issue_number": 7})

    assert result["status"] == "success"
    # 글로만 쓰던 설계·디자인 문서(LLM 호출)는 하지 않는다
    llm.chat.assert_not_called()
    gh.add_comment.assert_called_once()
    assert gh.add_comment.call_args.args[2].startswith("## 🎨 디자인 문서")
    gh.replace_label_group.assert_called_once_with("o/r", 7, "stage/", "stage/development")


@pytest.mark.asyncio
async def test_plan_stage_falls_back_to_old_docs_when_brief_is_empty():
    llm = Mock()
    llm.chat = AsyncMock(return_value="문서 내용")
    gh = _github()
    with patch("agent_runner.enabled", return_value=True), patch.object(designer, "write_brief", return_value=""):
        result = await PlanDesignAgent(llm, gh).execute({"repo": "o/r", "issue_number": 8})

    assert result["status"] == "success"
    assert llm.chat.await_count == 2


def test_fake_tool_call_text_is_not_a_design_doc():
    fake = "<thought>\n살펴보겠습니다\n</thought>\n\n<read path=\"AGENTS.md\"/>\n\n<playwright_browser_navigate url=\"https://x\"/>\n" + "가" * 400
    real = "# 디자인 기준\n\n## 색\n- 배경 `#111111`\n" + "가" * 400
    calls = iter([Mock(result=fake), Mock(result=real)])
    with patch.object(designer, "_run", side_effect=lambda *a, **k: next(calls)):
        assert designer.write_design_doc("o/r", []).startswith("# 디자인 기준")
    with patch.object(designer, "_run", return_value=Mock(result=fake)):
        assert designer.write_design_doc("o/r", []) is None
        assert designer.write_brief("o/r", "화면", "본문") == ""
        assert designer.review("o/r", "b", "화면", "pnpm") == (True, "")
