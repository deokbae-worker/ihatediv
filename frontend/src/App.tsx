import { useState, lazy, Suspense } from 'react';
import { ThemeToggle } from './components/ThemeToggle';
import { ErrorBoundary } from './components/error/ErrorBoundary';

const KanbanBoard = lazy(() =>
  import('./components/KanbanBoard').then((m) => ({ default: m.KanbanBoard }))
);
const FlowDiagram = lazy(() =>
  import('./components/FlowDiagram').then((m) => ({ default: m.FlowDiagram }))
);
const PerformanceReview = lazy(() =>
  import('./components/PerformanceReview').then((m) => ({ default: m.PerformanceReview }))
);

type Tab = 'kanban' | 'flow' | 'performance';

function LoadingFallback() {
  return (
    <div className="flex items-center justify-center h-32 text-crt-dim" role="status">
      로딩 중...
    </div>
  );
}

function App() {
  const [activeTab, setActiveTab] = useState<Tab>('kanban');

  return (
    <ErrorBoundary>
      <div className="flex flex-col min-h-screen bg-crt-bg text-crt-fg font-pixel">
        <header className="flex items-center justify-between px-4 py-3 border-b-2 border-crt-line sm:px-6 lg:px-8">
          <h1 className="text-big font-semibold glow">ihatediv</h1>
          <nav className="flex gap-2" role="tablist">
            {(['kanban', 'flow', 'performance'] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                role="tab"
                aria-selected={activeTab === tab}
                className={`menu-link ${activeTab === tab ? 'inverse' : ''}`}
                onClick={() => setActiveTab(tab)}
              >
                {tab === 'kanban' ? '작업보드' : tab === 'flow' ? '흐름도' : '성과 지표'}
              </button>
            ))}
          </nav>
        </header>
        <main className="flex-1 overflow-auto px-4 py-6 sm:px-6 lg:px-8">
          <ErrorBoundary>
            <Suspense fallback={<LoadingFallback />}>
              {activeTab === 'kanban' && <KanbanBoard />}
              {activeTab === 'flow' && <FlowDiagram />}
              {activeTab === 'performance' && <PerformanceReview />}
            </Suspense>
          </ErrorBoundary>
        </main>
        <ThemeToggle />
      </div>
    </ErrorBoundary>
  );
}

export default App;
