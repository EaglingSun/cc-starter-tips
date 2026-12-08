# statusline-3line — Claude Code status line 을 3줄로

| 항목 | 값 |
|---|---|
| 종류 | 설정형 |
| Node 필요 | 예 (팁 전용 ccstatusline 을 npm 으로 받는다) |
| 설치 경로 | A(스크립트) · B(marketplace) |
| 소요 시간 | 처음 설치 때 ccstatusline(약 3MB) 내려받기 + 수 초 · 다시 설치하면 수 초 |

## 어떤 업무에

Claude Code 로 개발 · 검증 작업을 길게 할 때 쓴다. 입력창 아래 status line 에 「지금 어느 폴더에서 · 어떤 모델로 · 컨텍스트가 얼마나 찼고 · 사용량 한도를 얼마나 썼고 · 어느 브랜치에서」 일하는지를 3줄로 늘 띄워 둔다.

## 무엇이 좋아졌나

- 컨텍스트 사용량이 토큰 수(K)와 색으로 보인다(300K 미만 초록 · 500K 미만 노랑 · 700K 미만 빨강 · 그 이상 밝은 빨강 — 1M 창의 30 · 50 · 70%). 응답이 흐려지기 전에 정리 · 새 세션 시점을 미리 잡을 수 있다.
- 5시간 · 주간 · Fable 주간 사용량과 각 리셋까지 남은 시간이 같은 화면에 있어, 긴 작업을 지금 시작할지 미룰지 바로 판단한다.
- 브랜치 · PR 이 3줄째에 있어 다른 브랜치에서 작업하는 실수를 줄인다.

수치로 잰 개선 효과는 아직 없다(정성 서술).

## 어떻게 쓰나

설치하면 status line 이 아래처럼 바뀐다(중립 샘플 입력으로 렌더링한 예 — 실제 값은 세션마다 다르다).

```text
cwd: C:\demo\project
Model: Opus 5.5 | Thinking: high | Ctx Used: 84K | 5h: 25.0% | Weekly: 40.0% | Weekly Fable: 3.0% | Cost: $1.23
⎇ no git | (no PR) | Reset: 5hr | Weekly Reset: 7d | Block: 0m
```

