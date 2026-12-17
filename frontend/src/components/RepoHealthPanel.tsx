import { useCallback, useEffect, useRef, useState } from 'react';
import { api, HEALTH_LEVELS, type ApiIssue, type HealthLevel, type IssuePriority, type RepoHealth } from '../services/api';
import { displayRepo, issueRef, repoAnchor } from '../services/format';
import { findingIssue, findingKey, findingMarker } from '../services/inspection';

// 등급 색: 심각 빨강, 경고 주황, 주의 노랑, 정상 기본 초록 (어두운 바탕에서 대비 4.5:1 이상인 400 단계)
const LEVEL_CLASS: Record<HealthLevel, string> = {
  심각: 'text-red-400 border-red-400',
  경고: 'text-orange-400 border-orange-400',
  주의: 'text-yellow-400 border-yellow-400',
  정상: 'text-crt-fg border-crt-line'
};

// 점검 항목으로 이슈를 만들 때의 중요도
const LEVEL_PRIORITY: Record<HealthLevel, IssuePriority> = { 심각: '높음', 경고: '보통', 주의: '낮음', 정상: '낮음' };

const PR_STATE: Record<string, string> = { open: '진행 중', closed: '닫힘', merged: '병합됨' };
const CI_STATE: Record<string, string> = { success: '통과', failure: '실패', pending: '진행 중', none: '없음' };

interface RepoHealthPanelProps {
  /** 대시보드의 이슈 목록 (같은 점검 항목의 열린 이슈가 있는지 확인하는 데 쓴다) */
  issues: ApiIssue[];
  /** 이미 등록된 이슈를 누르면 현황 탭의 그 카드로 이동한다 */
  onOpenIssue: (repo: string, id: number) => void;
  /** 점검 탭이 보이는 중인지 (들어올 때마다 최신으로 다시 점검한다) */
  active?: boolean;
}

// 탭을 좌우로 오갈 때 GitHub 요청이 쏟아지지 않도록, 이 시간 안에 다시 들어오면 새로 점검하지 않는다
const REFRESH_GAP_MS = 30_000;

