import { useState, useEffect, useCallback, useRef, lazy, Suspense } from 'react';
import { Swiper, SwiperSlide } from 'swiper/react';
import type SwiperClass from 'swiper';
import 'swiper/css';
import { StageBoard } from './components/StageBoard';
import { IssueModal } from './components/IssueModal';
import { ErrorBoundary } from './components/error/ErrorBoundary';
import { ConnectionStatus } from './components/ConnectionStatus';
import { AgentSummary } from './components/AgentSummary';
import { NowWorking } from './components/NowWorking';
import { KickoffPanel } from './components/KickoffPanel';
import { Secretary } from './components/Secretary';
import type { AlertTarget } from './services/secretary';
import { issueAnchor } from './services/format';
import { fastScrollIntoView, fastScrollTo } from './services/scroll';
import { api, issueCache, type ApiIssue } from './services/api';
import { useWebSocket } from './hooks/useWebSocket';

// 점검 탭은 처음 열 때 불러온다 (첫 화면인 현황 탭의 번들을 가볍게)
const RepoHealthPanel = lazy(() => import('./components/RepoHealthPanel').then(m => ({ default: m.RepoHealthPanel })));
import { applyWsMessage, needsIssueReload } from './services/wsMessages';

// 화면 탭: 현황(이슈 보드)과 점검(저장소 상태). 주소의 #inspect로 새로고침해도 같은 탭을 연다
const TABS = [
  { id: 'status', label: '현황' },
  { id: 'inspect', label: '점검' }
] as const;
type TabId = (typeof TABS)[number]['id'];
const tabFromHash = (): TabId => (window.location.hash === '#inspect' ? 'inspect' : 'status');
const tabIndex = (id: TabId) => TABS.findIndex(t => t.id === id);
// 동작 줄이기 설정이면 슬라이드 전환 애니메이션 없이 바로 바꾼다
const prefersReducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

