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
    <div className="flex items-center justify-center h-32 text-muted-foreground" role="status">
      로딩 중...
    </div>
  );
}

function App() {
  const [activeTab, setActiveTab] = useState<Tab>('kanban');

  return (
    <ErrorBoundary>
      <div className="flex flex-col h-screen">
        <header className="flex items-center justify-between px-4 py-3 border-b bg-card sm:px-6 lg:px-8">
          <h1 className="text-xl font-semibold">ihatediv</h1>
          <nav className="flex gap-2">
            <button
              type="button"
              className={`px-4 py-2 text-sm rounded-md border transition-colors ${activeTab === 'kanban' ? 'bg-primary text-primary-foreground border-primary' : 'border-border hover:bg-accent'}`}
              onClick={() => setActiveTab('kanban')}
            >
              작업보드
            </button>
            <button
              type="button"
              className={`px-4 py-2 text-sm rounded-md border transition-colors ${activeTab === 'flow' ? 'bg-primary text-primary-foreground border-primary' : 'border-border hover:bg-accent'}`}
              onClick={() => setActiveTab('flow')}
            >
              흐름도
            </button>
            <button
              type="button"
              className={`px-4 py-2 text-sm rounded-md border transition-colors ${activeTab === 'performance' ? 'bg-primary text-primary-foreground border-primary' : 'border-border hover:bg-accent'}`}
              onClick={() => setActiveTab('performance')}
            >
              성과 지표
            </button>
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
