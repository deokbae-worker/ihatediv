import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { KanbanBoard } from '../components/KanbanBoard'

// WebSocket 목킹
vi.mock('../hooks/useWebSocket', () => ({
  useWebSocket: () => ({
    connected: false,
    sendMessage: vi.fn(),
  }),
}))

describe('KanbanBoard', () => {
  it('5개의 단계별 컬럼이 표시된다', () => {
    render(<KanbanBoard />)
    expect(screen.getByText('기획')).toBeInTheDocument()
    expect(screen.getByText('디자인')).toBeInTheDocument()
    expect(screen.getByText('개발')).toBeInTheDocument()
    expect(screen.getByText('QA')).toBeInTheDocument()
    expect(screen.getByText('배포')).toBeInTheDocument()
  })
})
