import { useEffect, useState } from 'react';
import { api, type ApiIssue, type ServerStatus } from '../services/api';
import { describeWork } from '../services/nowWorking';

// 실시간 알림을 놓쳐도 늦지 않게 이 간격으로 다시 읽는다
const POLL_MS = 10_000;

/** 현황판 바로 아래 "지금 하는 일": 누가 어떤 작업을 하고 있는지 한두 줄로 보인다 */
export function NowWorking({ issues }: { issues: ApiIssue[] }) {
  const [status, setStatus] = useState<ServerStatus | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const data = await api.getStatus();
        if (cancelled) return;
        setStatus(data);
        setFailed(false);
      } catch {
        if (!cancelled) setFailed(true);
      }
    };
    void load();
    const timer = setInterval(load, POLL_MS);
    // 단계 시작·끝, PR 감시 소식 같은 실시간 알림이 오면 바로 다시 읽는다
    window.addEventListener('ws-message', load);
    return () => {
      cancelled = true;
      clearInterval(timer);
      window.removeEventListener('ws-message', load);
    };
  }, []);

  const text = status ? describeWork(status, issues) : failed ? '서버 상태를 불러오지 못했어요.' : '불러오는 중...';

  return (
    <section className="px-4 pb-6 sm:px-6 lg:px-8" aria-label="지금 하는 일">
      {/* 한 줄로 보이고 넘치면 말줄임, 전체 문장은 마우스를 올리면 보인다. 바뀌면 화면 읽기 프로그램에 조용히 알린다 */}
      <p role="status" title={text} className="border-2 border-crt-line px-4 py-3 text-sm text-crt-fg truncate">
        {text}
      </p>
    </section>
  );
}
