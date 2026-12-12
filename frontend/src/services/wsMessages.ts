import { z } from 'zod';
import { PRIORITIES, type ApiIssue } from './api';

// 서버가 WebSocket으로 보내는 "바뀐 내용" 알림 (외부 입력이므로 Zod로 검증)
const stageMessage = z.object({
  type: z.literal('issue_updated'),
  issue_id: z.number(),
  repo: z.string(),
  new_stage: z.string()
});

const priorityMessage = z.object({
  type: z.literal('priority_updated'),
  issue_id: z.number(),
  repo: z.string(),
  priority: z.enum(PRIORITIES)
});

const messageSchema = z.discriminatedUnion('type', [stageMessage, priorityMessage]);

/**
 * 알림에 담긴 변경을 이슈 목록에 바로 적용한다 (GitHub에서 전체 목록을 다시 읽기 전에 화면을 먼저 맞추기 위함).
 * 알 수 없는 알림이거나 대상 이슈가 없으면 목록을 그대로 돌려준다.
 */
export function applyWsMessage(issues: ApiIssue[], raw: unknown): ApiIssue[] {
  const parsed = messageSchema.safeParse(raw);
  if (!parsed.success) return issues;
  const msg = parsed.data;

  // 이슈 번호는 저장소마다 겹치므로 저장소까지 같아야 같은 이슈로 본다
  return issues.map(issue => {
    if (issue.id !== msg.issue_id || issue.repo !== msg.repo) return issue;
    return msg.type === 'issue_updated' ? { ...issue, stage: msg.new_stage } : { ...issue, priority: msg.priority };
  });
}
