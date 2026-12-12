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

export type IssuePriority = '높음' | '보통' | '낮음';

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

const API_BASE = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  // API 키를环境变量에서读取 (Caddy注入을等待하지 않고直接发送)
  const apiKey = import.meta.env.VITE_IHATEDIV_API_KEY || '';
  
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(apiKey && { 'X-API-Key': apiKey }),
      ...options?.headers
    }
  });

  if (!response.ok) {
    throw new Error(`API 요청 실패: ${response.status}`);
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

  /** 단계 변경 (드래그 앤 드롭) */
  async updateStage(issueId: number, newStage: string): Promise<void> {
    await request('/update-stage', {
      method: 'POST',
      body: JSON.stringify({ issue_id: issueId, stage: newStage })
    });
  }
};
