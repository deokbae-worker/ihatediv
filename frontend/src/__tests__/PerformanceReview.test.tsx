import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { PerformanceReview } from '../components/PerformanceReview'

describe('PerformanceReview', () => {
  it('컴포넌트가 렌더링된다', () => {
    render(<PerformanceReview />)
    expect(screen.getByRole('heading')).toBeInTheDocument()
  })
})
