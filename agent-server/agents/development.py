"""
ihatediv Development Agent (Full-Stack)
프론트엔드 + 백엔드 통합 개발 에이전트

LLM에게 받은 코드 변경안을 대상 저장소 워크스페이스에 실제로 적용하고,
브랜치를 만들어 커밋·푸시한 뒤 PR을 생성한다.
"""

import os
import re
from .base import BaseAgent
from typing import Dict, Any, List
import policy
from workspace import WorkspaceManager


class DevelopmentAgent(BaseAgent):
    """풀스택 개발 에이전트 (프론트엔드 + 백엔드 통합)"""
    MODEL_ENV = "DEVELOPMENT_MODEL"  # 개발 담당 모델(예: qwen)


    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.workspace = WorkspaceManager()
        self.system_prompt = """
You are a full-stack developer agent. Your role is to:
1. Implement both frontend (React, Vite) and backend (FastAPI) code
2. Write UI components, API endpoints, and server logic
3. Create responsive layouts and database integrations
4. Fix bugs in both frontend and backend

Always respond in your target language.

When generating code changes, you MUST use the following format exactly:

===FILE: path/to/file===
{full file content}
===END_FILE===

Only output the file changes needed. Do not include explanations outside the file blocks.
"""

    def _build_prompt(self, system: str, user: str, previous_results=None) -> str:
        """프롬프트 생성"""
        prompt = user
        
        if previous_results:
            context = ""
            for stage_name, result in previous_results.items():
                content = result.get('message', '') or str(result)
                context += f"\n[{stage_name} 단계 결과]\n{content[:500]}\n"
            prompt = f"{context}\n---\n{prompt}"
        
        return prompt

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행 (워크스페이스에서 코드 수정 → 커밋 → 푸시 → PR)"""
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

        owner, name = repo.split('/', 1)

        # 이슈 내용 조회
        issue = await self.gh("get_issue", repo, issue_number)

        # LLM에게 코드 변경안 생성 요청 (이전 단계 결과가 있으면 컨텍스트로 전달)
        prompt = self._build_prompt(
            system=self.system_prompt,
            user=(
                f"이슈 #{issue_number}: {issue['title']}\n\n내용:\n{issue['body']}\n\n"
                f"위 이슈를 해결하는 코드를 작성해주세요. "
                f"변경할 파일과 내용을 아래 형식으로 출력하세요:\n\n"
                f"===FILE: 파일경로===\n"
                f"파일내용\n"
                f"===END_FILE===",
            ),
            previous_results=task.get('previous_results') or None,
        )

        response = await self.llm.chat(prompt, model=self.model)

        # 응답에서 파일 변경 파싱
        changes = self._parse_changes(response)

        if not changes:
            return {"status": "error", "message": "코드 변경이 없습니다. LLM 응답을 확인하세요.", "data": None}

        # 정책 검증 (보호 경로, 파일 수 상한)
        validation_ok, reason = policy.validate_changes(changes)
        if not validation_ok:
            return {"status": "error", "message": f"정책 위반: {reason}", "data": None}

        token = os.getenv("GITHUB_TOKEN", "")
        
        try:
            repo_path = self.workspace.ensure_repo(owner, name, token)

            # 브랜치 생성 (이슈 번호 기반)
            branch_name = f"agent/issue-{issue_number}-{self._slug(issue['title'])}"
            self.workspace.create_branch(repo_path, branch_name)

            # 코드 변경 적용
            changed_files = self._apply_changes(repo_path, changes)

            # 커밋
            commit_message = f"feat: 이슈 #{issue_number} {self._short_title(issue['title'])}"
            self.workspace.commit_changes(repo_path, commit_message)

            # 푸시
            self.workspace.push_branch(repo_path, branch_name, token)
        except Exception as e:
            return {"status": "error", "message": f"워크스페이스 작업 실패: {str(e)}", "data": None}

        # PR 생성
        pr_url = ""
        try:
            pr_data = await self.gh("create_pr", 
                repo,
                title=f"feat: {issue['title'][:50]}",
                body=self._pr_body(issue_number, changed_files),
                head=branch_name,
                base="main",
            )
            pr_url = pr_data.get("url", "") if isinstance(pr_data, dict) else ""
        except Exception as e:
            # PR 생성 실패해도 코드는 푸시됐으므로 보고
            pr_url = f"(PR 생성 실패: {str(e)})"

        # 다음 단계로 라벨 변경 (development → qa)
        # stage/* 라벨을 한 번에 교체 (옛 단계 라벨이 남거나 모두 사라지는 일을 막는다)
        await self.gh("replace_label_group", repo, issue_number, "stage/", "stage/qa")

        return {
            "status": "success",
            "message": f"코드 변경 완료 (브랜치: {branch_name}, 파일 {len(changed_files)}개)",
            "data": {"files_changed": changed_files, "branch": branch_name, "pr_url": pr_url},
        }

    def _parse_changes(self, response: str) -> List[Dict[str, Any]]:
        """LLM 응답에서 파일 변경 파싱"""
        changes = []
        pattern = r'===FILE: (.+?)===\n(.*?)\n?===END_FILE==='
        for match in re.finditer(pattern, response, re.DOTALL):
            path = match.group(1).strip()
            content = match.group(2)
            if path and content:
                changes.append({"path": path, "content": content})
        return changes

    def _apply_changes(self, repo_path, changes: List[Dict[str, Any]]) -> List[str]:
        """변경된 파일을 워크스페이스에 적용"""
        changed = []
        for change in changes:
            file_path = repo_path / change['path']

            # 하위 디렉토리가 없으면 생성
            file_path.parent.mkdir(parents=True, exist_ok=True)

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(change['content'])

            changed.append(change['path'])

        return changed

    def _slug(self, title: str) -> str:
        """이슈 제목을 브랜치용 슬러그로 변환"""
        import unicodedata
        # 한글 등 유니코드 유지, 공백만 하이픈으로
        slug = unicodedata.normalize('NFC', title)
        slug = re.sub(r'[^\w\s-]', '', slug, flags=re.UNICODE)
        slug = re.sub(r'[\s]+', '-', slug).strip('-').lower()
        return slug[:30]

    def _short_title(self, title: str) -> str:
        """커밋 메시지용 짧은 제목"""
        return title[:50]

    def _pr_body(self, issue_number: int, changed_files: List[str]) -> str:
        """PR 본문 생성"""
        files_list = '\n'.join(f"- `{f}`" for f in changed_files)

        return f"""
## 이슈 #{issue_number} 완료

**변경된 파일:**
{files_list}

closes #{issue_number}
"""

    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        required_keys = ["status", "files_changed"]

        return all(key in result for key in required_keys)
