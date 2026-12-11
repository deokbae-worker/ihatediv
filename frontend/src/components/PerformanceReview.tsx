import { useState, useEffect } from 'react';

interface PerformanceMetrics {
  totalIssues: number;
  completedIssues: number;
  averageCompletionTime: string; // 예: "2일 3시간 40분"
  stageData: Array<{
    stage: string;
    count: number;
    avgHours: number;
  }>;
}

export function PerformanceReview() {
  const [metrics, setMetrics] = useState<PerformanceMetrics | null>(null);

  // 실제 데이터는 API에서 가져와야 함
  useEffect(() => {
    // 예시 데이터 (실제로는 API 호출)
    setMetrics({
      totalIssues: 25,
      completedIssues: 15,
      averageCompletionTime: "2일 3시간 40분",
      stageData: [
        { stage: 'planning', count: 5, avgHours: 2 },
        { stage: 'design', count: 4, avgHours: 3.5 },
        { stage: 'development', count: 6, avgHours: 7 },
        { stage: 'qa', count: 3, avgHours: 1.5 },
        { stage: 'deploy', count: 2, avgHours: 0.5 }
      ]
    });
  }, []);

  if (!metrics) {
    return (
      <div className="performance-review" role="region" aria-label="성과 지표 로딩 중">
        <p>로딩 중...</p>
      </div>
    );
  }

  const completionRate = metrics.totalIssues > 0
    ? Math.round((metrics.completedIssues / metrics.totalIssues) * 100)
    : 0;

  return (
    <div className="performance-review" role="region" aria-label="성과 지표 대시보드">
      <h2>📊 성과 지표</h2>

      {/* 요약 카드 */}
      <div className="metrics-grid">
        <div className="metric-card" role="article" aria-label="총 이슈">
          <div className="metric-value">{metrics.totalIssues}</div>
          <div className="metric-label">총 이슈</div>
        </div>

        <div className="metric-card" role="article" aria-label="완료된 이슈">
          <div className="metric-value">{metrics.completedIssues}</div>
          <div className="metric-label">완료된 이슈</div>
        </div>

        <div className="metric-card" role="article" aria-label="완료율">
          <div className="metric-value">{completionRate}%</div>
          <div className="metric-label">완료율</div>
        </div>

        <div className="metric-card" role="article" aria-label="평균 소요 시간">
          <div className="metric-value">{metrics.averageCompletionTime}</div>
          <div className="metric-label">평균 소요 시간</div>
        </div>
      </div>

      {/* 단계별 분포 */}
      <section className="stage-section" aria-labelledby="stage-distribution">
        <h3 id="stage-distribution">단계별 분포</h3>
        <div className="stage-chart" role="img" aria-label={`단계별 이슈 분포: ${metrics.stageData.map(s => `${s.stage} ${s.count}`).join(', ')}`}>
          {metrics.stageData.map((stage, index) => (
            <div key={stage.stage} className="stage-row">
              <span className="stage-name">{stage.stage}</span>
              <div className="stage-bar">
                <div
                  className="stage-fill"
                  style={{
                    width: `${(stage.count / Math.max(...metrics.stageData.map(s => s.count))) * 100}%`,
                    transitionDelay: `${index * 0.1}s`
                  }}
                />
              </div>
              <span className="stage-count">{stage.count}개</span>
            </div>
          ))}
        </div>
      </section>

      {/* 평균 소요 시간 */}
      <section className="stage-section" aria-labelledby="avg-time">
        <h3 id="avg-time">단계별 평균 소요 시간</h3>
        <div className="time-list">
          {metrics.stageData.map((stage) => (
            <div key={stage.stage} className="time-item">
              <span>{stage.stage}</span>
              <span>{stage.avgHours}h</span>
            </div>
          ))}
        </div>
      </section>

      {/* 접근성 대체 텍스트 */}
      <div className="a11y-content" style={{ position: 'absolute', left: '-9999px' }}>
        성과 지표 요약: 총 이슈 {metrics.totalIssues}개 중 {metrics.completedIssues}개 완료,
        완료율 {completionRate}%
      </div>
    </div>
  );
}
