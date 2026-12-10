import { useState, useEffect } from 'react'
import './PerformanceReview.css'

interface PerformanceMetric {
  id: string
  name: string
  value: number
  unit: string
  trend: 'up' | 'down' | 'stable'
}

const defaultMetrics: PerformanceMetric[] = [
  { id: 'task-completion', name: '작업 완료율', value: 85, unit: '%', trend: 'up' },
  { id: 'issue-response', name: '이슈 응답 시간', value: 2, unit: '시간', trend: 'stable' },
  { id: 'deploy-frequency', name: '배포 빈도', value: 3, unit: '회/주', trend: 'up' },
  { id: 'defect-rate', name: '결함률', value: 0.5, unit: '%', trend: 'down' },
]

export function PerformanceReview() {
  const [selectedPeriod, setSelectedPeriod] = useState('week')
  const [metrics, setMetrics] = useState<PerformanceMetric[]>(defaultMetrics)

  useEffect(() => {
    // 성과 지표 데이터 가져오기 (실제로는 API 호출)
    setMetrics(defaultMetrics)
  }, [selectedPeriod])

  return (
    <div className="performance-review">
      <h2>성과 점검</h2>
      
      <div className="period-selector">
        <button
          className={`period-btn ${selectedPeriod === 'week' ? 'active' : ''}`}
          onClick={() => setSelectedPeriod('week')}
        >
          주
        </button>
        <button
          className={`period-btn ${selectedPeriod === 'month' ? 'active' : ''}`}
          onClick={() => setSelectedPeriod('month')}
        >
          월
        </button>
        <button
          className={`period-btn ${selectedPeriod === 'year' ? 'active' : ''}`}
          onClick={() => setSelectedPeriod('year')}
        >
          년
        </button>
      </div>

      <div className="metrics-grid">
        {metrics.map((metric) => (
          <div key={metric.id} className="metric-card">
            <div className="metric-header">
              <span className="metric-name">{metric.name}</span>
              <span className={`metric-trend trend-${metric.trend}`}>
                {metric.trend === 'up' && '↑'}
                {metric.trend === 'down' && '↓'}
                {metric.trend === 'stable' && '→'}
              </span>
            </div>
            <div className="metric-value">
              <span className="value">{metric.value}</span>
              <span className="unit">{metric.unit}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="review-panel">
        <h3> periodic 점검 보고</h3>
        <p>"6시간 성과점검" 주기로 자동으로 보고가 생성됩니다.</p>
      </div>
    </div>
  )
}