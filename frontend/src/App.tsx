import { useState, useEffect } from 'react';
import { StageBoard } from './components/StageBoard';
import { IssueModal } from './components/IssueModal';
import { ErrorBoundary } from './components/error/ErrorBoundary';
import { ConnectionStatus } from './components/ConnectionStatus';
import { AgentSummary } from './components/AgentSummary';
import { githubService } from './services/github';

function App() {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [issues, setIssues] = useState<any[]>([]);

  // 이슈 데이터 로드
  useEffect(() => {
    async function loadIssues() {
      try {
        const data = await githubService.fetchIssues();
        setIssues(data);
      } catch (error) {
        console.error('이슈 로딩 실패:', error);
      }
    }

    loadIssues();
  }, []);

  return (
    <ErrorBoundary>
      <div className="flex flex-col min-h-screen bg-crt-bg text-crt-fg font-pixel">
        {/* 헤더: 로고(좌) - 연결 상태(우) */}
        <header className="flex items-center justify-between gap-4 px-4 py-3 border-b-2 border-crt-line sm:px-6 lg:px-8">
          <div className="flex items-center gap-2">
            <span className="font-teko text-3xl font-bold tracking-wide glow">ihatediv</span>
          </div>
          <ConnectionStatus variant="inline" />
        </header>

        {/* 현황판: 에이전트별 이슈 요약 */}
        <AgentSummary issues={issues} />

        {/* 칸반 보드 */}
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <ErrorBoundary>
            <StageBoard />
          </ErrorBoundary>
        </main>

        {/* 플로팅 버튼 (우측 하단): 형광 투명색 바탕, safe area 대응 */}
        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="fixed right-4 w-14 h-14 bg-crt-fg/20 border-2 border-crt-line text-crt-fg shadow-lg hover:bg-crt-fg/30 transition-colors z-40 flex items-center justify-center text-2xl font-bold"
          style={{ bottom: 'calc(1rem + env(safe-area-inset-bottom, 0px))' }}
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
