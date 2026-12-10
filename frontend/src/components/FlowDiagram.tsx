import { useState } from 'react'
import './FlowDiagram.css'

interface FlowLine {
  id: string
  type: 'dotted' | 'solid-dashed' | 'solid-bold' | 'solid-faded'
  label: string
}

const flowLines: FlowLine[] = [
  { id: 'dotted', type: 'dotted', label: '정해진 흐름 (구조, 기록 아님)' },
  { id: 'solid-dashed', type: 'solid-dashed', label: '실선+움직이는 점: 실제 전달 기록' },
  { id: 'solid-bold', type: 'solid-bold', label: '진한 실선: 1시간 내 전달' },
  { id: 'solid-faded', type: 'solid-faded', label: '흐린 실선: 1~24시간' },
]

export function FlowDiagram() {
  const [selectedLine, setSelectedLine] = useState<string>('dotted')

  return (
    <div className="flow-diagram">
      <h2>선(線) 기반 흐름도</h2>
      
      <div className="line-styles">
        {flowLines.map((line) => (
          <div
            key={line.id}
            className={`line-option ${selectedLine === line.id ? 'selected' : ''}`}
            onClick={() => setSelectedLine(line.id)}
          >
            <div className={`line-preview ${line.type}`}></div>
            <span>{line.label}</span>
          </div>
        ))}
      </div>

      <div className="diagram-container">
        <div className="diagram-header">
          <h3>전달 흐름 {selectedLine}</h3>
          <p>상태를 선택하고 카드를 드래그하여 흐름을 확인하세요.</p>
        </div>

        <div className="diagram-canvas">
          {/* 단계별 노드 (예: 기획, 디자인, 프론트, 백엔드, QA, 배포) */}
          <div className="flow-nodes">
            <div className="node-stage">기획</div>
            <div className="arrow">→</div>
            <div className="node-stage">디자인</div>
            <div className="arrow">→</div>
            <div className="node-stage">프론트</div>
            <div className="arrow">→</div>
            <div className="node-stage">백엔드</div>
            <div className="arrow">→</div>
            <div className="node-stage">QA</div>
            <div className="arrow">→</div>
            <div className="node-stage">배포</div>
          </div>

          {/* 선 스타일에 따른 시각적 표현 */}
          <div className={`flow-lines ${selectedLine}`}>
            {selectedLine === 'dotted' && (
              <div className="line dotted"></div>
            )}
            {selectedLine === 'solid-dashed' && (
              <div className="line solid-dashed">
                <div className="moving-dot"></div>
              </div>
            )}
            {selectedLine === 'solid-bold' && (
              <div className="line solid-bold"></div>
            )}
            {selectedLine === 'solid-faded' && (
              <div className="line solid-faded"></div>
            )}
          </div>
        </div>
      </div>

      <div className="flow-info">
        <div className="info-card">
          <h4>📊 전달 시간</h4>
          <p>선택된 흐름의 평균 전달 시간을 표시합니다.</p>
        </div>
        <div className="info-card">
          <h4>🔢 작업 수</h4>
          <p>현재 흐름에 있는 작업의数を 표시합니다.</p>
        </div>
        <div className="info-card">
          <h4>⏱️ 체류 시간</h4>
          <p>각 단계에서 얼마나 걸렸는지平均 시간을 표시합니다.</p>
        </div>
      </div>
    </div>
  )
}