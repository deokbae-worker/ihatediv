"""
ihatediv Deploy Agent
배포 승인 확인, PR merge, 배포 결과 보고
"""

from .base import BaseAgent
from typing import Dict, Any


class DeployAgent(BaseAgent):
    """배포 에이전트"""
    
    def __init__(self, llm_client, github_client):
        super().__init__(llm_client, github_client)
        self.system_prompt = """
You are a deployment agent. Your role is to:
1. Check deployment approval (approved label)
2. Merge approved PRs into main
3. Report deployment results

Always respond in your target language.
"""
    
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """작업 실행"""
        issue_number = task.get("issue_number")
        repo = task.get("repo", "")
        
        # 1. 이슈 조회 및 승인 확인
        issue = self.github.get_issue(repo, issue_number)
        labels = issue.get("labels", []) if isinstance(issue, dict) else []
        
        # 승인 라벨 확인 (approved)
        if "approved" not in labels:
            # 미승인 상태 → 승인 요청 코멘트
            self.github.add_comment(
                repo,
                issue_number,
                "## 🔒 배포 승인 필요\n\n"
                "배포를 진행하려면 `approved` 라벨을 부여해주세요."
            )
            return {
                "stage": "deploy",
                "issue_number": issue_number,
                "status": "waiting_approval",
                "reason": "approved 라벨이 없습니다"
            }
        
        # 2. 이슈와 연관된 PR 찾기 (open 상태)
        pulls = self.github.get_pulls(repo, state="open")
        
        target_pr = None
        for pr in pulls:
            # PR 본문에 이슈 번호가 참조된 경우
            body = pr.get("body", "") if isinstance(pr, dict) else ""
            if f"#{issue_number}" in body or f"issues/{issue_number}" in body:
                target_pr = pr
                break
        
        if not target_pr:
            # PR 없으면 보고만
            self.github.add_comment(
                repo,
                issue_number,
                "## ⚠️ 배포 실패\n\n"
                f"이슈 #{issue_number}와 연관된 PR을 찾을 수 없습니다.\n\n"
                "PR을 먼저 생성해주세요."
            )
            return {
                "stage": "deploy",
                "issue_number": issue_number,
                "status": "error",
                "reason": "연관된 PR이 없습니다"
            }
        
        # 3. PR merge
        pr_number = target_pr.get("number") if isinstance(target_pr, dict) else None
        
        try:
            result = self.github.merge_pr(
                repo,
                pr_number,
                commit_message=f"Merge #{issue_number}: {issue.get('title', '')}"
            )
            
            if result.get("success"):
                # 4. 배포 완료 보고
                sha = result.get("sha", "")[:7] if result.get("sha") else ""
                
                self.github.add_comment(
                    repo,
                    issue_number,
                    f"## 🚀 배포 완료\n\n"
                    f"이슈 #{issue_number}의 작업이 배포되었습니다.\n\n"
                    f"### 배포 정보\n"
                    f"- **PR**: #{pr_number}\n"
                    f"- **커밋**: {sha}\n\n"
                    f"main 브랜치에 merge되었습니다."
                )
                
                # 라벨 변경 (deploy → done)
                self.github.add_labels(repo, issue_number, ['stage/done'])
                self.github.remove_label(repo, issue_number, 'stage/deploy')
                
                return {
                    "stage": "deploy",
                    "issue_number": issue_number,
                    "status": "deployed",
                    "pr_number": pr_number,
                    "merge_commit": sha
                }
            else:
                # merge 실패
                error_msg = result.get("message", "")
                
                self.github.add_comment(
                    repo,
                    issue_number,
                    f"## ❌ 배포 실패\n\n"
                    f"PR #{pr_number} merge 실패: {error_msg}"
                )
                
                return {
                    "stage": "deploy",
                    "issue_number": issue_number,
                    "status": "error",
                    "reason": error_msg
                }
                
        except Exception as e:
            # merge 중 예외 발생
            self.github.add_comment(
                repo,
                issue_number,
                f"## ❌ 배포 실패\n\n"
                f"오류 발생: {str(e)}"
            )
            
            return {
                "stage": "deploy",
                "issue_number": issue_number,
                "status": "error",
                "reason": str(e)
            }
    
    async def validate_output(self, task: Dict[str, Any], result: Dict[str, Any]) -> bool:
        """출력 검증"""
        required_keys = ["stage", "issue_number", "status"]
        return all(key in result for key in required_keys)
