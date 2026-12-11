import { useState, lazy, Suspense } from 'react';
import { ThemeToggle } from './components/ThemeToggle';
import { ErrorBoundary } from './components/error/ErrorBoundary';
import './styles/global.css';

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
    <div className="loading-fallback" role="status">
      로딩 중...
    </div>
  );
}

function App() {
  const [activeTab, setActiveTab] = useState<Tab>('kanban');

  return (
    <ErrorBoundary>
      <div className="app">
        <header className="app-header">
          <h1>ihatediv</h1>
          <nav className="tab-nav">
            <button
              type="button"
              className={`tab-btn ${activeTab === 'kanban' ? 'active' : ''}`}
              onClick={() => setActiveTab('kanban')}
            >
              작업보드
            </button>
            <button
              type="button"
              className={`tab-btn ${activeTab === 'flow' ? 'active' : ''}`}
              onClick={() => setActiveTab('flow')}
            >
              흐름도
            </button>
            <button
              type="button"
              className={`tab-btn ${activeTab === 'performance' ? 'active' : ''}`}
              onClick={() => setActiveTab('performance')}
            >
              성과 지표
            </button>
          </nav>
        </header>
        <main className="app-content">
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
