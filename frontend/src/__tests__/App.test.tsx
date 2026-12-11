import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import App from '../App'

describe('App', () => {
  it('헤더에 ihatediv 타이틀이 표시된다', () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: 'ihatediv' })).toBeInTheDocument()
  })

  it('3개의 탭 버튼이 표시된다', () => {
    render(<App />)
    expect(screen.getByRole('button', { name: '작업보드' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '흐름도' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: '성과 지표' })).toBeInTheDocument()
  })

  it('기본적으로 작업보드 탭이 활성화되어 있다', () => {
    render(<App />)
    const kanbanBtn = screen.getByRole('button', { name: '작업보드' })
    expect(kanbanBtn).toHaveClass('active')
  })
})
