import { useState, useEffect } from 'react'
import './ReportingPath.css'

interface ReportingPath {
  id: string
  title: string
  description: string
}

const reportingPaths: ReportingPath[] = [
  { id: 'team-lead', title: '팀장 → 콘텐츠 운영팀', description: '전략 총괄 및 최종 결정' },
  { id: 'content-team', title: '콘텐츠 운영팀 → 성장전략실', description: '실행 및 보고' },
  { id: 'growth-strategy', title: '성장전략실 → 실장', description: '방향 설정 및 조정' },
]

export function ReportingPath() {
  const [selectedPath, setSelectedPath] = useState<string>('team-lead')

  return (
    <div className="reporting-path">
      <h2>보고 경로</h2>
      <div className="path-selector">
        {reportingPaths.map((path) => (
          <button
            key={path.id}
            className={`path-btn ${selectedPath === path.id ? 'active' : ''}`}
            onClick={() => setSelectedPath(path.id)}
          >
            {path.title}
          </button>
        ))}
      </div>
      
      <div className="path-display">
        <h3>{reportingPaths.find((p) => p.id === selectedPath)?.title}</h3>
        <p>{reportingPaths.find((p) => p.id === selectedPath)?.description}</p>
      </div>
      
      <div className="path-visual">
        <div className="hierarchy">
          <div className="level">
            <div className="node real-person">실장</div>
          </div>
          <div className="arrow">↓</div>
          <div className="level">
            <div className="node team-lead">팀장</div>
          </div>
          <div className="arrow">↓</div>
          <div className="level">
            <div className="node members">团队成员</div>
          </div>
        </div>
      </div>
    </div>
  )
}