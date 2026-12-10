import { useState } from 'react'
import './KanbanBoard.css'

interface Issue {
  id: number
  title: string
  stage: 'planning' | 'design' | 'frontend' | 'backend' | 'qa' | 'deploy'
}

const stages: Array<{ id: Issue['stage']; label: string }> = [
  { id: 'planning', label: '기획' },
  { id: 'design', label: '디자인' },
  { id: 'frontend', label: '프론트엔드' },
  { id: 'backend', label: '백엔드' },
  { id: 'qa', label: 'QA' },
  { id: 'deploy', label: '배포' },
]

export function KanbanBoard() {
  const [issues, setIssues] = useState<Issue[]>([])

  return (
    <div className="kanban-board">
      <div className="board-header">
        <h1>ihatediv 작업 현황판</h1>
        <div className="filter-bar">
          <button className="filter-btn active">전체</button>
          {stages.map((stage) => (
            <button key={stage.id} className="filter-btn">
              {stage.label}
            </button>
          ))}
        </div>
      </div>

      <div className="board-columns">
        {stages.map((stage) => (
          <div key={stage.id} className="column">
            <div className="column-header">
              <h3>{stage.label}</h3>
              <span className="count">{issues.filter((i) => i.stage === stage.id).length}</span>
            </div>
            <div className="column-content">
              {issues
                .filter((issue) => issue.stage === stage.id)
                .map((issue) => (
                  <div key={issue.id} className="issue-card">
                    <h4>#{issue.id}</h4>
                    <p>{issue.title}</p>
                  </div>
                ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}