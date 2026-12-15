import { afterEach, describe, expect, it, vi } from 'vitest';
import { fastScrollTo } from '../services/scroll';

const setReduce = (reduce: boolean) =>
  vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: reduce } as MediaQueryList);

describe('fastScrollTo', () => {
  afterEach(() => vi.restoreAllMocks());

  it('동작 줄이기 설정이면 애니메이션 없이 바로 이동한다', () => {
    setReduce(true);
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
    fastScrollTo(500);
    expect(scrollTo).toHaveBeenCalledWith(0, 500);
  });

  it('보통은 짧은 애니메이션으로 이동하고 마지막에 목표 위치에 닿는다', () => {
    setReduce(false);
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation(cb => (frames.push(cb), frames.length));
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
    const now = performance.now();
    fastScrollTo(300);
    frames.shift()?.(now + 1000);
    expect(scrollTo).toHaveBeenLastCalledWith(0, 300);
  });
});