function App() {
  const [tab, setTab] = useState<TabId>(tabFromHash);
  const tabRefs = useRef<Record<TabId, HTMLButtonElement | null>>({ status: null, inspect: null });
  const swiperRef = useRef<SwiperClass | null>(null);
  // 점검 탭은 처음 열 때 불러온다: 한 번 열기 전까지는 슬라이드만 비워 둔다
  const [inspectOpened, setInspectOpened] = useState(() => tabFromHash() === 'inspect');

  // 지금 탭 (스와이프 콜백처럼 옛 렌더의 함수가 불려도 최신 탭과 비교하려고 ref로 둔다)
  const tabRef = useRef<TabId>(tab);

  // 탭을 바꾸면 주소도 바꿔 둔다 (뒤로 가기·새로고침에도 유지). 스와이프로 바뀐 경우에도 이 함수를 거친다
  const selectTab = (next: TabId, focus = false) => {
    // 탭이 실제로 바뀌면 새 탭의 맨 위(탭 바로 아래)로 즉시 옮긴다.
    // 긴 현황 중간에서 짧은 점검으로 넘기면 높이가 줄며 화면이 위로 미끄러지는 모션이 보였다(대표 요청으로 없앰)
    if (next !== tabRef.current && window.scrollY > 0) window.scrollTo({ top: 0, behavior: 'instant' });
    // 현황 탭으로 들어오면(탭 클릭·스와이프·비서 알림) 이슈 목록을 최신으로 다시 읽는다 (점검 탭의 자동 갱신과 같은 규칙)
    if (next === 'status' && next !== tabRef.current) window.dispatchEvent(new Event('issues-changed'));
    tabRef.current = next;
    setTab(next);
    if (next === 'inspect') setInspectOpened(true);
    window.history.replaceState(window.history.state, '', next === 'status' ? window.location.pathname : '#inspect');
    // 탭 버튼·키보드·비서 알림으로 바뀐 경우 슬라이드도 맞춰 옮긴다 (이미 그 슬라이드면 그대로)
    const swiper = swiperRef.current;
    if (swiper && swiper.activeIndex !== tabIndex(next)) swiper.slideTo(tabIndex(next));
    if (focus) tabRefs.current[next]?.focus();
  };

  // 슬라이드마다 높이가 달라서(보드는 길고 점검은 짧다), 내용이 바뀔 때마다 현재 슬라이드 높이에 맞춘다
  const slideRefs = useRef<(HTMLDivElement | null)[]>([]);
  useEffect(() => {
    if (typeof ResizeObserver === 'undefined') return;
    // 크기 알림 안에서 바로 높이를 바꾸면 "ResizeObserver loop" 오류가 나므로 다음 프레임에 한 번만 맞춘다
    let frame = 0;
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => swiperRef.current?.updateAutoHeight(0));
    });
    slideRefs.current.forEach(el => el && observer.observe(el));
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, []);

  // 비서 알림이 가리키는 곳: 탭을 바꾼 뒤 그 요소가 화면에 생기면 스크롤하고 초점을 준다
  const [pendingAnchor, setPendingAnchor] = useState<string | null>(null);
  const navigate = (target: AlertTarget) => {
    selectTab(target.tab);
    setPendingAnchor(target.anchor);
  };

  useEffect(() => {
    if (!pendingAnchor) return;
    // 점검 탭은 결과를 받아 온 뒤에 카드가 그려지므로 잠시(최대 10초) 기다린다
    const started = Date.now();
    const timer = setInterval(() => {
      const el = document.getElementById(pendingAnchor);
      if (!el && Date.now() - started < 10_000) return;
      clearInterval(timer);
      setPendingAnchor(null);
      if (!el) return;
      // 기본 부드러운 스크롤보다 빠르게 이동한다
      fastScrollIntoView(el);
      el.focus({ preventScroll: true });
      // 어디로 왔는지 보이도록 잠깐 강조한다
      el.classList.add('nav-target');
      setTimeout(() => el.classList.remove('nav-target'), 2000);
    }, 100);
    return () => clearInterval(timer);
  }, [pendingAnchor]);

  // 탭 목록 키보드 조작 (WAI-ARIA 탭 패턴): 좌우 화살표로 옮기고 Home·End로 처음·끝
  const onTabKey = (e: React.KeyboardEvent) => {
    const i = TABS.findIndex(t => t.id === tab);
    const keys: Record<string, number> = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: TABS.length - 1 };
    if (!(e.key in keys)) return;
    e.preventDefault();
    selectTab(TABS[(keys[e.key] + TABS.length) % TABS.length].id, true);
  };

  const [isModalOpen, setIsModalOpen] = useState(false);
  // 지난번에 받은 목록이 있으면 먼저 보여 주고, 새 목록이 오면 바꾼다
  const [issues, setIssues] = useState<ApiIssue[]>(() => issueCache.read() ?? []);
  // 보여 줄 목록이 하나도 없을 때만 첫 조회가 끝날 때까지 로딩을 보여 준다
  const [isLoading, setIsLoading] = useState(() => issueCache.read() === null);
  // 스크롤을 내린 상태에서만 "맨 위로" 버튼을 보여 준다
  const [showScrollTop, setShowScrollTop] = useState(false);

  // WebSocket 연결은 앱 전체에서 여기 한 곳에서만 만든다 (탭당 1개)
  const ws = useWebSocket();

  useEffect(() => {
    const onScroll = () => setShowScrollTop(window.scrollY > 200);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  // 맨 위로 이동 (동작 줄이기 설정이면 부드러운 스크롤 없이 바로 이동)
  const scrollToTop = () => {
    fastScrollTo(0);
  };

  // 이슈 데이터를 가져온다 (실패하면 null)
  const fetchIssues = useCallback(async () => {
    try {
      return await api.getIssues();
    } catch (error) {
      console.error('이슈 로딩 실패:', error);
      return null;
    }
  }, []);

  // 마운트 시 초기 로드, 이후에는 WebSocket 메시지 또는 이슈 변경 이벤트 수신 시 재로딩
  useEffect(() => {
    let cancelled = false;
    const refresh = async () => {
      const data = await fetchIssues();
      if (cancelled) return;
      if (data) {
        setIssues(data);
        issueCache.write(data);
      }
      setIsLoading(false);
    };
    void refresh();

    // 짧은 시간에 메시지가 몰려도 재조회는 한 번만 한다 (GitHub API 호출 절약)
    let timer: ReturnType<typeof setTimeout> | null = null;
    const scheduleReload = () => {
      if (timer) clearTimeout(timer);
      timer = setTimeout(refresh, 300);
    };

    // 알림에 담긴 변경은 먼저 화면에 바로 적용하고, 필요할 때만 뒤에서 전체 목록을 다시 읽어 맞춘다
    const onWsMessage = (event: Event) => {
      if (!(event instanceof CustomEvent)) return;
      setIssues(prev => applyWsMessage(prev, event.detail));
      // QA 진행 같은 알림마다 GitHub를 4번씩 부르지 않도록, 목록이 바뀔 수 있는 알림에서만 다시 읽는다
      if (needsIssueReload(event.detail)) scheduleReload();
    };

    window.addEventListener('ws-message', onWsMessage);
    window.addEventListener('issues-changed', scheduleReload);

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
      window.removeEventListener('ws-message', onWsMessage);
      window.removeEventListener('issues-changed', scheduleReload);
    };
  }, [fetchIssues]);

  return (
    <ErrorBoundary>
      <div className="flex flex-col min-h-screen bg-crt-bg text-crt-fg font-pixel">
        {/* 헤더: 로고·연결 상태와 탭. 스크롤해도 탭까지 맨 위에 고정 */}
        <header className="sticky top-0 z-30 bg-crt-bg border-b-2 border-crt-line">
          <div className="flex items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
            <span className="font-teko text-3xl font-bold tracking-wide glow">ihatediv</span>
            <ConnectionStatus {...ws} />
          </div>
          {/* 탭은 화면 가로 전체를 반씩 나눠 쓴다 */}
          <div role="tablist" aria-label="화면" className="grid grid-cols-2" onKeyDown={onTabKey}>
            {TABS.map(t => (
              <button
                key={t.id}
                ref={el => {
                  tabRefs.current[t.id] = el;
                }}
                type="button"
                role="tab"
                id={`tab-${t.id}`}
                aria-selected={tab === t.id}
                aria-controls={`panel-${t.id}`}
                tabIndex={tab === t.id ? 0 : -1}
                onClick={() => selectTab(t.id)}
                className={`min-h-[44px] w-full border-t-2 border-crt-line transition-colors ${
                  tab === t.id ? 'bg-crt-fg/20 text-crt-fg font-semibold' : 'text-crt-dim hover:text-crt-fg hover:bg-crt-line/10'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </header>

        {/* 하단 고정 비서(56px)와 버튼이 마지막 내용을 가리지 않게 그 높이만큼 아래 여백을 둔다 */}
        <main className="flex-1 pb-24">
          {/* 두 탭은 좌우로 넘기는 슬라이드다 (Swiper). 터치로만 넘기고(마우스 끌기는 글자 선택과 겹쳐 끔),
              세로 스크롤과 헷갈리지 않게 수평에 가까운(30도 이내) 움직임만 스와이프로 본다 */}
          <Swiper
            initialSlide={tabIndex(tab)}
            autoHeight
            simulateTouch={false}
            touchAngle={30}
            threshold={10}
            noSwipingSelector="[data-no-swipe]"
            speed={prefersReducedMotion() ? 0 : 300}
            onSwiper={swiper => {
              swiperRef.current = swiper;
            }}
            onSlideChange={swiper => {
              // 스와이프로 바뀐 탭을 상태·주소에 반영한다 (selectTab은 같은 탭이면 아무것도 바꾸지 않는다)
              const next = TABS[swiper.activeIndex]?.id;
              if (next) selectTab(next);
            }}
          >
          <SwiperSlide>
            {/* 보이지 않는 슬라이드는 inert로 초점·스크린 리더에서 뺀다 */}
            <div
              ref={el => {
                slideRefs.current[0] = el;
              }}
              role="tabpanel"
              id="panel-status"
              aria-labelledby="tab-status"
              inert={tab !== 'status'}
              // 내용이 짧아도 화면 아래까지 스와이프가 먹도록 최소 높이를 뷰포트 높이로 둔다 (점검 오류 화면처럼 짧을 때 하단 스와이프가 안 됐다)
              className="min-h-dvh"
            >
              {/* 현황판: 대기 / 작업 / 종료 이슈 수 */}
              <AgentSummary issues={issues} onSelect={anchor => navigate({ tab: 'status', anchor })} />
              {/* 현황판 바로 아래: 누가 무슨 작업을 하고 있는지 실시간으로 */}
              <NowWorking onOpenIssue={(repo, id) => navigate({ tab: 'status', anchor: issueAnchor(repo, id) })} />

              {/* 착수 질문: 기획자가 대표의 답을 기다리는 질문 (있을 때만 표시) */}
              <KickoffPanel onOpenIssue={(repo, id) => navigate({ tab: 'status', anchor: issueAnchor(repo, id) })} />

              {/* 칸반 보드 */}
              <div className="px-4 py-6 sm:px-6 lg:px-8">
                {isLoading ? (
                  <p role="status" className="text-center text-crt-dim animate-pulse py-12">
                    이슈를 불러오는 중...
                  </p>
                ) : (
                  <ErrorBoundary>
                    <StageBoard issues={issues} setIssues={setIssues} />
                  </ErrorBoundary>
                )}
              </div>
            </div>
          </SwiperSlide>
          <SwiperSlide>
            <div
              ref={el => {
                slideRefs.current[1] = el;
              }}
              role="tabpanel"
              id="panel-inspect"
              aria-labelledby="tab-inspect"
              inert={tab !== 'inspect'}
              className="min-h-dvh px-4 py-6 sm:px-6 lg:px-8"
            >
              {inspectOpened && (
                <ErrorBoundary>
                  <Suspense fallback={<p role="status" className="text-center text-crt-dim py-12">점검 화면을 불러오는 중...</p>}>
                    <RepoHealthPanel
                      issues={issues}
                      active={tab === 'inspect'}
                      onOpenIssue={(repo, id) => navigate({ tab: 'status', anchor: issueAnchor(repo, id) })}
                    />
                  </Suspense>
                </ErrorBoundary>
              )}
            </div>
          </SwiperSlide>
          </Swiper>
        </main>

        {/* 맨 위로 버튼: 이슈 등록 버튼 바로 위, 같은 크기 */}
        {showScrollTop && (
          <button
            type="button"
            onClick={scrollToTop}
            className="fixed right-4 sm:right-6 lg:right-8 w-14 h-14 bg-crt-fg/20 border-2 border-crt-line text-crt-fg shadow-lg hover:bg-crt-fg/30 transition-colors z-40 flex items-center justify-center text-2xl font-bold"
            style={{ bottom: 'calc(1rem + 3.5rem + 0.5rem + env(safe-area-inset-bottom, 0px))' }}
            aria-label="맨 위로"
          >
            ↑
          </button>
        )}

        {/* 플로팅 버튼 (우측 하단): 형광 투명색 바탕, safe area 대응 */}
        <button
          type="button"
          onClick={() => setIsModalOpen(true)}
          className="fixed right-4 sm:right-6 lg:right-8 w-14 h-14 bg-crt-fg/20 border-2 border-crt-line text-crt-fg shadow-lg hover:bg-crt-fg/30 transition-colors z-40 flex items-center justify-center text-2xl font-bold"
          style={{ bottom: 'calc(1rem + env(safe-area-inset-bottom, 0px))' }}
          aria-label="이슈 등록"
        >
          +
        </button>

        {/* 비서 (좌측 하단 고정): 이상·긴급 이슈·병목 알림 */}
        <Secretary issues={issues} wsDown={!ws.isConnected && !ws.isReconnecting} onNavigate={navigate} />

        {/* 이슈 등록 모달 */}
        <IssueModal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} />
      </div>
    </ErrorBoundary>
  );
}

export default App;
