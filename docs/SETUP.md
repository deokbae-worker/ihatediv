# 처음 쓰는 분을 위한 설치 안내

이 문서는 ihatediv를 처음 받아서 자기 맥에서 돌려 보려는 분을 위한 안내예요. **지금은 macOS(Apple Silicon 맥)에서만 돌아가요.** 윈도우와 리눅스는 아직 지원하지 않아요.
위에서부터 차례로 따라 하면 돼요. 명령은 그대로 복사해서 터미널에 붙여 넣으면 돼요.

> ihatediv가 무엇인지는 [README](../README.md)의 "한눈에 보기"에 있어요.
> 한 줄로 말하면, **할 일을 적으면 내 맥의 AI 모델이 코드를 만들어 GitHub에 올려 주는 도구**예요.

---

## 0. 먼저 준비할 것

| 준비물 | 왜 필요한가요 | 어디서 구하나요 |
|---|---|---|
| 맥 (Apple Silicon) | AI 모델을 내 컴퓨터에서 돌려요 | 메모리는 쓰려는 모델 크기보다 넉넉해야 해요 |
| [Homebrew](https://brew.sh) | 필요한 프로그램을 한 번에 설치해요 | 사이트 첫 화면의 명령 한 줄 |
| [LM Studio](https://lmstudio.ai) | AI 모델을 받아서 돌리는 앱이에요 | 설치 후 **모델을 하나 받아 두세요** |
| Docker | AI가 코드를 고치는 안전한 작업 공간이에요 | Docker Desktop 또는 Colima(아래 명령) |
| GitHub 계정과 토큰 | 저장소를 만들고 코드를 올려요 | 아래 2단계에서 만들어요 |
| [CodeRabbit](https://github.com/apps/coderabbitai) | 코드 리뷰를 해 주는 GitHub 앱이에요 | 내 GitHub 계정에 설치(무료 요금제 가능) |

모델은 **도구 호출(tool calling)을 지원하는 코딩용 모델**을 고르세요. 지금 이 프로젝트는 `qwen4-35b-a3b`로 확인했어요.

---

## 1. 필요한 프로그램 설치하기

```bash
brew install python node caddy git docker colima
colima start
```

- Docker Desktop을 이미 쓰고 있다면 `docker colima`는 빼고, Docker Desktop만 켜 두면 돼요.
- Node.js는 24 이상, Python은 3.11 이상이어야 해요.

**LM Studio**는 앱을 한 번 실행해 주세요. 그래야 터미널에서 쓰는 `lms` 명령이 생겨요.

---

## 2. GitHub 토큰 만들기

1. <https://github.com/settings/tokens> 에서 **Generate new token (classic)** 을 눌러요.
2. 범위(scope)에서 **`repo`** 와 **`workflow`** 두 개를 체크해요.
3. 만들어진 토큰(`ghp_`로 시작)을 복사해 두세요. 이 화면을 닫으면 다시 볼 수 없어요.

> 토큰은 비밀번호와 같아요. 다른 사람에게 보여 주거나 코드에 넣지 마세요.

---

## 3. 프로젝트 받고 설정 스크립트 돌리기

```bash
git clone https://github.com/deokbae-worker/ihatediv.git
cd ihatediv
./scripts/setup.sh
```

처음 돌리면 설정 파일(`agent-server/.env`)이 만들어지고, "GITHUB_TOKEN이 비어 있습니다" 같은 안내가 나와요. 정상이에요. 다음 단계에서 채워요.

---

## 4. 설정 파일에 두 줄 적기

`agent-server/.env` 파일을 열어요.

```bash
open -e agent-server/.env
```

맨 위에 있는 **꼭 적을 것 3가지** 중 두 줄만 고치면 돼요.

```bash
GITHUB_TOKEN=ghp_여기에_복사한_토큰
DEVELOPMENT_MODEL=여기에_모델_이름
```

- **`GITHUB_TOKEN`**: 2단계에서 복사한 토큰이에요.
- **`DEVELOPMENT_MODEL`**: LM Studio에 받아 둔 모델의 이름이에요. 처음 돌린 설정 스크립트가 "LM Studio에 없습니다" 아래에 **쓸 수 있는 이름 목록**을 보여 줘요. 그중 하나를 **그대로** 적어요. (`lms ls`로도 볼 수 있지만, 이름 뒤의 `(1 variant)` 같은 설명은 빼고 적어야 해요.)

- 세 번째인 `IHATEDIV_API_KEY`는 설정 스크립트가 자동으로 만들어 넣었으니 건드리지 않아도 돼요.

저장한 뒤 설정 스크립트를 한 번 더 돌려요.

```bash
./scripts/setup.sh
```

마지막에 **"🎉 설정 완료"** 가 보이면 성공이에요. `⚠️` 줄이 남아 있으면 그 줄의 안내대로 고치고 다시 돌리면 돼요(여러 번 돌려도 안전해요).

> 처음에는 Docker 이미지를 만드느라 몇 분 걸려요. 한 번만 그래요.

---

## 5. 켜고 써 보기

설정이 끝나면 터미널 어디서나 아래 명령을 쓸 수 있어요.

| 명령 | 하는 일 |
|---|---|
| `ihatediv on` | 전부 켜기: Docker(Colima) · LM Studio 서버 · 백엔드 · 화면 · Caddy (Tailscale이 있으면 그것도). 이미 켜져 있으면 상태만 보여 줘요 |
| `ihatediv off` | 끄기 |
| `ihatediv status` | 상태 보기 (전부 ✅면 정상) |
| `ihatediv open` | 브라우저로 화면 열기 |
| `ihatediv restart` | 다시 켜기 (설정을 바꾼 뒤에) |
| `ihatediv logs` | 서버 로그 보기 |

> `ihatediv` 명령을 찾을 수 없다고 나오면 프로젝트 폴더에서 `./scripts/ihatediv on`처럼 쓰거나, 설정 스크립트가 알려 준 `PATH` 한 줄을 `~/.zshrc`에 넣으세요.

브라우저에서 <http://127.0.0.1:8080> 을 열면 대시보드가 보여요.

**터미널 없이 켜고 싶다면** 프로젝트 폴더 안에 있는 **ihatediv on** 앱을 더블클릭하세요. 서버를 모두 켜고 화면까지 열어 줘요.

- 처음 실행할 때 "터미널을 제어하려고 합니다"라는 창이 뜨면 **허용**을 눌러 주세요.
- 앱을 응용 프로그램 폴더로 옮기거나 Dock에 올려 두고 써도 돼요(4단계의 설정 스크립트를 한 번 돌린 뒤라면 어디에 둬도 동작해요).

> Docker Desktop을 쓰는 경우에는 Docker Desktop 앱만 직접 켜 주세요. 나머지는 `ihatediv on`이 켜요.

### 첫 프로젝트 만들어 보기

1. 화면 오른쪽 아래 **`+`** 버튼을 눌러요.
2. **프로젝트** 탭에서 저장소 이름, 만들고 싶은 서비스 설명, 기술 스택을 적고 **프로젝트 만들기**를 눌러요.
3. 기다리면 돼요. 서버가 저장소를 만들고, 계획을 세우고, 작업을 하나씩 진행해요.
4. 중간에 화면 위쪽에 **착수 질문**이 뜨면 보기를 골라 **답변 보내기**를 눌러요. 기획자가 개발 전에 확인하는 질문이에요.
5. 카드가 **대기 → 착수 → 개발 → QA → 종료**로 옮겨 가는 것을 볼 수 있어요.

작업 하나에 보통 15~50분이 걸려요. 이미 있는 저장소에 일을 맡기려면 **이슈** 탭에서 저장소를 고르고 할 일을 적으면 돼요.

---

## 6. 모델 바꾸기

다른 모델을 쓰고 싶으면 두 가지만 하면 돼요.

1. LM Studio에서 새 모델을 받아요.
2. `agent-server/.env`의 `DEVELOPMENT_MODEL` 한 줄을 새 모델 이름으로 바꾸고 다시 켜요.

```bash
ihatediv restart
ihatediv status   # "✅ 모델 ○○: LM Studio에 있음" 이 보이면 성공
```

이름이 틀리면 `status`가 쓸 수 있는 이름 목록을 보여 줘요. 그중 하나를 그대로 적으면 돼요.

**모델을 바꿀 때 알아 두면 좋은 것**

- **문맥 길이**: LM Studio의 My Models에서 그 모델의 기본 문맥 길이(Context Length)를 넉넉하게 잡아 주세요(권장 131072). 모델이나 메모리가 그만큼 받쳐 주지 못하면, `.env`의 `AGENT_CONTEXT_TOKENS`를 모델의 문맥 길이보다 작게 적어 주세요(기본 100000).
- **기획자만 다른 모델로**: `PLANNER_MODEL`에 다른 이름을 적으면 기획자만 그 모델을 써요. 적지 않으면 둘 다 `DEVELOPMENT_MODEL`을 써요.
- **작업 중에는 끄지 마세요**: 에이전트가 일하는 중이면 `ihatediv restart`가 스스로 멈춰요. 작업이 끝난 뒤 다시 하면 돼요.

---

## 7. 잘 안 될 때

먼저 `ihatediv status`를 보세요. ❌나 ⚠️가 붙은 줄이 원인이에요.

| 보이는 증상 | 원인 | 해결 |
|---|---|---|
| `❌ Docker: 연결 안 됨` | Docker가 꺼져 있어요 | `colima start` (또는 Docker Desktop 켜기) |
| `❌ 실행 이미지 … 없음` | 이미지를 아직 안 만들었어요 | `./scripts/setup.sh` 다시 실행 |
| `❌ 모델 …: LM Studio에 없음` | 모델 이름이 달라요 | 함께 나온 목록의 이름으로 `DEVELOPMENT_MODEL` 수정 후 `ihatediv restart` |
| `⚠️ 모델 …: LM Studio 서버가 꺼져 있어…` | LM Studio 서버가 꺼져 있어요 | `ihatediv on` (자동으로 켜요). 안 되면 LM Studio 앱을 한 번 실행 |
| 화면이 안 열려요 | 서버가 꺼져 있어요 | `ihatediv on` 후 `ihatediv status` |
| 카드에 빨간 **멈춤** 배지 | 서버가 스스로 넘기지 못했어요 | 상세보기에서 사유를 읽고, 해결한 뒤 **다시 진행** 버튼을 누르면 그 단계부터 이어 가요 |
| "CodeRabbit 리뷰를 요청했지만…"으로 멈춤 | CodeRabbit 앱이 없거나 리뷰가 15분 안에 안 왔어요(무료 한도는 서버가 알아서 기다려요) | 계정에 CodeRabbit 앱 설치 확인 후 상세보기의 **다시 진행** |
| 이슈에 "실행하지 못했어요" 코멘트 | 권한이나 연결 문제예요 | 코멘트에 적힌 사유 확인. 토큰 범위(`repo`, `workflow`)를 다시 봐 주세요 |
| 맥 알림이 안 떠요 | 알림 권한이 없어요 | 시스템 설정 → 알림 → "스크립트 편집기" 허용 |

그래도 안 되면 `ihatediv logs`로 서버 로그를 보세요.

---

## 8. 더 하고 싶다면 (선택)

필요할 때만 보면 돼요. 안 해도 잘 돌아가요.

- **다른 기기에서 접속하기**: [Tailscale](https://tailscale.com)을 설치하고 로그인하면, `ihatediv on` 할 때 Tailscale 주소도 함께 알려 줘요. 내 Tailscale에 로그인한 기기에서만 열려요(인터넷에 공개되지 않아요).
- **맥을 켜면 자동으로 시작하기**: `./scripts/install-autostart.sh`를 한 번 실행해요. 서버나 LM Studio가 꺼지면 2분 안에 다시 켜 줘요. 자세한 내용은 [DEVELOPMENT.md](DEVELOPMENT.md)에 있어요.
- **모델을 미리 올려 두기**: `.env`에 `KEEP_MODELS_LOADED=1`을 적으면 첫 작업의 모델 준비 시간(30초~1분)이 없어져요. 대신 메모리를 계속 써요.
- **추론 preset 고정하기**: LM Studio에서 만든 preset을 꼭 쓰게 하려면 `.env`에 `LLM_REQUIRED_PRESET=preset 이름`을 적어요. 그 preset이 모델의 기본 preset이 아니면 작업을 멈추고 알려 줘요.
- **그 밖의 설정**: `agent-server/.env.example`에 모든 설정과 기본값이 설명과 함께 있어요.

---

## 한 장 요약

```bash
# 1) 준비
brew install python node caddy git docker colima && colima start
# LM Studio 설치 → 한 번 실행 → 모델 하나 받기

# 2) 받기와 설정
git clone https://github.com/deokbae-worker/ihatediv.git && cd ihatediv
./scripts/setup.sh
open -e agent-server/.env      # GITHUB_TOKEN, DEVELOPMENT_MODEL 두 줄 적기
./scripts/setup.sh             # "🎉 설정 완료"가 나오면 끝

# 3) 쓰기
ihatediv on
ihatediv open
```
