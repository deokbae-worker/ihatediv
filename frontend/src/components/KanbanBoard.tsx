import { useState, useEffect } from 'react'
import './KanbanBoard.css'

interface Issue {
  id: number
  title: string
  stage: 'planning' | 'design' | 'development' | 'qa' | 'deploy'
  labels: string[]
}

const stages: Array<{ id: Issue['stage']; label: string }> = [
  { id: 'planning', label: '기획' },
  { id: 'design', label: '디자인' },
  { id: 'development', label: '개발' },
  { id: 'qa', label: 'QA' },
  { id: 'deploy', label: '배포' },
]

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

export function KanbanBoard() {
  const [issues, setIssues] = useState<Issue[]>([])
  const [selectedStage, setSelectedStage] = useState<string>('all')

  // 에이전트 서버에서 이슈 가져오기
  const fetchIssues = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/issues`)
      if (response.ok) {
        const data = await response.json()
        setIssues(data.issues || [])
      } else {
        // API가 없으면 데모 데이터 사용
        const demoIssues: Issue[] = [
          { id: 1, title: '로그인 화면 개편', stage: 'planning', labels: ['stage/planning'] },
          { id: 2, title: '대시보드 구현', stage: 'development', labels: ['stage/development'] },
          { id: 3, title: 'API 엔드포인트 추가', stage: 'development', labels: ['stage/development'] },
        ]
        setIssues(demoIssues)
      }
    } catch (error) {
      console.error('이슈를 가져오는 중 오류 발생:', error)
      // API 연결 실패 시 데모 데이터 사용
      const demoIssues: Issue[] = [
        { id: 1, title: '로그인 화면 개편', stage: 'planning', labels: ['stage/planning'] },
        { id: 2, title: '대시보드 구현', stage: 'development', labels: ['stage/development'] },
        { id: 3, title: 'API 엔드포인트 추가', stage: 'development', labels: ['stage/development'] },
      ]
      setIssues(demoIssues)
    }
  }

  // 컴포넌트 마운트 시 이슈 가져오기
  useEffect(() => {
    fetchIssues()
    
    // WebSocket 연결 (실시간 업데이트)
    let ws: WebSocket | null = null
    
    try {
      const wsUrl = API_BASE.replace('http://', 'ws://').replace('https://', 'wss://') + '/ws'
      ws = new WebSocket(wsUrl)
      
      ws.onmessage = (event) => {
        try {
          const update = JSON.parse(event.data)
          // 이슈 상태 업데이트
          setIssues((prev) => 
            prev.map((issue) => 
              issue.id === update.issue_id 
                ? { ...issue, stage: update.stage }
                : issue
            )
          )
        } catch (e) {
          console.error('WebSocket 메시지 파싱 오류:', e)
        }
      }
      
      ws.onerror = (error) => {
        console.error('WebSocket 오류:', error)
      }
    } catch (e) {
      console.error('WebSocket 연결 실패:', e)
    }
    
    return () => {
      if (ws) {
        ws.close()
      }
    }
  }, [])

  // 드래그 앤 드롭 처리
  const handleDragStart = (e: React.DragEvent, issueId: number) => {
    e.dataTransfer.setData('issueId', issueId.toString())
  }

  const handleDrop = async (e: React.DragEvent, newStage: Issue['stage']) => {
    e.preventDefault()
    const issueId = parseInt(e.dataTransfer.getData('issueId'))
    
    // 에이전트 서버에 단계 변경 요청
    try {
      await fetch(`${API_BASE}/api/update-stage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ issue_id: issueId, stage: newStage })
      })
      
      // 로컬 상태 업데이트
      setIssues((prev) =>
        prev.map((issue) =>
          issue.id === issueId
            ? { ...issue, stage: newStage }
            : issue
        )
      )
    } catch (error) {
      console.error('단계 변경 요청 실패:', error)
    }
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