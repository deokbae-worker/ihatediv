import { useState, useEffect, useCallback } from 'react';
import { StageBoard } from './components/StageBoard';
import { IssueModal } from './components/IssueModal';
import { ErrorBoundary } from './components/error/ErrorBoundary';
import { ConnectionStatus } from './components/ConnectionStatus';
import { AgentSummary } from './components/AgentSummary';
import { ApprovalPanel } from './components/ApprovalPanel';
import { api, type ApiIssue } from './services/api';
import { useWebSocket } from './hooks/useWebSocket';
import { applyWsMessage } from './services/wsMessages';

function App() {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [issues, setIssues] = useState<ApiIssue[]>([]);

  // WebSocket 연결은 앱 전체에서 여기 한 곳에서만 만든다 (탭당 1개)
  const ws = useWebSocket();

  // 이슈 데이터를 가져온다 (실패하면 null)
  const fetchIssues = useCallback(async () => {
    try {
      return await api.getIssues();
    } catch (error) {
      console.error('이슈 로딩 실패:', error);
      return null;
    }
  }, []);

  // 마운트 시 초기 로드, 이후에는 WebSocket 메시지 또는 이슈 변경 이벤트 수신 시 재로딩
  useEffect(() => {
    let cancelled = false;
    const refresh = async () => {
      const data = await fetchIssues();
      if (!cancelled && data) setIssues(data);
    };
    void refresh();

    // 짧은 시간에 메시지가 몰려도 재조회는 한 번만 한다 (GitHub API 호출 절약)
    let timer: ReturnType<typeof setTimeout> | null = null;
    const scheduleReload = () => {
      if (timer) clearTimeout(timer);
      timer = setTimeout(refresh, 300);
    };

    // 알림에 담긴 변경은 먼저 화면에 바로 적용하고, 뒤에서 전체 목록을 다시 읽어 맞춘다
    const onWsMessage = (event: Event) => {
      if (event instanceof CustomEvent) setIssues(prev => applyWsMessage(prev, event.detail));
      scheduleReload();
    };

    window.addEventListener('ws-message', onWsMessage);
    window.addEventListener('issues-changed', scheduleReload);

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
      window.removeEventListener('ws-message', onWsMessage);
      window.removeEventListener('issues-changed', scheduleReload);
    };
  }, [fetchIssues]);

  return (
    <ErrorBoundary>
      <div className="flex flex-col min-h-screen bg-crt-bg text-crt-fg font-pixel">
        {/* 헤더: 로고(좌) - 연결 상태(우) */}
        <header className="flex items-center justify-between gap-4 px-4 py-3 border-b-2 border-crt-line sm:px-6 lg:px-8">
          <div className="flex items-center gap-2">
            <span className="font-teko text-3xl font-bold tracking-wide glow">ihatediv</span>
          </div>
          <ConnectionStatus variant="inline" {...ws} />
        </header>

        {/* 현황판: 에이전트별 이슈 요약 */}
        <AgentSummary issues={issues} />

        {/* 배포 승인 대기 (대기 건이 있을 때만 표시) */}
        <ApprovalPanel />

        {/* 칸반 보드 */}
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <ErrorBoundary>
            <StageBoard issues={issues} setIssues={setIssues} />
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
