"""
ihatediv GitHub Client
GitHub API 클라이언트 (이슈, 라벨, PR)
Rate limit 및 토큰 만료 감지 로직 포함
"""

import os
import re
import time

import requests
from github import Github, GithubException, RateLimitExceededException
from typing import List, Dict, Any, Optional


class GitHubClient:
    """GitHub API 클라이언트 (에러 핸들링 포함)"""
    
    def __init__(self):
        self.token = os.getenv("GITHUB_TOKEN", "")
        # 한 쪽에 100개씩 받아 페이지 왕복을 줄인다 (기본 30개)
        self.client = Github(self.token, per_page=100) if self.token else None
    
    # 남은 요청 수가 이보다 적으면 새 요청을 보내지 않는다
    RATE_LIMIT_FLOOR = 10

    def _check_rate_limit(self):
        """남은 요청 수가 거의 없으면 기다리지 않고 바로 실패시킨다

        값은 직전 응답 헤더에서 읽으므로 추가 호출이 없다(첫 요청 전에만 한 번 조회).
        재설정까지 sleep하면 작업 스레드가 길게는 한 시간 붙잡히므로 대기하지 않는다.
        """
        # 테스트용 가짜 클라이언트에는 이 값이 없다
        if not isinstance(self.client, Github):
            return
        remaining, _limit = self.client.rate_limiting
        if 0 <= remaining < self.RATE_LIMIT_FLOOR:
            wait = max(0, int(self.client.rate_limiting_resettime - time.time()))
            raise Exception(f"GitHub API 요청 한도가 거의 소진되었습니다(남은 {remaining}회, 약 {wait}초 후 재설정)")
    
    def remaining_requests(self) -> Optional[int]:
        """직전 응답 기준 남은 GitHub API 요청 수 (모르면 None, 추가 호출 없음)"""
        if not isinstance(self.client, Github):
            return None
        try:
            remaining, limit = self.client._Github__requester.rate_limiting
            return remaining if limit > 0 else None
        except Exception:
            return None

    def _handle_github_error(self, e: GithubException, operation: str) -> None:
        """GitHub API 오류 핸들링"""
        if isinstance(e, RateLimitExceededException):
            # sleep으로 대기하면 서버 전체가 멈추므로, 재설정 시각만 알리고 즉시 실패시킨다
            reset_time = e.headers.get('X-RateLimit-Reset') if hasattr(e, 'headers') and e.headers else None
            wait_hint = f" (약 {max(0, int(reset_time) - int(time.time()))}초 후 재설정)" if reset_time else ""
            raise Exception(f"Rate limit 초과로 {operation} 실패{wait_hint}")
        
        elif e.status == 401:
            # 토큰 만료 또는 무효
            raise Exception(f"GitHub 인증 실패. 토큰을 확인하세요: {operation}")
        
        elif e.status == 403:
            # 권한 부족 (token scopes 문제)
            raise Exception(f"GitHub 권한 부족: {operation}")
        
        elif e.status == 404:
            # 리소스 없음
            raise Exception(f"GitHub 리소스 없음: {operation}")
        
        else:
            # 기타 오류
            raise Exception(f"GitHub API 오류 ({operation}): {e}")
    
    def get_repos(self, max_count: int = 100) -> List[Dict[str, Any]]:
        """계정의 저장소 목록 조회 (업데이트 순)"""
        try:
            self._check_rate_limit()
            user = self.client.get_user()
            # type="owner"는 본인이 소유한 저장소만, sort="updated"는 최근 업데이트 순
            repos = user.get_repos(sort="updated", type="owner")

            result = []
            for repo in list(repos)[:max_count]:  # rate limit 고려
                result.append({
                    "name": repo.name,
                    "full_name": repo.full_name,
                    "private": repo.private
                })
            return result
        except GithubException as e:
            self._handle_github_error(e, "저장소 목록 조회")
            raise

    # AGENTS.md 짧은 캐시 (저장소 → (읽은 시각, 내용)). 에이전트가 연달아 실행돼도 API 호출을 줄인다
    _agents_md_cache: Dict[str, tuple] = {}
    AGENTS_MD_TTL_SECONDS = 60

    def get_agents_md(self, repo: str) -> str:
        """저장소 루트의 AGENTS.md 내용을 읽는다 (없으면 빈 문자열). 에이전트들이 같은 프로젝트 규칙을 따르게 하기 위함"""
        cached = self._agents_md_cache.get(repo)
        if cached and time.time() - cached[0] < self.AGENTS_MD_TTL_SECONDS:
            return cached[1]
        text = ""
        try:
            self._check_rate_limit()
            content = self.client.get_repo(repo).get_contents("AGENTS.md")
            # 디렉터리거나(목록이 돌아옴) 파일이 아니면 무시
            if not isinstance(content, list):
                text = content.decoded_content.decode("utf-8", errors="replace")
        except GithubException as e:
            # 파일이 없는 저장소는 정상(규칙 없이 진행). 그 밖의 오류만 알린다
            if e.status != 404:
                self._handle_github_error(e, "AGENTS.md 조회")
                raise
        self._agents_md_cache[repo] = (time.time(), text)
        return text

    def get_issue(self, repo: str, issue_number: int) -> Dict[str, Any]:
        """이슈 조회"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.get_issue(issue_number)
            return {
                "number": issue.number,
                "title": issue.title,
                "body": issue.body or "",
                "state": issue.state,
                "repo": repo,
                "labels": [label.name for label in issue.labels]
            }
        except GithubException as e:
            self._handle_github_error(e, "이슈 조회")
            raise
    
    def get_issues(self, repo: str, state: str = "open", labels: List[str] = None, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """이슈 목록 조회 (limit이 있으면 앞에서부터 그 개수까지만 읽는다: 닫힌 이슈가 많을 때 API 호출을 줄이기 위함)"""
        try:
            self._check_rate_limit()
            # lazy=True: 저장소 정보 조회(GET /repos) 왕복 없이 바로 이슈 목록을 요청한다
            repo_obj = self.client.get_repo(repo, lazy=True)
            
            # labels가 None이면 전달하지 않음 (PyGithub는 None을 받지 않음)
            if labels is not None:
                issues = repo_obj.get_issues(state=state, labels=labels)
            else:
                issues = repo_obj.get_issues(state=state)
            
            result = []
            # GitHub 이슈 API는 PR도 이슈로 돌려주므로 PR은 제외한다
            for issue in issues:
                if issue.pull_request:
                    continue
                result.append({
                    "number": issue.number,
                    "title": issue.title,
                    "body": issue.body or "",
                    "state": issue.state,
                    "repo": repo,
                    "labels": [label.name for label in issue.labels]
                })
                if limit is not None and len(result) >= limit:
                    break
            return result
        except GithubException as e:
            self._handle_github_error(e, "이슈 목록 조회")
            raise
    
    def create_issue(self, repo: str, title: str, body: str, labels: List[str] = None) -> Dict[str, Any]:
        """이슈 생성 (PyGithub은 labels=None 불가 → 빈 리스트로 변환해 전달)"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.create_issue(title=title, body=body, labels=labels or [])
            return {
                "number": issue.number,
                "title": issue.title,
                "body": issue.body or ""
            }
        except GithubException as e:
            self._handle_github_error(e, "이슈 생성")
            raise
    
    def add_labels(self, repo: str, issue_number: int, labels: List[str]) -> bool:
        """이슈에 라벨 추가"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.get_issue(issue_number)
            issue.add_to_labels(*labels)
            return True
        except GithubException as e:
            self._handle_github_error(e, "라벨 추가")
            raise
    
    def remove_label(self, repo: str, issue_number: int, label_name: str) -> bool:
        """이슈에서 라벨 제거"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.get_issue(issue_number)
            issue.remove_from_labels(label_name)
            return True
        except GithubException as e:
            self._handle_github_error(e, "라벨 제거")
            raise
    
    def get_comments(self, repo: str, issue_number: int) -> List[Dict[str, str]]:
        """이슈 코멘트 목록 (오래된 순). 온보딩 문답을 모으는 데 쓴다"""
        try:
            self._check_rate_limit()
            issue = self.client.get_repo(repo).get_issue(issue_number)
            return [{"user": c.user.login if c.user else "", "body": c.body or ""} for c in issue.get_comments()]
        except GithubException as e:
            self._handle_github_error(e, "코멘트 조회")
            raise

    def issue_activity(self, repo: str, issue_number: int, limit: int = 5) -> Dict[str, Any]:
        """상세 창용: 최근 코멘트(새 것이 아래)와 이 이슈의 에이전트 PR(브랜치 agent/issue-<번호>-)"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo, lazy=True)
            comments = list(repo_obj.get_issue(issue_number).get_comments())[-limit:]
            prefix = f"agent/issue-{issue_number}-"
            pulls = []
            # 최근 PR 30개만 본다 (오래된 PR까지 훑으면 호출이 늘어난다)
            for pr in repo_obj.get_pulls(state="all", sort="created", direction="desc")[:30]:
                if pr.head.ref.startswith(prefix):
                    pulls.append({"number": pr.number, "url": pr.html_url, "state": "merged" if pr.merged_at else pr.state})
            return {
                "comments": [
                    {"user": c.user.login if c.user else "", "body": (c.body or "")[:800], "created_at": c.created_at.isoformat()}
                    for c in comments
                ],
                "pulls": pulls,
            }
        except GithubException as e:
            self._handle_github_error(e, "이슈 진행 기록 조회")
            raise

    def add_comment(self, repo: str, issue_number: int, body: str) -> bool:
        """이슈에 코멘트 추가 (에이전트 결과·승인 요청 기록용)"""
        try:
            self._check_rate_limit()
            issue = self.client.get_repo(repo).get_issue(issue_number)
            issue.create_comment(body)
            return True
        except GithubException as e:
            self._handle_github_error(e, "코멘트 추가")
            raise

    def replace_label_group(self, repo: str, issue_number: int, prefix: str, new_label: str) -> List[str]:
        """prefix로 시작하는 라벨(stage/, priority/ 등)을 모두 지우고 new_label 하나만 남긴다.

        이슈를 한 번만 조회하고, 전체 라벨을 한 번에 덮어써 중간 실패로 라벨이 사라지는 일을 막는다.
        변경 후 전체 라벨 목록을 반환한다.
        """
        try:
            self._check_rate_limit()
            issue = self.client.get_repo(repo).get_issue(issue_number)
            kept = [label.name for label in issue.labels if not label.name.startswith(prefix)]
            new_labels = kept + [new_label]
            issue.set_labels(*new_labels)
            return new_labels
        except GithubException as e:
            self._handle_github_error(e, "라벨 교체")
            raise

    def set_issue_state(self, repo: str, issue_number: int, state: str) -> bool:
        """이슈를 열거나 닫는다 (이미 그 상태면 호출하지 않는다)"""
        try:
            self._check_rate_limit()
            issue = self.client.get_repo(repo).get_issue(issue_number)
            if issue.state != state:
                issue.edit(state=state)
            return True
        except GithubException as e:
            self._handle_github_error(e, "이슈 상태 변경")
            raise

    def update_label(self, repo: str, issue_number: int, old_name: str, new_name: str) -> bool:
        """라벨 이름 변경"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.get_issue(issue_number)
            # 라벨 변경은 실제로는 제거 + 추가
            issue.remove_from_labels(old_name)
            issue.add_to_labels(new_name)
            return True
        except GithubException as e:
            self._handle_github_error(e, "라벨 변경")
            raise
    
    def create_branch(self, repo: str, base: str, new_branch: str) -> bool:
        """브랜치 생성"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            base_branch = repo_obj.get_branch(base)
            repo_obj.create_git_ref(
                ref=f"refs/heads/{new_branch}",
                sha=base_branch.commit.sha
            )
            return True
        except GithubException as e:
            self._handle_github_error(e, "브랜치 생성")
            raise
    
    def default_branch(self, repo: str) -> str:
        """저장소의 기본 브랜치 이름 (보통 main)"""
        try:
            self._check_rate_limit()
            return self.client.get_repo(repo).default_branch
        except GithubException as e:
            self._handle_github_error(e, "기본 브랜치 조회")
            raise

    def put_file(self, repo: str, path: str, content: str, message: str, branch: str) -> None:
        """브랜치에 새 파일을 커밋한다 (작업 공간 없이 API로 올린다)"""
        try:
            self._check_rate_limit()
            self.client.get_repo(repo).create_file(path, message, content, branch=branch)
            # 방금 올린 AGENTS.md를 바로 읽을 수 있도록 캐시를 비운다
            self._agents_md_cache.pop(repo, None)
        except GithubException as e:
            self._handle_github_error(e, "파일 올리기")
            raise

    def create_pr(self, repo: str, title: str, body: str, head: str, base: str) -> Dict[str, Any]:
        """PR 생성"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            pr = repo_obj.create_pull(title=title, body=body, head=head, base=base)
            return {
                "number": pr.number,
                "title": pr.title,
                "url": pr.html_url
            }
        except GithubException as e:
            self._handle_github_error(e, "PR 생성")
            raise
    
    def get_pr_diff(self, repo: str, pr_number: int) -> str:
        """PR의 diff 조회 (코드 리뷰용)"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            pr = repo_obj.get_pull(pr_number)
            
            # PR의 변경된 파일목록를 가져오기
            files = pr.get_files()
            
            diff_text = []
            for file in files:
                diff_text.append(f"### {file.filename}\n")
                diff_text.append(f"변경유형: {file.status}\n")
                diff_text.append(f"추가: +{file.additions}, 삭제: -{file.deletions}\n")
                diff_text.append(f"변경된 lines: {file.changes}개\n\n")
                
                if file.patch:
                    # patch내용 (diff)
                    diff_text.append("```diff\n")
                    diff_text.append(file.patch)
                    diff_text.append("\n```\n")
            
            return "\n".join(diff_text)
        except GithubException as e:
            self._handle_github_error(e, "PR diff 조회")
            raise
    
    def get_pr_files(self, repo: str, pr_number: int) -> List[Dict[str, Any]]:
        """PR의 변경된 파일목록를 반환"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            pr = repo_obj.get_pull(pr_number)
            
            files = []
            for file in pr.get_files():
                files.append({
                    "filename": file.filename,
                    "status": file.status,  # added, removed, modified, renamed
                    "additions": file.additions,
                    "deletions": file.deletions,
                    "changes": file.changes,
                    "patch": file.patch if hasattr(file, 'patch') and file.patch else None
                })
            
            return files
        except GithubException as e:
            self._handle_github_error(e, "PR 파일목록 조회")
            raise
    
    def get_commit_diff(self, repo: str, commit_sha: str) -> str:
        """특정 커밋의 diff 조회"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            commit = repo_obj.get_commit(commit_sha)
            
            diff_text = []
            for file in commit.files:
                diff_text.append(f"### {file.filename}\n")
                diff_text.append(f"변경유형: {file.status}\n")
                diff_text.append(f"추가: +{file.additions}, 삭제: -{file.deletions}\n\n")
                
                if file.patch:
                    diff_text.append("```diff\n")
                    diff_text.append(file.patch)
                    diff_text.append("\n```\n\n")
            
            return "\n".join(diff_text)
        except GithubException as e:
            self._handle_github_error(e, "커밋 diff 조회")
            raise

    def get_pulls(self, repo: str, state: str = "open") -> List[Dict[str, Any]]:
        """PR 목록 조회"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            pulls = repo_obj.get_pulls(state=state, sort="created", direction="desc")
            
            return [
                {
                    "number": pr.number,
                    "title": pr.title,
                    "state": pr.state,
                    "head": {"ref": pr.head.ref, "sha": pr.head.sha},
                    "base": {"ref": pr.base.ref, "sha": pr.base.sha},
                    "body": pr.body or "",
                    "merged": pr.merged,
                    "mergeable": pr.mergeable if hasattr(pr, 'mergeable') else None
                }
                for pr in pulls
            ]
        except GithubException as e:
            self._handle_github_error(e, "PR 목록 조회")
            raise

    def merge_pr(self, repo: str, pr_number: int, commit_message: str = None) -> Dict[str, Any]:
        """PR merge"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            pr = repo_obj.get_pull(pr_number)
            
            if not pr.mergeable:
                return {
                    "success": False,
                    "message": "PR을 merge할 수 없습니다 (충돌 또는 상태 확인 필요)"
                }
            
            result = pr.merge(commit_message=commit_message or f"Merge PR #{pr_number}")
            
            return {
                "success": result,
                "merged": pr.merged,
                "sha": pr.head.sha if hasattr(pr, 'head') else None
            }
        except GithubException as e:
            self._handle_github_error(e, "PR merge")
            raise

    def get_pr_info(self, repo: str, pr_number: int) -> Dict[str, Any]:
        """PR 상태 요약 (감시용): 최신 커밋, 열림/병합 여부, 병합 가능 여부"""
        try:
            self._check_rate_limit()
            pr = self.client.get_repo(repo).get_pull(pr_number)
            return {
                "head_sha": pr.head.sha,
                "branch": pr.head.ref,
                "state": pr.state,
                "merged": pr.merged,
                "mergeable": pr.mergeable,
            }
        except GithubException as e:
            self._handle_github_error(e, "PR 정보 조회")
            raise

    # CI 로그에서 모델에게 보여 줄 끝부분 줄 수·글자 수 (프롬프트가 너무 커지지 않게)
    LOG_TAIL_LINES = 80
    LOG_TAIL_CHARS = 6000
    # 로그 줄 앞의 시각(2026-12-14T06:26:36.7984447Z)과 색 제어 문자
    _LOG_TIME = re.compile(r"^\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ")
    _ANSI = re.compile(r"\x1b\[[0-9;]*m")

    def actions_log_tail(self, repo: str, job_id: int) -> str:
        """GitHub Actions 잡 로그의 끝부분 (실패 원인은 대개 마지막 줄들에 있다). 받지 못하면 빈 문자열"""
        if not self.token:
            return ""
        try:
            res = requests.get(
                f"https://api.github.com/repos/{repo}/actions/jobs/{job_id}/logs",
                headers={"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"},
                timeout=30,
            )
            if res.status_code != 200:
                return ""
            lines = [self._ANSI.sub("", self._LOG_TIME.sub("", l)) for l in res.text.splitlines()]
            # 그룹 표시 줄(##[group] 등 빈 껍데기)은 빼고 끝부분만 남긴다
            lines = [l for l in lines if l.strip() and not l.startswith("##[endgroup]")]
            return "\n".join(lines[-self.LOG_TAIL_LINES:])[-self.LOG_TAIL_CHARS:]
        except Exception:
            return ""

    def get_ci_status(self, repo: str, sha: str) -> Dict[str, Any]:
        """커밋의 CI 결과 요약.

        - ci: 일반 검사(테스트·빌드 등) 상태 success / failure / pending / none(검사 없음)
        - review: CodeRabbit 검사 상태 done / pending / none
        - failures: 실패한 검사 이름과 요약
        CodeRabbit는 코드 리뷰 도구라 CI 성공 여부와 분리해서 본다.
        """
        try:
            self._check_rate_limit()
            commit = self.client.get_repo(repo).get_commit(sha)
            ci_states: List[str] = []
            review_states: List[str] = []
            failures: List[str] = []

            for run in commit.get_check_runs():
                name = run.name or ""
                is_review = "coderabbit" in name.lower()
                if run.status != "completed":
                    state = "pending"
                elif run.conclusion in ("success", "neutral", "skipped"):
                    state = "success"
                else:
                    state = "failure"
                    if not is_review:
                        summary = ((run.output.title or "") + " " + (run.output.summary or "")).strip() if run.output else ""
                        failure = f"{name}: {summary[:300]}" if summary else name
                        # GitHub Actions 검사는 요약이 거의 비어 있어 원인을 알 수 없으므로 잡 로그 끝부분을 붙인다
                        if getattr(getattr(run, "app", None), "slug", "") == "github-actions":
                            tail = self.actions_log_tail(repo, run.id)
                            if tail:
                                failure += f"\n  로그 끝부분:\n```\n{tail}\n```"
                        failures.append(failure)
                (review_states if is_review else ci_states).append(state)

            combined = commit.get_combined_status()
            for st in combined.statuses:
                is_review = "coderabbit" in (st.context or "").lower()
                state = {"success": "success", "pending": "pending"}.get(st.state, "failure")
                if state == "failure" and not is_review:
                    failures.append(f"{st.context}: {(st.description or '')[:300]}")
                (review_states if is_review else ci_states).append(state)

            def summarize(states: List[str]) -> str:
                if not states:
                    return "none"
                if "failure" in states:
                    return "failure"
                if "pending" in states:
                    return "pending"
                return "success"

            review = summarize(review_states)
            return {
                "ci": summarize(ci_states),
                "review": {"success": "done", "failure": "done"}.get(review, review),
                "failures": failures,
            }
        except GithubException as e:
            self._handle_github_error(e, "CI 상태 조회")
            raise

    def get_review_feedback(self, repo: str, pr_number: int, reviewer: str = "coderabbitai", exclude_ids: Optional[set] = None) -> List[Dict[str, Any]]:
        """PR의 인라인 리뷰 코멘트 중 특정 리뷰어(기본 CodeRabbit)의 것만 모은다 (이미 본 코멘트는 제외)"""
        try:
            self._check_rate_limit()
            pr = self.client.get_repo(repo).get_pull(pr_number)
            exclude_ids = exclude_ids or set()
            result = []
            for c in pr.get_review_comments():
                login = (c.user.login if c.user else "") or ""
                if not login.lower().startswith(reviewer) or c.id in exclude_ids:
                    continue
                result.append({"id": c.id, "path": c.path, "line": c.line or c.original_line, "body": c.body or ""})
            return result
        except GithubException as e:
            self._handle_github_error(e, "리뷰 코멘트 조회")
            raise

    def squash_merge_pr(self, repo: str, pr_number: int, title: Optional[str] = None) -> Dict[str, Any]:
        """PR을 squash로 병합하고 브랜치를 지운다. 충돌 등으로 병합할 수 없으면 사유를 돌려준다"""
        try:
            self._check_rate_limit()
            pr = self.client.get_repo(repo).get_pull(pr_number)
            if pr.merged:
                return {"merged": True, "message": "이미 병합됨"}
            if pr.mergeable is False:
                return {"merged": False, "message": "충돌 등으로 병합할 수 없습니다"}
            kwargs = {"merge_method": "squash", "delete_branch": True}
            if title:
                kwargs["commit_title"] = title
            result = pr.merge(**kwargs)
            return {"merged": bool(result.merged), "message": result.message}
        except GithubException as e:
            self._handle_github_error(e, "PR 병합")
            raise

    # CHANGELOG 버전 제목: "## [1.2.3] - 날짜" 또는 "## 1.2.3 - 날짜"
    _CHANGELOG_HEAD = re.compile(r"^## \[?(\d+\.\d+\.\d+)\]?.*$", re.M)

    def release_from_changelog(self, repo: str) -> str:
        """기본 브랜치 CHANGELOG.md 맨 위 버전에 릴리스가 없으면 만든다 (만든 태그, 없으면 빈 문자열)

        본문은 그 버전 절이다. 이미 있는 태그·CHANGELOG가 없는 저장소는 건너뛴다.
        """
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            try:
                text = repo_obj.get_contents("CHANGELOG.md").decoded_content.decode("utf-8", errors="replace")
            except GithubException as e:
                if e.status == 404:
                    return ""
                raise
            heads = list(self._CHANGELOG_HEAD.finditer(text))
            if not heads:
                return ""
            tag = f"v{heads[0].group(1)}"
            try:
                repo_obj.get_release(tag)
                return ""
            except GithubException as e:
                if e.status != 404:
                    raise
            end = heads[1].start() if len(heads) > 1 else len(text)
            notes = text[heads[0].end():end].strip()
            branch = repo_obj.default_branch
            repo_obj.create_git_release(tag, tag, notes, target_commitish=repo_obj.get_branch(branch).commit.sha)
            return tag
        except GithubException as e:
            self._handle_github_error(e, "릴리스 만들기")
            raise

    def get_pr(self, repo: str, pr_number: int) -> Dict[str, Any]:
        """PR 조회"""
        try:
            self._check_rate_limit()
            repo_obj = self.client.get_repo(repo)
            pr = repo_obj.get_pull(pr_number)
            
            return {
                "number": pr.number,
                "title": pr.title,
                "state": pr.state,
                "merged": pr.merged,
                "mergeable": pr.mergeable if hasattr(pr, 'mergeable') else None
            }
        except GithubException as e:
            self._handle_github_error(e, "PR 조회")
            raise
    
    def get_rate_limit_status(self) -> Dict[str, Any]:
        """현재 rate limit 상태 반환"""
        try:
            if not self.client:
                return {"error": "GitHub 클라이언트가 초기화되지 않았습니다"}
            
            # PyGithub는 rate limit 정보를 직접 제공하지 않으므로
            # 실제 API 호출을 통해 확인
            core_limit = self.client.get_rate_limit().core
            return {
                "remaining": core_limit.remaining,
                "reset": int(core_limit.reset.timestamp()) if hasattr(core_limit.reset, 'timestamp') else None
            }
        except Exception as e:
            return {"error": f"rate limit 상태 조회 실패: {e}"}
