import { useCallback, useEffect, useState } from 'react';
import { api, HEALTH_LEVELS, type HealthLevel, type RepoHealth } from '../services/api';
import { displayRepo, repoAnchor } from '../services/format';

// 등급 색: 심각 빨강, 경고 주황, 주의 노랑, 정상 기본 초록 (어두운 바탕에서 대비 4.5:1 이상인 400 단계)
const LEVEL_CLASS: Record<HealthLevel, string> = {
  심각: 'text-red-400 border-red-400',
  경고: 'text-orange-400 border-orange-400',
  주의: 'text-yellow-400 border-yellow-400',
  정상: 'text-crt-fg border-crt-line'
};

const PR_STATE: Record<string, string> = { open: '진행 중', closed: '닫힘', merged: '병합됨' };
const CI_STATE: Record<string, string> = { success: '통과', failure: '실패', pending: '진행 중', none: '없음' };

/** 점검 탭: 계정의 저장소마다 버전·열린 PR·최신 PR과 이상 항목(CI·의존성·릴리스·오래된 PR)을 등급별로 보여 준다 */
export function RepoHealthPanel() {
  // undefined=처음 읽는 중, null=실패
  const [data, setData] = useState<RepoHealth | null | undefined>(undefined);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async (refresh: boolean) => {
    try {
      return await api.getRepoHealth(refresh);
    } catch (error) {
      console.error('저장소 점검 실패:', error);
      return null;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    void load(false).then(result => !cancelled && setData(result));
    return () => {
      cancelled = true;
    };
  }, [load]);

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

  const counts = HEALTH_LEVELS.map(level => [level, data.repos.filter(r => r.level === level).length] as const);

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

      {/* 등급별 저장소 수 요약 */}
      <ul className="grid grid-cols-2 sm:grid-cols-4 gap-4" aria-label="등급별 저장소 수">
        {counts.map(([level, n]) => (
          <li key={level} className={`border-2 p-3 text-center ${LEVEL_CLASS[level]}`}>
            <span className="block text-sm">{level}</span>
            <span className="block text-2xl">{n === 0 ? '-' : n}</span>
          </li>
        ))}
      </ul>

      {data.repos.length === 0 && <p className="text-center text-crt-dim py-8">점검할 저장소가 없습니다</p>}

      <ul className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {data.repos.map(r => (
          <li key={r.repo} id={repoAnchor(r.repo)} tabIndex={-1} className="border-2 border-crt-line p-4 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <h3 className="text-base font-semibold">
                <a href={r.url} target="_blank" rel="noreferrer" className="underline">
                  {displayRepo(r.repo)}
                </a>
              </h3>
              <span className={`shrink-0 border-2 px-2 py-0.5 text-sm ${LEVEL_CLASS[r.level]}`}>{r.level}</span>
            </div>

            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
              <dt className="text-crt-dim">현재 버전</dt>
              <dd>{r.version ? `v${r.version}` : '없음'}</dd>
              <dt className="text-crt-dim">CI</dt>
              <dd>{CI_STATE[r.ci ?? ''] ?? '알 수 없음'}</dd>
              <dt className="text-crt-dim">열린 PR</dt>
              <dd>{r.open_pull_count === 0 ? '없음' : `${r.open_pull_count}개`}</dd>
              <dt className="text-crt-dim">최신 PR</dt>
              <dd className="min-w-0">
                {r.latest_pull ? (
                  <>
                    <a href={r.latest_pull.url} target="_blank" rel="noreferrer" className="underline">
                      #{r.latest_pull.number}
                    </a>{' '}
                    <span className="text-crt-dim">({PR_STATE[r.latest_pull.state] ?? r.latest_pull.state})</span>
                    <span className="block truncate" title={r.latest_pull.title}>{r.latest_pull.title}</span>
                  </>
                ) : (
                  '없음'
                )}
              </dd>
            </dl>

            {r.findings.length === 0 ? (
              <p className="text-sm text-crt-dim">이상 없음</p>
            ) : (
              <ul className="space-y-1 text-sm" aria-label={`${displayRepo(r.repo)} 점검 결과`}>
                {r.findings.map(f => (
                  <li key={f.text}>
                    <span className={`font-semibold mr-1 ${LEVEL_CLASS[f.level].split(' ')[0]}`}>[{f.level}]</span>
                    {f.text}
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
