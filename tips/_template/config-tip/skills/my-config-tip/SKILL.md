---
name: my-config-tip
description: <언제 쓰나 — 예: 사용자가 「○○ 설치해줘」 「○○ 되돌려줘」 「○○ 제대로 됐는지 봐줘」 라고 할 때>
---

# my-config-tip

설치 · 검증 · 되돌리기는 **이 SKILL.md 폴더 기준 `../../scripts/`** 의 스크립트로 한다. 팁 루트의 `scripts/` 이고 저장소 루트가 아니다 — 플러그인 캐시에는 팁 폴더만 복사된다.

| 요청 | 실행 |
|---|---|
| 설치 | `powershell -NoProfile -ExecutionPolicy Bypass -File "<이 폴더>/../../scripts/install.ps1"` |
| 확인만 | 같은 폴더의 `verify.ps1` |
| 되돌리기 | 같은 폴더의 `uninstall.ps1` |

- 출력의 `PASS …` / `FAIL …` 줄을 고치지 말고 그대로 보고한다. `FAIL` 이 하나라도 있으면 성공이라고 말하지 않는다.
- exit 2 는 「이 팁이 만든 파일이 아니라 건드리지 않음」이다 — 사용자에게 그 경로를 보여 주고 `-Force` 여부를 묻는다.
