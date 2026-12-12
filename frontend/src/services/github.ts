/**
 * GitHub API 서비스
 * 이슈 조회, 통계 계산, 단계별 시간 추적
 */

export interface Issue {
  id: number;
  number: number;
  title: string;
  state: 'open' | 'closed';
  labels: Array<{ name: string }>;
  created_at: string;
  updated_at: string;
  closed_at?: string;
}

export interface StageMetrics {
  stage: string;
  count: number;
  avgHours: number;
}

export interface PerformanceMetrics {
  totalIssues: number;
  completedIssues: number;
  averageCompletionTime: string;
  stageData: StageMetrics[];
}

const STAGES = ['planning', 'design', 'development', 'qa', 'deploy'] as const;

export class GitHubService {
  private owner: string;
  private repo: string;

  constructor(owner: string, repo: string) {
    this.owner = owner;
    this.repo = repo;
  }

  private get baseUrl() {
    return `https://api.github.com/repos/${this.owner}/${this.repo}`;
  }

  private get headers() {
    return {
      Accept: 'application/vnd.github.v3+json',
      ...(import.meta.env.VITE_GITHUB_TOKEN && {
        Authorization: `Bearer ${import.meta.env.VITE_GITHUB_TOKEN}`
      })
    };
  }

  async getIssues(): Promise<Issue[]> {
    const response = await fetch(`${this.baseUrl}/issues?state=all&per_page=100`, {
      headers: this.headers
    });

    if (!response.ok) {
      throw new Error(`GitHub API 실패: ${response.status}`);
    }

    const data = await response.json();
    return data.map((issue: any) => ({
      id: issue.id,
      number: issue.number,
      title: issue.title,
      state: issue.state,
      labels: issue.labels,
      created_at: issue.created_at,
      updated_at: issue.updated_at,
      closed_at: issue.closed_at
    }));
  }

  getIssuesByStage(issues: Issue[]): Record<string, Issue[]> {
    const staged: Record<string, Issue[]> = {
      planning: [],
      design: [],
      development: [],
      qa: [],
      deploy: []
    };

    issues.forEach(issue => {
      const stage = this.getStageFromLabels(issue.labels);
      if (stage && staged[stage]) {
        staged[stage].push(issue);
      }
    });

    return staged;
  }

  private getStageFromLabels(labels: Array<{ name: string }>): string | null {
    for (const label of labels) {
      const name = label.name.toLowerCase();
      if (STAGES.includes(name as any)) {
        return name;
      }
    }
    return null;
  }

  async fetchIssues(): Promise<Issue[]> {
    try {
      return await this.getIssues();
    } catch (error) {
      console.error('GitHub API 호출 실패, 더미 데이터 사용:', error);
      return this.getStubIssues();
    }
  }

  private getStubIssues(): Issue[] {
    const now = new Date();
    const stubs: Issue[] = [
      {
        id: 1,
        number: 1,
        title: '[기획] 시스템 아키텍처 설계',
        state: 'closed',
        labels: [{ name: 'stage/planning' }],
        created_at: new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000).toISOString(),
        updated_at: new Date(now.getTime() - 5 * 24 * 60 * 60 * 1000).toISOString(),
        closed_at: new Date(now.getTime() - 5 * 24 * 60 * 60 * 1000).toISOString()
      },
      {
        id: 2,
        number: 2,
        title: '[개발] API endpoint 구현',
        state: 'open',
        labels: [{ name: 'stage/development' }],
        created_at: new Date(now.getTime() - 3 * 24 * 60 * 60 * 1000).toISOString(),
        updated_at: new Date(now.getTime() - 1 * 24 * 60 * 60 * 1000).toISOString()
      }
    ];

