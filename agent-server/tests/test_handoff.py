"""기획 → 디자인으로 넘기는 앞 단계 결과가 잘리지 않는지"""

from unittest.mock import Mock

from agents.design import DesignAgent


def test_design_gets_full_plan_document_not_cut_dict():
    """설계 문서 전문(data.design_document)을 넘긴다. dict 문자열 앞 500자만 넘기면 문서가 중간에 끊긴다"""
    plan_doc = "# 설계 문서\n" + "가" * 3000 + "\n끝 문단"
    agent = DesignAgent(Mock(), Mock())
    messages = agent._build_prompt("역할", "이슈", {"planning": {"status": "success", "data": {"design_document": plan_doc}}})
    user = messages[1]["content"]
    assert "끝 문단" in user and "'status'" not in user
