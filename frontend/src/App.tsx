import { useState } from 'react';
import { KanbanBoard } from './components/KanbanBoard';
import { FlowDiagram } from './components/FlowDiagram';
import { PerformanceReview } from './components/PerformanceReview';
import { ThemeToggle } from './components/ThemeToggle';
import { ErrorBoundary } from './components/error/ErrorBoundary';
import './styles/global.css';

type Tab = 'kanban' | 'flow' | 'performance';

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
          {activeTab === 'kanban' && (
            <ErrorBoundary>
              <KanbanBoard />
            </ErrorBoundary>
          )}
          {activeTab === 'flow' && (
            <ErrorBoundary>
              <FlowDiagram />
            </ErrorBoundary>
          )}
          {activeTab === 'performance' && (
            <ErrorBoundary>
              <PerformanceReview />
            </ErrorBoundary>
          )}
        </main>
        <ThemeToggle />
      </div>
    </ErrorBoundary>
  );
}

export default App;
