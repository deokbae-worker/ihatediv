import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { FlowDiagram } from '../components/FlowDiagram'

describe('FlowDiagram', () => {
  it('컴포넌트가 렌더링된다', () => {
    render(<FlowDiagram />)
    expect(screen.getByRole('img')).toBeInTheDocument()
  })
})
