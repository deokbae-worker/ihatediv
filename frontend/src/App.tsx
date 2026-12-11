import { useState } from 'react';
import { KanbanBoard } from './components/KanbanBoard';
import { FlowDiagram } from './components/FlowDiagram';
import { PerformanceReview } from './components/PerformanceReview';
import { ThemeToggle } from './components/ThemeToggle';
import './styles/global.css';

type Tab = 'kanban' | 'flow' | 'performance';

function App() {
  const [activeTab, setActiveTab] = useState<Tab>('kanban');

  return (
    <div className="app">
      <header className="app-header">
        <h1>ihatediv</h1>
        <nav className="tab-nav">
          <button
            className={`tab-btn ${activeTab === 'kanban' ? 'active' : ''}`}
            onClick={() => setActiveTab('kanban')}
          >
            작업보드
          </button>
          <button
            className={`tab-btn ${activeTab === 'flow' ? 'active' : ''}`}
            onClick={() => setActiveTab('flow')}
          >
            흐름도
          </button>
          <button
            className={`tab-btn ${activeTab === 'performance' ? 'active' : ''}`}
            onClick={() => setActiveTab('performance')}
          >
            성과 지표
          </button>
        </nav>
      </header>
      <main className="app-content">
        {activeTab === 'kanban' && <KanbanBoard />}
        {activeTab === 'flow' && <FlowDiagram />}
        {activeTab === 'performance' && <PerformanceReview />}
      </main>
      <ThemeToggle />
    </div>
  );
}

export default App;
