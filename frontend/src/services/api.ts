/**
 * 백엔드 API 클라이언트
 * 모든 GitHub 작업은 백엔드 프록시를 통해 수행되며, 브라우저에 토큰을 노출하지 않는다.
 * Caddy가 X-API-Key 헤더를 주입하므로 프론트엔드는 인증을 알 필요가 없다.
 */

export interface RepoInfo {
  name: string;
  full_name: string;
  private: boolean;
}

export const PRIORITIES = ['높음', '보통', '낮음'] as const;
export type IssuePriority = (typeof PRIORITIES)[number];

export interface ApiIssue {
  id: number;
  title: string;
  stage: string;
  repo: string;
  labels: string[];
  priority?: IssuePriority;
}

export interface CreatedIssue {
  number: number;
  title: string;
  body: string;
}

export interface PendingApproval {
  issue_number: number;
  stage: string;
  requested_at: string;
  repo?: string | null;
}

const API_BASE = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers
    }
  });

  if (!response.ok) {
    // 서버가 보낸 detail 사유가 있으면 함께 보여 준다
    const detail = await response.json().then((b: { detail?: unknown }) => (typeof b.detail === 'string' ? b.detail : '')).catch(() => '');
    throw new Error(`API 요청 실패: ${response.status} ${detail || response.statusText}`);
  }

  return response.json();
}

export const api = {
  /** 저장소 목록 조회 (이슈 등록 모달용) */
  async getRepos(): Promise<RepoInfo[]> {
    const data = await request<{ repos: RepoInfo[] }>('/repos');
    return data.repos;
  },

  /** 이슈 목록 조회 (대시보드용) */
  async getIssues(): Promise<ApiIssue[]> {
    const data = await request<{ issues: ApiIssue[] }>('/issues');
    return data.issues;
  },

  /** 이슈 생성 */
  async createIssue(repo: string, title: string, description: string, priority?: IssuePriority): Promise<CreatedIssue> {
    const data = await request<{ status: string; issue: CreatedIssue }>('/issues', {
      method: 'POST',
      body: JSON.stringify({ repo, title, description, priority })
    });
    return data.issue;
  },

  /** 단계 변경 (드래그 앤 드롭). 이슈 번호는 저장소마다 겹치므로 repo를 함께 보낸다 */
  async updateStage(repo: string, issueId: number, newStage: string): Promise<void> {
    await request('/update-stage', {
      method: 'POST',
      body: JSON.stringify({ repo, issue_id: issueId, stage: newStage })
    });
  },

  /** 우선순위 변경 */
  async updatePriority(repo: string, issueId: number, priority: IssuePriority): Promise<void> {
    await request('/update-priority', {
      method: 'POST',
      body: JSON.stringify({ repo, issue_id: issueId, priority })
    });
  },

  /** 승인 대기 목록 조회 */
  async getApprovals(): Promise<PendingApproval[]> {
    const data = await request<{ approvals: PendingApproval[] }>('/approvals');
    return data.approvals;
  },

  /** 배포 승인 또는 거부 */
  async respondApproval(issueNumber: number, approve: boolean, comment = ''): Promise<void> {
    await request(`/approval/${issueNumber}/${approve ? 'approve' : 'reject'}`, {
      method: 'POST',
      body: JSON.stringify({ comment })
    });
  }
};
