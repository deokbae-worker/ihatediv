/**
 * 백엔드 API 클라이언트
 * 모든 GitHub 작업은 백엔드 프록시를 통해 수행되며, 브라우저에 토큰을 노출하지 않는다.
 * Caddy가 X-API-Key 헤더를 주입하므로 프론트엔드는 인증을 알 필요가 없다.
 */

import { z } from 'zod';

// 서버 응답은 외부 입력이므로 Zod로 검증한 뒤 타입을 얻는다 (타입 단언 없음)
export const PRIORITIES = ['높음', '보통', '낮음'] as const;
export type IssuePriority = (typeof PRIORITIES)[number];

const repoInfoSchema = z.object({
  name: z.string(),
  full_name: z.string(),
  private: z.boolean()
});

const issueSchema = z.object({
  id: z.number(),
  title: z.string(),
  stage: z.string(),
  repo: z.string(),
  labels: z.array(z.string()),
  // 이슈 상세 내용 (상세 창에 표시)
  body: z.string().optional(),
  // 라벨이 오타이거나 없으면 '보통'으로 취급
  priority: z.enum(PRIORITIES).catch('보통')
});

const createdIssueSchema = z.object({
  number: z.number(),
  title: z.string(),
  body: z.string()
});

const pendingApprovalSchema = z.object({
  issue_number: z.number(),
  stage: z.string(),
  requested_at: z.string(),
  repo: z.string().nullish(),
  // 에이전트의 마지막 코멘트(질문·결과). 대표가 무엇에 답하는지 보여 주는 데 쓴다
  last_comment: z.string().nullish()
});

export type RepoInfo = z.infer<typeof repoInfoSchema>;
export type ApiIssue = z.infer<typeof issueSchema>;
export type CreatedIssue = z.infer<typeof createdIssueSchema>;
export type PendingApproval = z.infer<typeof pendingApprovalSchema>;

const API_BASE = '/api';

async function request<S extends z.ZodType>(path: string, schema: S, options?: RequestInit): Promise<z.infer<S>> {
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

  const parsed = schema.safeParse(await response.json());
  if (!parsed.success) {
    // 서버 응답 형식이 약속과 다르면 화면에 잘못된 데이터가 들어가지 않도록 막는다
    throw new Error(`API 응답 형식 오류: ${path} (${parsed.error.issues[0]?.message ?? '알 수 없음'})`);
  }
  return parsed.data;
}

// 본문을 쓰지 않는 요청(변경 계열)은 JSON 객체이기만 하면 통과
const anyObject = z.object({}).loose();

export const api = {
  /** 저장소 목록 조회 (이슈 등록 모달용) */
  async getRepos(): Promise<RepoInfo[]> {
    const data = await request('/repos', z.object({ repos: z.array(repoInfoSchema) }));
    return data.repos;
  },

  /** 이슈 목록 조회 (대시보드용) */
  async getIssues(): Promise<ApiIssue[]> {
    const data = await request('/issues', z.object({ issues: z.array(issueSchema) }));
    return data.issues;
  },

  /** 이슈 생성 */
  async createIssue(repo: string, title: string, description: string, priority?: IssuePriority): Promise<CreatedIssue> {
    const data = await request('/issues', z.object({ issue: createdIssueSchema }), {
      method: 'POST',
      body: JSON.stringify({ repo, title, description, priority })
    });
    return data.issue;
  },

  /** 단계 변경 (드래그 앤 드롭). 이슈 번호는 저장소마다 겹치므로 repo를 함께 보낸다 */
  async updateStage(repo: string, issueId: number, newStage: string): Promise<void> {
    await request('/update-stage', anyObject, {
      method: 'POST',
      body: JSON.stringify({ repo, issue_id: issueId, stage: newStage })
    });
  },

  /** 중요도 변경 */
  async updatePriority(repo: string, issueId: number, priority: IssuePriority): Promise<void> {
    await request('/update-priority', anyObject, {
      method: 'POST',
      body: JSON.stringify({ repo, issue_id: issueId, priority })
    });
  },

  /** 승인 대기 목록 조회 */
  async getApprovals(): Promise<PendingApproval[]> {
    const data = await request('/approvals', z.object({ approvals: z.array(pendingApprovalSchema) }));
    return data.approvals;
  },

  /** 확인 단계 응답: 승인(종료로 이동) 또는 반려(재고로 이동) */
  async respondApproval(issueNumber: number, approve: boolean, comment = ''): Promise<void> {
    await request(`/approval/${issueNumber}/${approve ? 'approve' : 'reject'}`, anyObject, {
      method: 'POST',
      body: JSON.stringify({ comment })
    });
  }
};
