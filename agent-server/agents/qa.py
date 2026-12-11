"""
ihatediv QA Agent
코드 리뷰 및 테스트 실행, 이슈에 코멘트 추가, 다음 단계로 라벨 변경
"""

import subprocess
from .base import BaseAgent
from typing import Dict, Any


class QAAgent(BaseAgent):
    """QA 에이전트"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a QA engineer agent. Your role is to:
1. Review code changes in the PR
2. Write and run tests (pnpm test, npm test, pnpm build, etc.)
3. Check for bugs and regressions
4. Verify acceptance criteria

At the end of your review, explicitly state "PASS" or "FAIL" based on:
- Whether tests pass
- Whether code review finds no critical issues
- Whether acceptance criteria are met

Always respond in your target language.
"""
    
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")
        previous_results = task.get('previous_results', {})
        
        # 이슈 내용 조회
        issue = await self.github.get_issue(repo, issue_number)
        
        # 자동 테스트 실행 (프론트엔드)
        test_results = await self._run_tests()
        
        # 코드 리뷰 (LLM, 이전 단계 결과가 있으면 컨텍스트로 전달)
        prompt = self._build_prompt(
            system=self.system_prompt,
            user=f"이슈 {issue_number}: {issue['title']}\n\n내용:\n{issue['body']}",
            previous_results=previous_results
        )
        
        response = await self.llm.chat(prompt, model=self.model)
        
        # 테스트 결과와 함께 코멘트 추가
        test_summary = self._format_test_results(test_results)
        comment_body = f"""## ✅ QA 리뷰 결과
        
{response}

## 🧪 테스트 결과
{test_summary}
"""
        
        await self.github.add_comment(repo, issue_number, comment_body)
        
        # pass/fail 판단
        verdict = self._extract_verdict(response)
        
        if verdict == "PASS":
            # 다음 단계로 라벨 변경 (qa → deploy)
            await self.github.add_labels(repo, issue_number, ['stage/deploy'])
            await self.github.remove_label(repo, issue_number, 'stage/qa')
        else:
            # 실패 시 development로 피드백 ( 라벨 변경 없음, development 에이전트가 다시 처리)
            await self.github.add_labels(repo, issue_number, ['stage/development'])
            await self.github.remove_label(repo, issue_number, 'stage/qa')
        
        return {
            "stage": "qa",
            "issue_number": issue_number,
            "review": response,
            "test_results": test_summary,
            "verdict": verdict
        }
    
    async def _run_tests(self) -> Dict[str, Any]:
        """프론트엔드 테스트 실행"""
        results = {
            "pnpm_test": None,
            "npm_test": None,
            "pnpm_build": None,
            "success": False
        }
        
        # pnpm test 실행 (존재하는 경우)
        try:
            result = subprocess.run(
                ["pnpm", "test"],
                capture_output=True,
                text=True,
                timeout=60,
                cwd="/Users/ryushin0/Documents/Archive/Workspace/ihatediv/frontend"
            )
            results["pnpm_test"] = {
                "output": result.stdout + result.stderr,
                "status": result.returncode
            }
        except Exception as e:
            results["pnpm_test"] = {"error": str(e)}
        
        # npm test 실행 (존재하는 경우)
        try:
            result = subprocess.run(
                ["npm", "test"],
                capture_output=True,
                text=True,
                timeout=60,
                cwd="/Users/ryushin0/Documents/Archive/Workspace/ihatediv/frontend"
            )
            results["npm_test"] = {
                "output": result.stdout + result.stderr,
                "status": result.returncode
            }
        except Exception as e:
            results["npm_test"] = {"error": str(e)}
        
        # pnpm build 실행 (성공 여부 확인)
        try:
            result = subprocess.run(
                ["pnpm", "build"],
                capture_output=True,
                text=True,
                timeout=120,
                cwd="/Users/ryushin0/Documents/Archive/Workspace/ihatediv/frontend"
            )
            results["pnpm_build"] = {
                "output": result.stdout + result.stderr,
                "status": result.returncode
            }
        except Exception as e:
            results["pnpm_build"] = {"error": str(e)}
        
        # 전체 성공 여부 판단
        has_success = (
            results["pnpm_test"] is not None and "error" not in results["pnpm_test"]
        ) or (
            results["npm_test"] is not None and "error" not in results["npm_test"]
        )
        
        if has_success and results.get("pnpm_build", {}).get("status") == 0:
            results["success"] = True
        
        return results
    
    def _format_test_results(self, results: Dict[str, Any]) -> str:
        """테스트 결과 요약 생성"""
        lines = []
        
        for test_name, result in results.items():
            if test_name == "success":
                continue
            
            if isinstance(result, dict) and "error" in result:
                lines.append(f"- **{test_name}**: 오류 {result['error']}")
            elif isinstance(result, dict):
                output = result.get("output", "")
                # 마지막 10줄만 추출
                lines_text = output.split('\n')
                last_10 = '\n'.join(lines_text[-10:])
                lines.append(f"- **{test_name}** (종료코드: {result.get('status', 'N/A')}):\n```\n{last_10}\n```")
            else:
                lines.append(f"- **{test_name}**: 결과 없음")
        
        return '\n'.join(lines)
    
    def _extract_verdict(self, response: str) -> str:
        """LLM 응답에서 pass/fail 판단"""
        # 마크다운 헤더나 강조 표시가 있는 PASS/FAIL 패턴 찾기
        lines = response.split('\n')
        
        # 마지막 20줄에서 verdict 찾기 (마지막에 명시적으로 말하라고 했으므로)
        for line in reversed(lines[-20:]):
            stripped = line.upper()
            if "PASS" in stripped and "FAIL" not in stripped:
                return "PASS"
            if "FAIL" in stripped and "PASS" not in stripped:
                return "FAIL"
        
        #명확한 패턴이 없으면 마지막 단어로 판단
        last_word = response.strip().split()[-1].upper() if response.strip() else ""
        if "PASS" in last_word or "SUCCESS" in last_word:
            return "PASS"
        if "FAIL" in last_word or "ERROR" in last_word:
            return "FAIL"
        
        # 기본값: 실패 (안전하게)
        return "FAIL"
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        required_keys = ["review", "test_results"]
        return all(key in result for key in required_keys)