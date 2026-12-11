"""
ihatediv GitHub Client
GitHub API 클라이언트 (이슈, 라벨, PR)
"""

import os
from github import Github, GithubException
from typing import List, Dict, Any, Optional


class GitHubClient:
    """GitHub API 클라이언트"""
    
    def __init__(self):
        self.token = os.getenv("GITHUB_TOKEN", "")
        self.client = Github(self.token) if self.token else None
    
    def get_issue(self, repo: str, issue_number: int) -> Dict[str, Any]:
        """이슈 조회"""
        try:
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.get_issue(issue_number)
            return {
                "number": issue.number,
                "title": issue.title,
                "body": issue.body or "",
                "state": issue.state,
                "labels": [label.name for label in issue.labels]
            }
        except GithubException as e:
            raise Exception(f"이슈 조회 실패: {e}")
    
    def get_issues(self, repo: str, state: str = "open", labels: List[str] = None) -> List[Dict[str, Any]]:
        """이슈 목록 조회"""
        try:
            repo_obj = self.client.get_repo(repo)
            issues = repo_obj.get_issues(state=state, labels=labels)
            
            return [
                {
                    "number": issue.number,
                    "title": issue.title,
                    "body": issue.body or "",
                    "state": issue.state,
                    "labels": [label.name for label in issue.labels]
                }
                for issue in issues
            ]
        except GithubException as e:
            raise Exception(f"이슈 목록 조회 실패: {e}")
    
    def create_issue(self, repo: str, title: str, body: str, labels: List[str] = None) -> Dict[str, Any]:
        """이슈 생성"""
        try:
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.create_issue(title=title, body=body, labels=labels)
            return {
                "number": issue.number,
                "title": issue.title,
                "body": issue.body or ""
            }
        except GithubException as e:
            raise Exception(f"이슈 생성 실패: {e}")
    
    def add_labels(self, repo: str, issue_number: int, labels: List[str]) -> bool:
        """이슈에 라벨 추가"""
        try:
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.get_issue(issue_number)
            issue.add_to_labels(*labels)
            return True
        except GithubException as e:
            raise Exception(f"라벨 추가 실패: {e}")
    
    def remove_label(self, repo: str, issue_number: int, label_name: str) -> bool:
        """이슈에서 라벨 제거"""
        try:
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.get_issue(issue_number)
            issue.remove_from_labels(label_name)
            return True
        except GithubException as e:
            raise Exception(f"라벨 제거 실패: {e}")
    
    def update_label(self, repo: str, issue_number: int, old_name: str, new_name: str) -> bool:
        """라벨 이름 변경"""
        try:
            repo_obj = self.client.get_repo(repo)
            issue = repo_obj.get_issue(issue_number)
            # 라벨 변경은 실제로는 제거 + 추가
            issue.remove_from_labels(old_name)
            issue.add_to_labels(new_name)
            return True
        except GithubException as e:
            raise Exception(f"라벨 변경 실패: {e}")
    
    def create_branch(self, repo: str, base: str, new_branch: str) -> bool:
        """브랜치 생성"""
        try:
            repo_obj = self.client.get_repo(repo)
            base_branch = repo_obj.get_branch(base)
            repo_obj.create_git_ref(
                ref=f"refs/heads/{new_branch}",
                sha=base_branch.commit.sha
            )
            return True
        except GithubException as e:
            raise Exception(f"브랜치 생성 실패: {e}")
    
    def create_pr(self, repo: str, title: str, body: str, head: str, base: str) -> Dict[str, Any]:
        """PR 생성"""
        try:
            repo_obj = self.client.get_repo(repo)
            pr = repo_obj.create_pull(title=title, body=body, head=head, base=base)
            return {
                "number": pr.number,
                "title": pr.title,
                "url": pr.html_url
            }
        except GithubException as e:
            raise Exception(f"PR 생성 실패: {e}")
    
    def get_pr_diff(self, repo: str, pr_number: int) -> str:
        """PR의 diff 조회 (코드 리뷰용)"""
        try:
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
            raise Exception(f"PR diff 조회 실패: {e}")
    
    def get_pr_files(self, repo: str, pr_number: int) -> List[Dict[str, Any]]:
        """PR의 변경된 파일목록를 반환"""
        try:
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
            raise Exception(f"PR 파일목록 조회 실패: {e}")
    
    def get_commit_diff(self, repo: str, commit_sha: str) -> str:
        """특정 커밋의 diff 조회"""
        try:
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
            raise Exception(f"커밋 diff 조회 실패: {e}")

    def get_pulls(self, repo: str, state: str = "open") -> List[Dict[str, Any]]:
        """PR 목록 조회"""
        try:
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
            raise Exception(f"PR 목록 조회 실패: {e}")

    def merge_pr(self, repo: str, pr_number: int, commit_message: str = None) -> Dict[str, Any]:
        """PR merge"""
        try:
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
            raise Exception(f"PR merge 실패: {e}")

    def get_pr(self, repo: str, pr_number: int) -> Dict[str, Any]:
        """PR 조회"""
        try:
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
            raise Exception(f"PR 조회 실패: {e}")
