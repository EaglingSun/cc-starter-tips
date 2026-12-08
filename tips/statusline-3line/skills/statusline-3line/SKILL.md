---
name: statusline-3line
description: Claude Code 아래 status line 을 3줄(작업 폴더 / 모델 · 컨텍스트 사용량(K) · 5h · 주간 · Fable 사용량 · 비용 / git 브랜치 · PR · 리셋 타이머)로 설치 · 확인 · 되돌린다. 사용자가 「status line 3줄로 설치해줘」 「상태줄 3줄로 바꿔줘」 「status line 제대로 됐는지 봐줘」 「status line 되돌려줘」 라고 할 때 쓴다.
---

# statusline-3line

설치 · 검증 · 되돌리기는 **이 SKILL.md 폴더 기준 `../../scripts/`** 의 스크립트로 한다. 팁 루트의 `scripts/` 이고 저장소 루트가 아니다 — 플러그인 캐시에는 팁 폴더만 복사된다.

| 요청 | 실행 |
|---|---|
| 설치 | `powershell -NoProfile -ExecutionPolicy Bypass -File "<이 폴더>/../../scripts/install.ps1"` |
| 확인만 | 같은 폴더의 `verify.ps1` |
| 되돌리기 | 같은 폴더의 `uninstall.ps1` |

- 인자 없이 실행한다. 대상은 `$env:CLAUDE_CONFIG_DIR`, 없으면 `~/.claude` 이고 출력 첫 줄 「대상 설정 폴더」에 나온다 — 그 줄을 사용자에게 그대로 보여 준다.
- 출력의 `PASS verify-N` / `FAIL …` 줄을 고치지 말고 그대로 보고한다. `FAIL` 이 하나라도 있으면 성공이라고 말하지 않는다.
- exit 2 는 「이 팁이 만든 파일이 아니라 건드리지 않음」이다 — 사용자에게 그 경로를 보여 주고 `-Force` 여부를 묻는다.
- `node` / `npm` 이 없다는 FAIL 이면 Node.js LTS 설치를 안내하고 멈춘다. 대신 설치하지 않는다.
- 설치는 팁 전용 ccstatusline 2.2.33(약 3MB)을 npm 으로 내려받는다. 전역 ccstatusline 은 설치 · 변경하지 않는다. `npm install 실패` 면 네트워크 · 프록시를 안내하고 멈춘다.
- 설치 · 되돌리기는 `settings.json` 의 `statusLine` 키 하나만 바꾼다. 다른 설정 파일을 직접 고치지 않는다.
- 끝나면 「status line 은 다음 갱신(최대 10초) 또는 Claude Code 재시작 뒤 3줄로 보인다」고 알려 준다.
