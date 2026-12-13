"""
ihatediv QA Agent
워크스페이스에서 기계적 검사(테스트·빌드)를 먼저 실행하고,
그 결과를 LLM 코드 리뷰와 함께 코멘트로 추가한다.

판정 규칙:
1. 테스트/빌드 exit code가 실패면 무조건 FAIL (기계적 판정)
2. 기계 검사를 통과해도 LLM 리뷰에명확한 FAIL 패턴이 있으면 FAIL
3.예외: 기계 검사는 통과했으나 LLM 리뷰에 PASS/FAIL 패턴이 명확하지 않으면 FAIL (안전하게)
"""

import json
import os
import subprocess
from .base import BaseAgent
from typing import Dict, Any, List
from workspace import WorkspaceManager


class QAAgent(BaseAgent):
    """QA 에이전트 (기계적 검사 우선)"""

    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.workspace = WorkspaceManager()
        self.system_prompt = """
You are a QA engineer agent. Your role is to:
1. Review code changes in the PR
2. Check test and build results
3. Verify acceptance criteria (tests, builds, no critical issues)

At the end of your review, explicitly state "PASS" or "FAIL" based on:
- Whether tests pass and build succeeds
- Whether code review finds no critical issues
- Whether acceptance criteria are met

Always respond in your target language.
"""

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행 (기계적 검사 → LLM 리뷰 → 최종 판정)"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")

        # 저장소 정보 검증
        if not repo:
            return {"status": "error", "message": "저장소 정보가 없습니다. 'owner/repo' 형식이어야 합니다.", "data": None}
        if '/' not in repo:
            return {"status": "error", "message": "저장소 형식이 올바르지 않습니다. 'owner/repo' 형식이어야 합니다.", "data": None}

        # 이슈 번호 검증
        if not issue_number:
            return {"status": "info", "message": "이슈 번호가 없습니다. 작업을 진행할 수 없습니다.", "data": None}

        previous_results = task.get('previous_results', {})

        # 이슈 내용 조회
        issue = await self.gh("get_issue", repo, issue_number)

        # 이전 단계(개발) 결과를 컨텍스트로 전달
        context = ""
        if previous_results:
            for stage_name, result in previous_results.items():
                context += f"\n[{stage_name} 단계 결과]\n"
                content = result.get('message', '') or result.get('review', '') or str(result)
                context += f"{content[:500]}\n"

        # 1. 기계적 검사: 테스트 및 빌드 실행
        test_results = self._run_tests(repo, issue_number)

        # 2. 판정: 테스트/빌드 실패면 FAIL
        if not test_results.get("overall_success"):
            failure_msg = (
                f"❌ 테스트/빌드 실패로 FAIL\n\n"
                f"각 검사 결과:\n"
                f"- 타입체크: {'✅' if test_results.get('type_check') == 'pass' else '❌'}\n"
                f"- 테스트: {'✅' if test_results.get('test') == 'pass' else '❌'}\n"
                f"- 빌드: {'✅' if test_results.get('build') == 'pass' else '❌'}\n\n"
                f"상세 출력:\n```\n{test_results.get('details', '')[:2000]}\n```"
            )

            # 코멘트 등록 후 개발 단계로 되돌려 수정 요청 (QA 피드백 루프)
            await self.gh("add_comment", repo, issue_number, failure_msg)
            await self.gh("replace_label_group", repo, issue_number, "stage/", "stage/development")

            return {
                "status": "error",
                "message": failure_msg,
                "data": {
                    "timestamp": test_results.get("timestamp"),
                    "commit": test_results.get("commit"),
                    "type_check": test_results.get("type_check"),
                    "test": test_results.get("test"),
                    "build": test_results.get("build"),
                },
            }

        # 3. 기계 검사 통과 → LM 코드 리뷰 (이전 단계 결과 컨텍스트 전달)
        review_prompt = self._build_review_prompt(repo, issue_number, previous_results, context)

        try:
            llm_response = await self.llm.chat(review_prompt, model=self.model)
        except Exception as e:
            error_msg = f"리뷰 중 오류 발생: {str(e)}"
            await self.gh("add_comment", repo, issue_number, f"❌ 오류 발생: {error_msg}")
            return {"status": "error", "message": error_msg, "data": None}

        # 4. 최종 판정
        verdict = self._extract_verdict(llm_response)

        if verdict == "PASS":
            result = f"✅ 최종 판정: PASS\n\n{llm_response}\n\n각 검사 결과:"
            for key, value in test_results.items():
                if key != "overall_success" and key != "details":
                    result += f"\n- {key}: {value}"
        else:
            result = f"❌ 최종 판정: FAIL\n\n{llm_response}"

        # 코멘트 등록
        await self.gh("add_comment", repo, issue_number, result)

        # 판정에 따라 단계 이동: PASS면 배포, FAIL이면 개발로 되돌려 수정 요청
        next_stage = "stage/deploy" if verdict == "PASS" else "stage/development"
        await self.gh("replace_label_group", repo, issue_number, "stage/", next_stage)
        self.workspace.cleanup(repo)

        return {
            "status": "success" if verdict == "PASS" else "error",
            "message": result,
            "data": {
                "timestamp": test_results.get("timestamp"),
                "commit": test_results.get("commit"),
                "type_check": test_results.get("type_check"),
                "test": test_results.get("test"),
                "build": test_results.get("build"),
            },
        }

    def _run_tests(self, repo: str, issue_number: int) -> Dict[str, Any]:
        """테스트 및 빌드 실행 (워크스페이스에서)"""

        result = {
            "timestamp": None,
            "repo": repo,
            "issue_number": issue_number,
            "type_check": None,
            "test": None,
            "build": None,
            "overall_success": False,
            "details": "",
            "commit": None,
        }

        try:
            repo_owner, repo_name = repo.split('/', 1)
            repo_path = self.workspace.ensure_repo(repo_owner, repo_name)

            # 최신 코드 받기 (main 기준)
            main_result = subprocess.run(
                ["git", "checkout", "main"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=30,
            )

            # 브랜치 생성 (이슈 번호로)
            branch_name = f"qa/issue-{issue_number}"
            subprocess.run(
                ["git", "checkout", "-b", branch_name],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=10,
            )

            # 최신 상태 pull
            subprocess.run(
                ["git", "pull", "origin", "main"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=30,
            )

            # 커밋 해시 조회
            commit_hash = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=10,
            ).stdout.strip()

            result["timestamp"] = subprocess.run(
                ["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"],
                capture_output=True,
                text=True,
            ).stdout.strip()
            result["commit"] = commit_hash[:8] if commit_hash else "unknown"

            #WithTypeCheck
            type_check = self._execute_type_check(repo_path)
            result["type_check"] = type_check

            # 테스트 실행
            test_result = self._execute_tests(repo_path)
            result["test"] = test_result

            # 빌드 실행
            build_result = self._execute_build(repo_path)
            result["build"] = build_result

            # 전체 성공 여부 판단
            overall_success = (type_check == "pass" and test_result["status"] == "success" and build_result["status"] == "success")
            result["overall_success"] = overall_success

            # 상세 출력 요약 (마지막 30줄)
            all_output = f"[type_check]\n{type_check}\n\n[test]\n{test_result['output']}\n\n[build]\n{build_result['output']}"
            result["details"] = self._truncate_output(all_output)

            # 워크스페이스 정리 (main으로 복귀)
            subprocess.run(
                ["git", "checkout", "main"],
                cwd=repo_path,
                capture_output=True,
            )

        except Exception as e:
            result["overall_success"] = False
            result["details"] = str(e)

        return result

    def _execute_type_check(self, repo_path) -> str:
        """타입 검사 실행 (tsc, mypy, pyright)"""
        try:
            # package.json이 있는 경우 (프론트엔드)
            pkg_path = os.path.join(repo_path, "package.json")
            if os.path.exists(pkg_path):
                with open(pkg_path) as f:
                    pkg = json.load(f)

                # TypeScript 체크 스크립트가 있는 경우
                scripts = pkg.get("scripts", {})
                if "type-check" in scripts:
                    test_result = subprocess.run(
                        ["pnpm", "run", "type-check"],
                        cwd=repo_path,
                        capture_output=True,
                        text=True,
                        timeout=60,
                    )
                elif "tsc" in scripts:
                    test_result = subprocess.run(
                        ["npx", "tsc", "--noEmit"],
                        cwd=repo_path,
                        capture_output=True,
                        text=True,
                        timeout=60,
                    )
                else:
                    test_result = subprocess.run(
                        ["npx", "tsc", "--noEmit"],
                        cwd=repo_path,
                        capture_output=True,
                        text=True,
                        timeout=60,
                    )

                return "pass" if test_result.returncode == 0 else "fail"

            # Python인 경우 (백엔드)
            if os.path.exists(os.path.join(repo_path, "pyproject.toml")):
                test_result = subprocess.run(
                    ["mypy", "."],
                    cwd=repo_path,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                return "pass" if test_result.returncode == 0 else "fail"

            # 검사 도구가 없는 경우 success로 처리 ( mechanical check 실패가 아니라 skipped)
            return "pass"

        except Exception as e:
            return f"error: {e}"

    def _execute_tests(self, repo_path) -> Dict[str, Any]:
        """테스트 실행 (npm test, pytest 등)"""
        try:
            # package.json이 있는 경우
            pkg_path = os.path.join(repo_path, "package.json")
            if os.path.exists(pkg_path):
                with open(pkg_path) as f:
                    pkg = json.load(f)

                # test 스크립트가 있는 경우
                if "test" in pkg.get("scripts", {}):
                    test_result = subprocess.run(
                        ["pnpm", "test"],
                        cwd=repo_path,
                        capture_output=True,
                        text=True,
                        timeout=120,
                    )
                else:
                    test_result = subprocess.run(
                        ["pnpm", "test"],
                        cwd=repo_path,
                        capture_output=True,
                        text=True,
                        timeout=120,
                    )
            else:
                # Python인 경우
                test_result = subprocess.run(
                    ["pytest", "."],
                    cwd=repo_path,
                    capture_output=True,
                    text=True,
                    timeout=120,
                )

            if test_result.returncode == 0:
                return {"status": "success", "output": test_result.stdout[-2000:]}
            else:
                return {"status": "fail", "output": test_result.stdout[-1000:] + test_result.stderr[-1000:]}

        except subprocess.TimeoutExpired:
            return {"status": "fail", "output": "테스트 실행 타임아웃 (120초)"}
        except Exception as e:
            return {"status": "fail", "output": f"테스트 실행 오류: {e}"}

    def _execute_build(self, repo_path) -> Dict[str, Any]:
        """빌드 실행 (npm run build 등)"""
        try:
            # package.json이 있는 경우
            pkg_path = os.path.join(repo_path, "package.json")
            if os.path.exists(pkg_path):
                build_result = subprocess.run(
                    ["pnpm", "build"],
                    cwd=repo_path,
                    capture_output=True,
                    text=True,
                    timeout=180,
                )
            else:
                # Python인 경우 (빌드가 없는 경우가 많으므로 skipped)
                return {"status": "success", "output": "빌드 불필요 (Python 프로젝트)"}

            if build_result.returncode == 0:
                return {"status": "success", "output": build_result.stdout[-2000:]}
            else:
                return {"status": "fail", "output": build_result.stdout[-1000:] + build_result.stderr[-1000:]}

        except subprocess.TimeoutExpired:
            return {"status": "fail", "output": "빌드 실행 타임아웃 (180초)"}
        except Exception as e:
            return {"status": "fail", "output": f"빌드 실행 오류: {e}"}

    def _truncate_output(self, output: str) -> str:
        """출력 잘라내기"""
        if len(output) <= 2000:
            return output
        return output[:1000] + "\n... (중략) ...\n" + output[-1000:]

    def _build_review_prompt(self, repo: str, issue_number: int, previous_results: Dict[str, Any], context: str) -> list:
        """코드 리뷰 프롬프트 구성"""
        return self._build_prompt(
            system=self.system_prompt,
            user=(
                f"이슈 #{issue_number}의 코드 변경을 리뷰해주세요.\n\n"
                f"{context}\n\n"
                f"변경사항을 체크하고:\n"
                f"1. 코드 품질\n"
                f"2. 테스트 커버리지\n"
                f"3. 보안 사항\n"
                f"4. acceptance criteria 충족 여부\n\n"
                f"리뷰 결과와이유를 설명해주세요. 마지막에 반드시 PASS 또는 FAIL을 명시해주세요."
            ),
        )

    def _extract_verdict(self, response: str) -> str:
        """LLM 응답에서 PASS/FAIL 추출 (명시적 패턴 우선, 불확실하면 FAIL)"""
        lines = response.split('\n')

        # 마지막 20줄에서 verdict 찾기 (명시적으로 말하라고 했으므로)
        for line in reversed(lines[-20:]):
            stripped = line.upper()
            if "PASS" in stripped and "FAIL" not in stripped:
                return "PASS"
            if "FAIL" in stripped and "PASS" not in stripped:
                return "FAIL"

        # 명확한 패턴이 없으면 마지막 단어로 판단
        last_word = response.strip().split()[-1].upper() if response.strip() else ""
        if "PASS" in last_word or "SUCCESS" in last_word:
            return "PASS"
        if "FAIL" in last_word or "ERROR" in last_word:
            return "FAIL"

        # 기본값: 실패 (안전하게)
        return "FAIL"

    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        required_keys = ["status", "message"]

        return all(key in result for key in required_keys)
