import { describe, expect, it } from 'vitest';
import { formatKst, stripMarkers } from '../services/format';

describe('formatKst', () => {
  it('GitHub UTC 시각을 한국 시간으로 보여 준다', () => {
    expect(formatKst('2026-12-15T09:50:41+00:00')).toBe('2026-12-15 18:50');
  });

  it('날짜가 넘어가는 시각도 한국 날짜로 바꾼다', () => {
    expect(formatKst('2026-12-15T20:05:00Z')).toBe('2026-12-16 05:05');
  });
});

describe('stripMarkers', () => {
  it('서버가 넣은 숨은 표식(여러 줄 포함)을 지우고 본문만 남긴다', () => {
    const body = '<!-- project-plan -->\n<!-- project-form: {"stack": ["Next.js"]} -->\n새 프로젝트입니다.';
    expect(stripMarkers(body)).toBe('새 프로젝트입니다.');
    expect(stripMarkers('<!-- a\nb -->')).toBe('');
  });
});
