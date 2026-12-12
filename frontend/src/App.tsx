import { useState, useEffect } from 'react';
import { KanbanBoard } from './components/KanbanBoard';
import { IssueModal } from './components/IssueModal';
import { ErrorBoundary } from './components/error/ErrorBoundary';
import { githubService } from './services/github';

interface SummaryMetrics {
  totalIssues: number;
  completedIssues: number;
  averageCompletionTime: string;
}

function App() {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [metrics, setMetrics] = useState<SummaryMetrics>({
    totalIssues: 0,
    completedIssues: 0,
    averageCompletionTime: '0시간'
  });

  // 현황판 데이터 로드
  useEffect(() => {
    async function loadMetrics() {
      try {
        const issues = await githubService.fetchIssues();
        const stats = await githubService.getIssuesStats(issues);

        setMetrics({
          totalIssues: stats.totalIssues,
          completedIssues: stats.completedIssues,
          averageCompletionTime: stats.averageCompletionTime
        });
      } catch (error) {
        console.error('통계 로딩 실패:', error);
      }
    }

    loadMetrics();
  }, []);

  return (
    <ErrorBoundary>
      <div className="flex flex-col min-h-screen bg-crt-bg text-crt-fg font-pixel">
        {/* 헤더: 로고(좌) - 버전(우) */}
        <header className="flex items-center justify-between gap-4 px-4 py-3 border-b-2 border-crt-line sm:px-6 lg:px-8">
          <div className="flex items-center gap-2">
            <img src="/images/logo.svg" alt="" className="w-7 h-7 shrink-0" />
            <span className="text-big font-semibold glow">ihatediv</span>
          </div>
          <span className="text-crt-dim">v{__APP_VERSION__}</span>
        </header>

        {/* 현황판 (상단 요약) */}
        <section className="px-4 py-6 sm:px-6 lg:px-8" aria-label="현황판">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="border-2 border-crt-line p-4" role="article" aria-label="총 이슈">
              <div className="text-2xl font-bold">{metrics.totalIssues}</div>
              <div className="text-sm text-crt-dim">총 이슈</div>
            </div>

            <div className="border-2 border-crt-line p-4" role="article" aria-label="완료된 이슈">
              <div className="text-2xl font-bold">{metrics.completedIssues}</div>
              <div className="text-sm text-crt-dim">완료된 이슈</div>
            </div>

            <div className="border-2 border-crt-line p-4" role="article" aria-label="완료율">
              <div className="text-2xl font-bold">
                {metrics.totalIssues > 0
                  ? Math.round((metrics.completedIssues / metrics.totalIssues) * 100)
                  : 0}%
              </div>
              <div className="text-sm text-crt-dim">완료율</div>
            </div>

            <div className="border-2 border-crt-line p-4" role="article" aria-label="평균 소요 시간">
              <div className="text-2xl font-bold">{metrics.averageCompletionTime}</div>
              <div className="text-sm text-crt-dim">평균 소요 시간</div>
            </div>
          </div>
        </section>

        {/* 칸반 보드: 현황판과 좌우 간격을 동일하게 유지 */}
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <ErrorBoundary>
            <KanbanBoard />
          </ErrorBoundary>
        </main>

        {/* 플로팅 버튼 (우측 하단): 형광 투명색 바탕 */}
        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="fixed bottom-4 right-4 w-14 h-14 bg-crt-fg/20 border-2 border-crt-line text-crt-fg rounded-full shadow-lg hover:bg-crt-fg/30 transition-colors z-40 flex items-center justify-center text-2xl font-bold"
          aria-label="이슈 등록"
        >
          +
        </button>

        {/* 이슈 등록 모달 */}
        <IssueModal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} />
      </div>
    </ErrorBoundary>
  );
}

export default App;
