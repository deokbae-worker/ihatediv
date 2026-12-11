import { describe, it, expect } from 'vitest';
import { render } from '@testing-library/react';
import { axe, toHaveNoViolations } from 'vitest-axe';
import App from '../../App';

expect.extend(toHaveNoViolations);

describe('접근성 테스트', () => {
  it('App 컴포넌트에 접근성 위반이 없어야 한다', async () => {
    const { container } = render(<App />);
    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });

  it('모든 버튼에 aria-label 또는 텍스트가 있어야 한다', () => {
    const { container } = render(<App />);
    const buttons = container.querySelectorAll('button');

    buttons.forEach((button) => {
      const hasText = button.textContent?.trim();
      const hasAriaLabel = button.getAttribute('aria-label');
      expect(hasText || hasAriaLabel).toBeTruthy();
    });
  });

  it('입력 필드에 레이블이 있어야 한다', () => {
    const { container } = render(<App />);
    const inputs = container.querySelectorAll('input, textarea, select');

    inputs.forEach((input) => {
      const id = input.getAttribute('id');
      const hasAriaLabel = input.getAttribute('aria-label');
      const hasAriaLabelledby = input.getAttribute('aria-labelledby');

      const hasLabel =
        (id && container.querySelector(`label[for="${id}"]`)) ||
        hasAriaLabel ||
        hasAriaLabelledby;

      expect(hasLabel).toBeTruthy();
    });
  });
});