- 1줄: 작업 폴더
- 2줄: 모델 · 생각 수준 · 컨텍스트 사용량(K) · 5시간 / 주간 / Fable 주간 사용량 · 비용 · 토큰 합계(대화 기록이 쌓이면 표시)
- 컨텍스트 칸은 %가 아니라 토큰 수다. Claude Code 가 넘겨 주는 사용률(`used_percentage`)은 자동 압축 창(`/autocompact`, 기본 `auto` = 400K) 기준이라 1M 창 대비 사용량과 다르다. 기본 설정에서는 약 367K 에서 자동 압축되므로 초록 · 노랑까지만 보인다. 200K 창 모델(Sonnet 4.6 등)에서도 숫자는 맞고, 색 기준만 1M 기준이다.
- 3줄: git 브랜치 · PR · 5시간 리셋 · 주간 리셋까지 남은 시간 · 현재 5시간 블록 경과
- 따로 입력할 것은 없다. 설정은 `<설정 폴더>\cc-starter-tips\statusline-3line\ccstatusline-settings.json` 이다(ccstatusline 설정 형식).
- 사용량 칸(5h · Weekly · Weekly Fable · Reset)은 ccstatusline 의 내장 기능이다. Claude Code 가 status line 에 사용량 값을 넘겨 주면 그것을 쓰고, 넘겨 주지 않는 값(새 세션의 첫 응답 전 · Fable 주간 등)은 ccstatusline 이 로그인 정보(`<설정 폴더>\.credentials.json`)로 Anthropic 사용량 API 를 조회해 `%USERPROFILE%\.cache\ccstatusline\` 에 설정 폴더별로 3분간 캐시한다. 이 팁의 스크립트는 로그인 정보를 읽지 않는다.
- Weekly Fable 칸은 사용량 API 에 Fable 주간 한도가 있는 계정에서만 보이고, 없으면 칸이 사라진다.
- 5시간 한도가 없는 계정은 5h 칸이 늘 `0.0%` 이고, Reset · Block 은 API 값이 아니라 로컬 대화 기록으로 추정한 5시간 블록이다(ccstatusline 이 없는 한도를 0 으로 표시한다). 내 계정에 5시간 한도가 있는지는 Claude Code 에서 `/usage` 로 확인한다 — 「Current session」 줄이 없으면 이 경우다. 실측: 주간 · Fable 주간 한도만 있는 계정에서 `/usage` 의 27% · 0% 가 Weekly · Weekly Fable 칸과 일치했다.
- 이 팁은 ccstatusline **2.2.33 을 설치 폴더에 따로 받아** 쓴다. 2.2.19 는 5시간 창이 시작되기 전이면 리셋 타이머 때문에 캐시를 버리고 30초마다 사용량 API 를 다시 불러 `[Timeout]` · `[Rate limited]` 를 띄웠고(2.2.33 에서 고쳐짐), 전역에 다른 판이 깔려 있어도 서로 영향을 주지 않게 하려는 것이다.

`<설정 폴더>` = `CLAUDE_CONFIG_DIR` 환경 변수, 없으면 `%USERPROFILE%\.claude`.

## 설치

사전조건: Windows PowerShell 5.1 · Node.js(npm 포함). Node 가 없으면 설치 스크립트가 FAIL 을 내고 아무것도 바꾸지 않는다.

- 경로 A — 스크립트: 이 폴더에서 `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install.ps1`
- 경로 B — marketplace: `claude plugin install statusline-3line@cc-starter-tips --scope user` → 열린 세션은 `/reload-plugins` → Claude 에게 「status line 3줄로 설치해줘」

설치 스크립트가 하는 일(두 경로 같음):

1. 팁 전용 ccstatusline 2.2.33 을 `<설정 폴더>\cc-starter-tips\statusline-3line\engine\` 에 받는다(이미 같은 판이면 건너뜀). 전역 ccstatusline 은 설치 · 변경하지 않는다. 인터넷이 막힌 PC 는 미리 받아 둔 tgz 를 `-Package <tgz 경로>` 로 준다
2. 같은 폴더에 컨텍스트 사용량 위젯(`ccstatusline-ctx.ps1`)과 ccstatusline 설정을 놓는다
3. 첫 설치 때만 기존 `statusLine` 값을 `<설정 폴더>\cc-starter-tips\backup\statusline-3line.json` 에 남긴다
4. `<설정 폴더>\settings.json` 의 **`statusLine` 키 하나만** 바꾼다(`node "<엔진>" --config "<설정>"`). 다른 설정은 그대로 둔다
5. 끝에 검증(아래)을 돌린다

같은 폴더에 이 팁이 만들지 않은 파일이 있으면 덮지 않고 exit 2 로 멈춘다(`-Force` 로만 덮음).

## 검증

설치 끝에 자동으로 돌고, 따로 돌리려면 `scripts\verify.ps1`.

| 줄 | 확인하는 것 |
|---|---|
| `PASS verify-1` | 설치된 컨텍스트 위젯 명령이 샘플 입력에 `Ctx Used: 84K` 를 낸다 |
| `PASS verify-2` | 팁 전용 ccstatusline 이 설치된 설정으로 샘플 입력을 렌더링하고 `Ctx Used:` 가 들어 있다 |
| `PASS verify-3` | `settings.json` 의 `statusLine` 이 팁 전용 엔진과 설치된 설정을 가리킨다 |
| `PASS verify-4` | ccstatusline 설정 파일에 BOM 이 없다(BOM 이 있으면 ccstatusline 이 설정을 기본값으로 덮어쓴다) |

하나라도 `FAIL verify-N: <실제>` 가 나오면 성공이 아니다 — 메시지를 확인하고 되돌리기로 원상복구한다.

## 되돌리기

- 경로 A: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\uninstall.ps1`
- 경로 B: Claude 에게 「status line 되돌려줘」 → 그다음 `claude plugin uninstall statusline-3line@cc-starter-tips`. 플러그인 삭제만으로는 `settings.json` 이 돌아가지 않으므로 순서를 지킨다.

되돌리기는 `statusLine` 을 설치 전 값으로 복원한다(설치 전에 없던 키면 지운다). 설치 뒤에 직접 바꾼 `statusLine` 은 덮지 않는다. 팁 전용 엔진 폴더도 함께 지우고, 전역 ccstatusline 은 건드리지 않는다.