/** 점검 탭: 계정의 저장소마다 버전·열린 PR·최신 PR과 이상 항목(CI·의존성·릴리스·오래된 PR)을 등급별로 보여 주고, 항목마다 이슈를 바로 등록한다 */
export function RepoHealthPanel({ issues, onOpenIssue, active = true }: RepoHealthPanelProps) {
  // undefined=처음 읽는 중, null=실패
  const [data, setData] = useState<RepoHealth | null | undefined>(undefined);
  const [refreshing, setRefreshing] = useState(false);
  // 이슈를 등록 중인 항목 (저장소|항목 이름)과 결과 안내
  const [creating, setCreating] = useState<string | null>(null);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  // 이 화면에서 방금 등록한 이슈 (저장소|항목 → 번호). 이슈 목록이 새로 읽히기 전에도 버튼을 '등록됨'으로 바꿔 두 번 누르지 못하게 한다
  const [registered, setRegistered] = useState<Record<string, number>>({});

  // 같은 항목이 최근에 처리돼 닫힌 점검 이슈 (서버 자동 점검도 이 시간 안에는 다시 등록하지 않는다. 비서와 같은 판단)
  const handledIssue = (repo: string, text: string) => {
    const found = findingIssue(issues, repo, text, Date.now());
    return found?.state === 'handled' ? found.issue : undefined;
  };

  // 같은 저장소에 같은 점검 항목 표식을 가진 열린 이슈 (이 화면에서 방금 등록한 것 포함)
  const existingIssue = (repo: string, text: string): { repo: string; id: number } | undefined => {
    const local = registered[`${repo}|${findingKey(text)}`];
    if (local) return { repo, id: local };
    const found = findingIssue(issues, repo, text, Date.now());
    return found?.state === 'open' ? found.issue : undefined;
  };

  // 점검 항목으로 이슈를 만든다. 등록하면 바로 개발부터 에이전트가 이어서 처리한다
  const createIssue = async (repo: string, level: HealthLevel, text: string) => {
    const key = `${repo}|${findingKey(text)}`;
    setCreating(key);
    setMessage(null);
    try {
      const body = [
        findingMarker(text),
        `점검 탭에서 발견한 **${level}** 항목입니다.`,
        '',
        `- 저장소: \`${repo}\``,
        `- 항목: ${text}`,
        `- 점검 시각: ${data ? new Date(data.checked_at).toLocaleString('ko-KR') : '-'}`,
        '',
        '원인을 확인해 고쳐 주세요. 저장소 설정(예: Dependabot 경고 켜기)처럼 코드로 고칠 수 없는 항목이면 이유와 대표가 할 일을 코멘트로 남겨 주세요.'
      ].join('\n');
      const created = await api.createIssue(repo, `[점검] ${text}`.slice(0, 120), body, LEVEL_PRIORITY[level]);
      setRegistered(prev => ({ ...prev, [key]: created.number }));
      setMessage({
        type: 'success',
        text: created.existing
          ? `이미 열려 있는 ${issueRef(repo, created.number)}이(가) 있어 새로 만들지 않았습니다.`
          : `${issueRef(repo, created.number)}을(를) 등록했습니다. 바로 개발을 시작합니다.`
      });
      // 현황 탭의 보드가 새 이슈를 바로 읽도록 알린다
      window.dispatchEvent(new Event('issues-changed'));
    } catch (error) {
      console.error('점검 이슈 등록 실패:', error);
      setMessage({ type: 'error', text: '이슈를 등록하지 못했습니다. 다시 시도해 주세요.' });
    } finally {
      setCreating(null);
    }
  };

  const load = useCallback(async (refresh: boolean) => {
    try {
      return await api.getRepoHealth(refresh);
    } catch (error) {
      console.error('저장소 점검 실패:', error);
      return null;
    }
  }, []);

  // 마지막으로 새로 점검을 요청한 시각 (렌더와 상관없는 값이라 ref로 둔다)
  const lastRefresh = useRef(0);

  // 점검 탭에 들어올 때마다(탭 클릭·스와이프·#inspect) 서버 캐시(5분)를 무시하고 지금 상태로 점검한다
  useEffect(() => {
    if (!active || Date.now() - lastRefresh.current < REFRESH_GAP_MS) return;
    lastRefresh.current = Date.now();
    setRefreshing(true);
    // 점검 도중 탭을 떠나도 결과는 반영한다 (취소하면 "점검 중"이 남는다)
    void load(true).then(result => {
      // 처음이 아니면 실패해도 이전 결과를 남긴다
      setData(prev => result ?? (prev === undefined ? null : prev));
      setRefreshing(false);
    });
  }, [active, load]);

  // 서버 캐시(5분)를 무시하고 지금 상태로 다시 점검한다
  const refresh = async () => {
    setRefreshing(true);
    const result = await load(true);
    if (result) setData(result);
    setRefreshing(false);
  };

  if (data === undefined) {
    return <p role="status" className="text-center text-crt-dim animate-pulse py-12">저장소를 점검하는 중...</p>;
  }
  if (data === null) {
    return (
      <p role="alert" className="text-center text-crt-dim py-12">
        점검 결과를 불러오지 못했습니다. 서버가 켜져 있는지 확인해 주세요.
      </p>
    );
  }

  // 등급별 항목 수: 저장소 등급(가장 무거운 항목)만 세면 같은 저장소의 경고·주의가 요약에서 빠진다. 정상은 이상 없는 저장소 수
  const findings = data.repos.flatMap(r => r.findings);
  const counts = HEALTH_LEVELS.map(level => [
    level,
    level === '정상' ? data.repos.filter(r => r.findings.length === 0).length : findings.filter(f => f.level === level).length,
  ] as const);

  return (
    <section aria-labelledby="repo-health-title" className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 id="repo-health-title" className="text-lg font-semibold">저장소 점검</h2>
          <p className="text-xs text-crt-dim mt-1">
            마지막 점검 {new Date(data.checked_at).toLocaleString('ko-KR')} · 저장소 {data.repos.length}개
          </p>
        </div>
        <button
          type="button"
          onClick={() => void refresh()}
          disabled={refreshing}
          className="min-h-[44px] px-4 border-2 border-crt-line bg-crt-fg/20 hover:bg-crt-fg/30 disabled:opacity-50"
        >
          {refreshing ? '점검 중...' : '다시 점검'}
        </button>
      </div>

      {message && (
        <p role={message.type === 'error' ? 'alert' : 'status'} className="px-3 py-2 border-2 border-crt-line text-sm">
          {message.text}
        </p>
      )}

      {/* 등급별 항목 수 요약 (정상은 이상 없는 저장소 수) */}
      <ul className="grid grid-cols-2 sm:grid-cols-4 gap-4" aria-label="등급별 항목 수">
        {counts.map(([level, n]) => (
          <li key={level} className={`flex flex-col items-center justify-center border-2 p-3 text-center ${LEVEL_CLASS[level]}`}>
            <span className="block text-sm">{level}</span>
            <span className="block text-2xl">{n === 0 ? '-' : n}</span>
          </li>
        ))}
      </ul>

      {data.repos.length === 0 && <p className="text-center text-crt-dim py-8">점검할 저장소가 없습니다</p>}

      <ul className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {data.repos.map(r => (
          <li key={r.repo} id={repoAnchor(r.repo)} tabIndex={-1} className="border-2 border-crt-line p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-base font-semibold">
                <a href={r.url} target="_blank" rel="noreferrer" className="underline">
                  {displayRepo(r.repo)}
                </a>
              </h3>
              <span className={`shrink-0 inline-flex items-center border-2 px-2 py-0.5 text-sm ${LEVEL_CLASS[r.level]}`}>{r.level}</span>
            </div>

            {/* minmax(0,1fr): 긴 PR 제목이 열을 늘려 카드 밖으로 넘치지 않고 말줄임되게 한다 */}
            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 text-sm">
              <dt className="text-crt-dim">현재 버전</dt>
              <dd>{r.version ? `v${r.version}` : '없음'}</dd>
              <dt className="text-crt-dim">CI</dt>
              <dd>{CI_STATE[r.ci ?? ''] ?? '알 수 없음'}</dd>
              <dt className="text-crt-dim">열린 PR</dt>
              <dd>{r.open_pull_count === 0 ? '없음' : `${r.open_pull_count}개`}</dd>
              <dt className="text-crt-dim">최신 PR</dt>
              {/* 번호·상태 옆 같은 줄에 제목을 두고, 길면 제목만 말줄임한다 (다음 줄로 떨어지지 않게) */}
              <dd className="min-w-0 flex gap-1">
                {r.latest_pull ? (
                  <>
                    <a href={r.latest_pull.url} target="_blank" rel="noreferrer" className="shrink-0 underline">
                      #{r.latest_pull.number}
                    </a>
                    <span className="shrink-0 text-crt-dim">({PR_STATE[r.latest_pull.state] ?? r.latest_pull.state})</span>
                    <span className="min-w-0 truncate" title={r.latest_pull.title}>{r.latest_pull.title}</span>
                  </>
                ) : (
                  '없음'
                )}
              </dd>
            </dl>

            {/* 이상이 없으면 등급 배지(정상)로 충분해 따로 문구를 두지 않는다 (2026-12-17 대표 결정) */}
            {r.findings.length === 0 ? null : (
              <ul className="space-y-1 text-sm" aria-label={`${displayRepo(r.repo)} 점검 결과`}>
                {r.findings.map(f => {
                  const existing = existingIssue(r.repo, f.text);
                  const handled = existing ? undefined : handledIssue(r.repo, f.text);
                  const busy = creating === `${r.repo}|${findingKey(f.text)}`;
                  return (
                    <li key={f.text} className="flex items-center justify-between gap-3">
                      <span>
                        <span className={`font-semibold mr-1 ${LEVEL_CLASS[f.level].split(' ')[0]}`}>[{f.level}]</span>
                        {f.text}
                      </span>
                      {existing ? (
                        // 이미 열린 이슈가 있으면 다시 만들지 않고 그 카드로 이동한다
                        <button
                          type="button"
                          onClick={() => onOpenIssue(existing.repo, existing.id)}
                          className="shrink-0 inline-flex items-center min-h-[32px] px-2 text-xs border border-crt-line text-crt-dim hover:text-crt-fg"
                          aria-label={`${f.text}: 등록된 이슈 ${issueRef(existing.repo, existing.id)}로 이동`}
                        >
                          등록됨 {issueRef(existing.repo, existing.id)}
                        </button>
                      ) : handled ? (
                        // 자동으로 처리돼 닫힌 지 얼마 안 된 항목: 다시 등록하지 않고 처리 내용을 볼 수 있게 한다 (닫힌 카드는 접혀 있어 GitHub로 연다)
                        <a
                          href={`https://github.com/${handled.repo}/issues/${handled.id}`}
                          target="_blank"
                          rel="noreferrer"
                          className="shrink-0 inline-flex items-center min-h-[32px] px-2 text-xs border border-crt-line text-crt-dim hover:text-crt-fg"
                          aria-label={`${f.text}: 처리된 이슈 ${issueRef(handled.repo, handled.id)} 보기 (다음 점검에서 다시 확인)`}
                        >
                          처리됨 {issueRef(handled.repo, handled.id)}
                        </a>
                      ) : (
                        <button
                          type="button"
                          onClick={() => void createIssue(r.repo, f.level, f.text)}
                          disabled={creating !== null}
                          className="shrink-0 inline-flex items-center min-h-[32px] px-2 text-xs border border-crt-line bg-crt-fg/20 hover:bg-crt-fg/30 disabled:opacity-50"
                          aria-label={`${f.text}: 이슈 등록`}
                        >
                          {busy ? '등록 중...' : '이슈 등록'}
                        </button>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
