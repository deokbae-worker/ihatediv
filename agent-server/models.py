"""
Pydantic 응답 모델 정의
FastAPI OpenAPI 스키마에 구조를 반영하여 프론트엔드 타입 동기화에 사용
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class RepoInfo(BaseModel):
    """저장소 정보"""
    name: str = Field(..., description="저장소 이름")
    full_name: str = Field(..., description="저장소 전체 경로 (owner/repo)")
    private: bool = Field(default=False, description="비공개 저장소 여부")


class IssueSummary(BaseModel):
    """이슈 요약 정보 (대시보드 카드용)"""
    id: int = Field(..., description="이슈 번호 (GitHub number)")
    title: str = Field(..., description="이슈 제목")
    stage: str = Field(..., description="작업 단계 (planning, design, development, qa, deploy 등)")
    repo: str = Field(..., description="저장소 경로 (owner/repo)")
    priority: str = Field(default="보통", description="긴급도 (높음, 보통, 낮음)")
    body: str = Field(default="", description="이슈 상세 내용")
    labels: List[str] = Field(default_factory=list, description="라벨 목록")


class IssueListResponse(BaseModel):
    """이슈 목록 응답"""
    issues: List[IssueSummary]
    repos: List[str] = Field(default_factory=list, description="전체 저장소 목록")


class RepoListResponse(BaseModel):
    """저장소 목록 응답"""
    repos: List[RepoInfo]


class CreatedIssue(BaseModel):
    """이슈 생성 결과"""
    number: int = Field(..., description="이슈 번호")
    title: str = Field(..., description="이슈 제목")
    body: str = Field(..., description="이슈 내용")


class IssueCreateResponse(BaseModel):
    """이슈 생성 응답"""
    status: str = Field(..., description="결과 상태 (success, error)")
    issue: CreatedIssue


class StageUpdateRequest(BaseModel):
    """단계 변경 요청"""
    issue_id: int = Field(..., description="이슈 번호")
    stage: str = Field(..., description="변경할 단계 (pending, kickoff, planning, design, development, qa, deploy, confirm, review, closed)")


class StageUpdateResponse(BaseModel):
    """단계 변경 응답"""
    status: str
    issue_id: int
    new_stage: str
    message: str


class HealthCheckResponse(BaseModel):
    """헬스 체크 응답"""
    status: str
    timestamp: str
    components: Dict[str, Any]


class NotificationResponse(BaseModel):
    """알림 전송 응답"""
    success: bool
    message: str


class ApprovalRequest(BaseModel):
    """승인 요청"""
    issue_number: int = Field(..., description="이슈 번호")
    stage: str = Field(default="deploy", description="승인 단계 (기본: deploy)")


class ApprovalActionRequest(BaseModel):
    """승인/거부 액션 요청"""
    comment: Optional[str] = Field(default=None, description="코멘트 (선택)")


class ApprovalResponse(BaseModel):
    """승인 상태 응답"""
    status: str
    issue_number: int
    approved: bool
    comment: Optional[str] = None


class ApprovalQueueItem(BaseModel):
    """승인 대기 목록 항목"""
    issue_number: int
    stage: str
    requested_at: str
    requester: str


class ApprovalQueueResponse(BaseModel):
    """승인 대기 목록 응답"""
    approvals: List[Dict[str, Any]]
    total: int


class ApprovalHistoryItem(BaseModel):
    """승인 히스토리 항목"""
    issue_number: int
    stage: str
    decision: str
    requested_at: str
    responded_at: str


class ApprovalHistoryResponse(BaseModel):
    """승인 히스토리 응답"""
    history: List[Dict[str, Any]]
    total: int


class WebSocketMessage(BaseModel):
    """WebSocket 메시지"""
    type: str = Field(..., description="메시지 타입 (issue_updated, stage_changed, etc.)")
    data: Any = Field(..., description="메시지 데이터")


class ErrorDetail(BaseModel):
    """에러 상세 정보"""
    field: Optional[str] = None
    message: str


class ErrorResponse(BaseModel):
    """에러 응답"""
    detail: str
    code: Optional[str] = None
