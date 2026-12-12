import { useState } from 'react';

interface FlowNode {
  id: string;
  label: string;
  type: 'start' | 'process' | 'decision' | 'end';
  x: number;
  y: number;
}

interface FlowEdge {
  from: string;
  to: string;
  label?: string;
}

export function FlowDiagram() {
  const [nodes] = useState<FlowNode[]>([
    { id: 'start', label: '이슈 생성', type: 'start', x: 50, y: 50 },
    { id: 'planning', label: '기획', type: 'process', x: 200, y: 50 },
    { id: 'design', label: '디자인', type: 'process', x: 350, y: 50 },
    { id: 'development', label: '개발', type: 'process', x: 500, y: 50 },
    { id: 'qa', label: 'QA', type: 'process', x: 650, y: 50 },
    { id: 'deploy', label: '배포', type: 'process', x: 800, y: 50 },
    { id: 'end', label: '완료', type: 'end', x: 950, y: 50 }
  ]);

  const [edges] = useState<FlowEdge[]>([
    { from: 'start', to: 'planning' },
    { from: 'planning', to: 'design' },
    { from: 'design', to: 'development' },
    { from: 'development', to: 'qa' },
    { from: 'qa', to: 'deploy' },
    { from: 'deploy', to: 'end' }
  ]);

  return (
    <div className="w-full" role="img" aria-label="워크플로우 다이어그램">
      <svg width="100%" height="400" viewBox="0 0 1000 400">
        {/* 노드 렌더링 */}
        {nodes.map((node) => (
          <g key={node.id}>
            {node.type === 'decision' ? (
              // 다이아몬드 형태 (decision)
              <polygon
                points={`${node.x},${node.y - 30} ${node.x + 50},${node.y} ${node.x},${node.y + 30} ${node.x - 50},${node.y}`}
                fill="#f59e0b"
                stroke="#d97706"
                strokeWidth="2"
              />
            ) : node.type === 'end' ? (
              // 원형 (end)
              <circle
                cx={node.x}
                cy={node.y}
                r="25"
                fill="#ef4444"
                stroke="#dc2626"
                strokeWidth="2"
              />
            ) : (
              // 사각형 (start, process)
              <rect
                x={node.x - 40}
                y={node.y - 25}
                width="80"
                height="50"
                rx="8"
                fill={node.type === 'start' ? '#22c55e' : '#3b82f6'}
                stroke={node.type === 'start' ? '#16a34a' : '#2563eb'}
                strokeWidth="2"
              />
            )}

            {/* 노드 라벨 */}
            <text
              x={node.x}
              y={node.y + 5}
              textAnchor="middle"
              fill="#ffffff"
              fontSize="14"
              fontWeight="bold"
            >
              {node.label}
            </text>
          </g>
        ))}

        {/* 화살표 (edge) 렌더링 */}
        <defs>
          <marker
            id="arrowhead"
            markerWidth="10"
            markerHeight="7"
            refX="9"
            refY="3.5"
            orient="auto"
          >
            <polygon points="0 0, 10 3.5, 0 7" fill="#64748b" />
          </marker>
        </defs>

        {edges.map((edge) => {
          const fromNode = nodes.find(n => n.id === edge.from);
          const toNode = nodes.find(n => n.id === edge.to);

          if (!fromNode || !toNode) return null;

          // 화살표 경로 계산 (직선)
          const x1 = fromNode.x + 40;
          const y1 = fromNode.y;
          const x2 = toNode.x - 40;
          const y2 = toNode.y;

          return (
            <g key={`${edge.from}-${edge.to}`}>
              <line
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="#64748b"
                strokeWidth="2"
                markerEnd="url(#arrowhead)"
              />
            </g>
          );
        })}
      </svg>

      {/* 범례 */}
      <div className="flex flex-wrap gap-4 mt-6" role="region" aria-label="다이어그램 범례">
        <div className="flex items-center gap-2">
          <div className="w-4 h-4 rounded" style={{ background: '#22c55e' }} />
          <span className="text-sm">시작</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-4 h-4 rounded" style={{ background: '#3b82f6' }} />
          <span className="text-sm">프로세스</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-4 h-4 rounded" style={{ background: '#ef4444' }} />
          <span className="text-sm">종료</span>
        </div>
      </div>

      {/* 접근성 대체 텍스트 */}
      <div className="sr-only">
        워크플로우 다이어그램: 이슈 생성 → 기획 → 디자인 → 개발 → QA → 배포 → 완료
      </div>
    </div>
  );
}
