"""
ihatediv GitHub Client
GitHub API 클라이언트 (이슈, 라벨, PR)
Rate limit 및 토큰 만료 감지 로직 포함
"""

import os
import time
from github import Github, GithubException, RateLimitExceededException
from typing import List, Dict, Any, Optional


class GitHubClient:
    """GitHub API 클라이언트 (에러 핸들링 포함)"""
    
    def __init__(self):
        self.token = os.getenv("GITHUB_TOKEN", "")
        self.client = Github(self.token) if self.token else None
        self._rate_limit_remaining = None
        self._rate_limit_reset = None
    
    def _check_rate_limit(self):
        """Rate limit 상태 확인 및 대기"""
        if self._rate_limit_remaining is not None and self._rate_limit_remaining < 10:
            # Rate limit 임박: 재설정 시간까지 대기
            if self._rate_limit_reset:
                wait_time = max(0, self._rate_limit_reset - time.time()) + 1
                if wait_time > 0:
                    print(f"GitHub API rate limit 대기: {wait_time}초")
                    time.sleep(wait_time)
    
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
            repo_obj = self.client.get_repo(repo)
            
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
