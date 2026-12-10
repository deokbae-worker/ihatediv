import { useState, useEffect } from 'react'
import './KanbanBoard.css'

interface Issue {
  id: number
  title: string
  stage: 'planning' | 'design' | 'frontend' | 'backend' | 'qa' | 'deploy'
  labels: string[]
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
  const [selectedStage, setSelectedStage] = useState<string>('all')
  const [loading, setLoading] = useState(false)

  // GitHub API에서 이슈 가져오기 (실제로는 에이전트 서버를 통해)
  const fetchIssues = async () => {
    setLoading(true)
    try {
      // TODO: 실제 GitHub API 또는 에이전트 서버에서 이슈 가져오기
      // const response = await fetch('/api/issues')
      // const data = await response.json()
      
      // 데모용 더미 데이터
      const demoIssues: Issue[] = [
        { id: 1, title: '로그인 화면 개편', stage: 'planning', labels: ['stage/planning'] },
        { id: 2, title: '대시보드 구현', stage: 'frontend', labels: ['stage/frontend'] },
        { id: 3, title: 'API 엔드포인트 추가', stage: 'backend', labels: ['stage/backend'] },
      ]
      
      setIssues(demoIssues)
    } catch (error) {
      console.error('이슈를 가져오는 중 오류 발생:', error)
    } finally {
      setLoading(false)
    }
  }

  // 컴포넌트 마운트 시 이슈 가져오기
  useEffect(() => {
    fetchIssues()
    
    // WebSocket 연결 (실시간 업데이트)
    // TODO: 실제 WebSocket 서버에 연결
    const ws = new WebSocket('ws://localhost:8000/ws')
    
    ws.onmessage = (event) => {
      const update = JSON.parse(event.data)
      // 이슈 상태 업데이트
      setIssues((prev) => 
        prev.map((issue) => 
          issue.id === update.issue_id 
            ? { ...issue, stage: update.stage }
            : issue
        )
      )
    }
    
    return () => {
      ws.close()
    }
  }, [])

  // 드래그 앤 드롭 처리
  const handleDragStart = (e: React.DragEvent, issueId: number) => {
    e.dataTransfer.setData('issueId', issueId.toString())
  }

  const handleDrop = (e: React.DragEvent, newStage: Issue['stage']) => {
    e.preventDefault()
    const issueId = parseInt(e.dataTransfer.getData('issueId'))
    
    // 이슈 단계 변경 (실제로는 GitHub API를 통해 라벨 변경)
    setIssues((prev) =>
      prev.map((issue) =>
        issue.id === issueId
          ? { ...issue, stage: newStage }
          : issue
      )
    )
    
    // TODO: 에이전트 서버에 단계 변경 요청
    // fetch('/api/update-stage', {
    //   method: 'POST',
    //   headers: { 'Content-Type': 'application/json' },
    //   body: JSON.stringify({ issue_id: issueId, stage: newStage })
    // })
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
  }

  // 필터링된 이슈
  const filteredIssues = selectedStage === 'all' 
    ? issues 
    : issues.filter((issue) => issue.stage === selectedStage)

  return (
    <div className="kanban-board">
      <div className="board-header">
        <h1>ihatediv 작업 현황판</h1>
        <div className="filter-bar">
          <button 
            className={`filter-btn ${selectedStage === 'all' ? 'active' : ''}`}
            onClick={() => setSelectedStage('all')}
          >
            전체
          </button>
          {stages.map((stage) => (
            <button 
              key={stage.id} 
              className={`filter-btn ${selectedStage === stage.id ? 'active' : ''}`}
              onClick={() => setSelectedStage(stage.id)}
            >
              {stage.label}
            </button>
          ))}
        </div>
      </div>

      <div className="board-columns">
        {stages.map((stage) => (
          <div 
            key={stage.id} 
            className="column"
            onDragOver={handleDragOver}
            onDrop={(e) => handleDrop(e, stage.id)}
          >
            <div className="column-header">
              <h3>{stage.label}</h3>
              <span className="count">{filteredIssues.filter((i) => i.stage === stage.id).length}</span>
            </div>
            <div className="column-content">
              {filteredIssues
                .filter((issue) => issue.stage === stage.id)
                .map((issue) => (
                  <div 
                    key={issue.id} 
                    className="issue-card"
                    draggable
                    onDragStart={(e) => handleDragStart(e, issue.id)}
                  >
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