# cc-starter-tips — Claude Code 시작 세팅 가이드 · 꿀팁 모음

> 작성 중(뼈대). 소개 3항목과 팁 목록은 팁을 넣으면서 채운다.

## 어떤 업무에

(작성 예정)

## 무엇이 좋아졌나

(작성 예정 — 수치는 원천에서 역산한 것만 쓴다)

## 어떻게 쓰나

(작성 예정)

## 팁 목록

| 팁 | 하는 일 | Node 필요 | 설치 경로 | 소요 시간 |
|---|---|---|---|---|
| [statusline-3line](tips/statusline-3line/) | status line 3줄 — 작업 폴더 / 모델 · 컨텍스트 사용량(K) · 5h · 주간 · Fable 사용량 · 비용 / 브랜치 · PR · 리셋 타이머 | 예 | A · B | 처음 ccstatusline(약 3MB) 내려받기 + 수 초 |
| [ctx-guard](tips/ctx-guard/) | 메인 세션 이미지 Read 3장 초과 시 막고, 컨텍스트 50% · 70% 에서 위임 · 새 세션 안내를 모델에게 붙인다(70% 는 화면 알림도) | 아니오 | B | 수 초 |

## 설치 — 두 가지 경로

- **경로 A — 스크립트**: 팁 폴더의 `scripts/install.ps1` 을 직접 실행한다(설정형 팁만).
- **경로 B — marketplace**: 압축을 푼 폴더를 로컬 marketplace 로 등록해 팁을 플러그인으로 설치한다.

```powershell
claude plugin marketplace add "<압축을 푼 cc-starter-tips 폴더>"
claude plugin install <팁 이름>@cc-starter-tips --scope user
# 이미 열린 세션에서는 /reload-plugins
```

압축을 푼 폴더는 marketplace 원천이므로 지우지 않는다. 팁별로 쓸 수 있는 경로는 위 표에 적는다.

## 팁 추가

[CONTRIBUTING.md](CONTRIBUTING.md) 의 절차를 따른다.

## 라이선스

[MIT](LICENSE)
