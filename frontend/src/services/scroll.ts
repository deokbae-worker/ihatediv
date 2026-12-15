// 브라우저 기본 부드러운 스크롤은 느리고 속도를 정할 수 없어, 짧게 끝나는 스크롤을 직접 만든다
const DURATION_MS = 150;

const reduceMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** 세로 위치 top으로 빠르게 스크롤한다 (동작 줄이기 설정이면 바로 이동) */
export function fastScrollTo(top: number) {
  const target = Math.max(0, top);
  const start = window.scrollY;
  if (reduceMotion() || Math.abs(target - start) < 2) {
    window.scrollTo(0, target);
    return;
  }
  const begin = performance.now();
  const step = (now: number) => {
    const t = Math.min(1, (now - begin) / DURATION_MS);
    // 끝에서 천천히 멈추는 곡선 (ease-out)
    const eased = 1 - (1 - t) ** 3;
    window.scrollTo(0, start + (target - start) * eased);
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/** 요소가 화면 가운데 오도록 빠르게 스크롤한다 */
export function fastScrollIntoView(el: HTMLElement) {
  const rect = el.getBoundingClientRect();
  fastScrollTo(window.scrollY + rect.top - (window.innerHeight - Math.min(rect.height, window.innerHeight)) / 2);
}