    return stubs;
  }

  async getIssue(number: number): Promise<Issue | null> {
    try {
      const response = await fetch(`${this.baseUrl}/issues/${number}`, {
        headers: this.headers
      });

      if (response.ok) {
        const issue = await response.json();
        return {
          id: issue.id,
          number: issue.number,
          title: issue.title,
          state: issue.state,
          labels: issue.labels,
          created_at: issue.created_at,
          updated_at: issue.updated_at,
          closed_at: issue.closed_at
        };
      }

      return null;
    } catch (error) {
      console.error(`이슈 조회 실패 (#${number}):`, error);
      return null;
    }
  }

  async updateIssue(number: number, updates: Partial<Issue>): Promise<Issue | null> {
    try {
      const response = await fetch(`${this.baseUrl}/issues/${number}`, {
        method: 'PATCH',
        headers: {
          ...this.headers,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(updates)
      });

      if (response.ok) {
        const issue = await response.json();
        return {
          id: issue.id,
          number: issue.number,
          title: issue.title,
          state: issue.state,
          labels: issue.labels,
          created_at: issue.created_at,
          updated_at: issue.updated_at,
          closed_at: issue.closed_at
        };
      }

      return null;
    } catch (error) {
      console.error(`이슈 수정 실패 (#${number}):`, error);
      return null;
    }
  }

  async addComment(number: number, comment: string): Promise<boolean> {
    try {
      const response = await fetch(`${this.baseUrl}/issues/${number}/comments`, {
        method: 'POST',
        headers: {
          ...this.headers,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ body: comment })
      });

      return response.ok;
    } catch (error) {
      console.error(`코멘트 추가 실패 (#${number}):`, error);
      return false;
    }
  }

  async getIssuesStats(issues: Issue[]): Promise<PerformanceMetrics> {
    const staged = this.getIssuesByStage(issues);

    // 단계별 이슈 수 및 평균 소요 시간
    const stageData: StageMetrics[] = STAGES.map(stage => {
      const count = staged[stage].length;

      // 단계별 소요 시간 (updated_at - created_at):
      if (count === 0) {
        return { stage, count: 0, avgHours: 0 };
      }

      const totalHours = staged[stage].reduce((sum, issue) => {
        const created = new Date(issue.created_at).getTime();
        const updated = new Date(issue.updated_at || issue.closed_at || Date.now()).getTime();
        const hours = Math.max(1, Math.round((updated - created) / (1000 * 60 * 60)));
        return sum + hours;
      }, 0);

      return {
        stage,
        count,
        avgHours: Math.round((totalHours / count) * 10) / 10
      };
    });

    // 전체 완료율 (stage/deploy 라벨이 있는 이슈)
    const totalIssues = issues.length;
    const completedIssues = this.getAllCompletedIssues(issues, staged).length;

    // 평균 완료 시간: 모든 이슈의 (업데이트 - 생성) 시간을 평균화
    const totalHours = issues.reduce((sum, issue) => {
      const created = new Date(issue.created_at).getTime();
      const updated = new Date(issue.updated_at || issue.closed_at || Date.now()).getTime();
      return sum + Math.max(1, Math.round((updated - created) / (1000 * 60 * 60)));
    }, 0);

    const avgCompletionTime = totalIssues > 0 ? Math.round((totalHours / totalIssues) * 10) / 10 : 0;

    // 평균 완료 시간을 "X일 Y시간" 형식으로 변환
    const days = Math.floor(avgCompletionTime / 24);
    const hours = Math.round(avgCompletionTime % 24);
    let avgTimeStr = '';
    if (days > 0) {
      avgTimeStr += `${days}일 `;
    }
    avgTimeStr += `${hours}시간`;

    return {
      totalIssues,
      completedIssues,
      averageCompletionTime: avgTimeStr || '1시간',
      stageData
    };
  }

  private getAllCompletedIssues(
    allIssues: Issue[],
    _staged: Record<string, Issue[]>
  ): Issue[] {
    // stage/* 라벨이 있는 이슈 = 완료됨 (deploy 제외)
    const completed = new Set(
      allIssues
        .filter(issue => {
          return issue.labels.some((l: any) =>
            l.name.startsWith('stage/') && l.name !== 'stage/deploy'
          );
        })
        .map(issue => issue.id)
    );

    return allIssues.filter(issue => completed.has(issue.id));
  }
}

export const githubService = new GitHubService(
  import.meta.env.VITE_GITHUB_OWNER || 'deokbae-worker',
  import.meta.env.VITE_GITHUB_REPO || 'ihatediv'
);
