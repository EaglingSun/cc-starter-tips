# 팁 추가 절차

팁 하나 = `tips/<이름>/` 폴더 하나 = 플러그인 하나. 아래 순서 그대로 한다.

1. `tips/_template/<config-tip|mod-tip>` 을 `tips/<새이름>/` 로 복사하고, `tips/_template/README.md` 를 그 안에 복사한다.
   - 설정형(파일 · 설정을 설치하는 팁) = `config-tip` · mod형(Claude Code 엔진 훅으로 동작하는 팁) = `mod-tip`
   - 복사본 안의 이름 `my-config-tip` / `my-mod-tip` 을 새 이름으로 바꾼다(폴더 · `plugin.json` 의 `name` · 스크립트 · 타입 키).
2. README 필수 절 6개를 쓴다 — `## 어떤 업무에` · `## 무엇이 좋아졌나` · `## 어떻게 쓰나` · `## 설치` · `## 검증` · `## 되돌리기`(헤더 줄 그대로, `check-tips` 가 글자로 판정).
   - 「무엇이 좋아졌나」는 수치가 있으면 원천과 함께, 없으면 정성 서술로 쓴다. 수치를 만들지 않는다.
   - 팁 README · 문서에 금지 패턴 리터럴(키 접두 · 실제 홈 경로 · 실제 이메일)을 직접 쓰지 않는다. 설명이 필요하면 자리표시(`<키>` · `C:\Users\<이름>`)로 쓴다.
3. 구현하고 `verify`(설정형) 또는 `claude plugin test`(mod형)를 PASS 시킨다.
   - 설정형: 팁 스크립트는 팁 폴더 안 파일만 참조한다. 플러그인 캐시에는 팁 폴더만 복사되므로 저장소 루트 `scripts/` 를 부르지 않는다.
   - 사용자 PC 에 놓는 파일은 전부 `$K\cc-starter-tips\<팁>\` 아래(`$K` = `$env:CLAUDE_CONFIG_DIR`, 없으면 `~/.claude`).
4. `plugin.json` 의 `version` 을 올리고, `.claude-plugin/marketplace.json` 에 `{ "name": "<새이름>", "source": "./tips/<새이름>", "description": "…" }` 를 등록하고, 루트 README 「팁 목록」 표에 `tips/<새이름>/` 를 가리키는 행을 1개 넣는다.
5. `git add <경로>` 로 내 파일만 올린 뒤 커밋한다 — pre-commit 이 `check-share` · `check-tips` 를 돌린다.
6. 배포가 필요하면 `scripts/build-zip.ps1` 을 돌린다.

## 처음 한 번 — 검사 장치 켜기

```powershell
git config core.hooksPath scripts/hooks
```

- pre-commit = `check-share`(index 전체 · 개인 경로 · 키 · 토큰 · 이메일 · 비공개 금지어) → `check-tips`(구조 · 등록 · 버전). 하나라도 실패하면 커밋이 막힌다.
- 비공개 금지어는 저장소 **밖** `%USERPROFILE%\.cc-starter-tips\denylist.txt` 에 둔다(한 줄 한 단어 · `#` 주석). 목록을 저장소에 넣으면 그 자체가 유출이다. 파일이 없으면 기본 모드는 경고를 내고 일반 패턴만 본다.
- 관리자 사본은 strict 로 돌린다: `git config cc-starter-tips.strict true` — 금지어 파일이 없거나 비면 커밋이 막힌다.
- 다른 기여자 PC 는 기본 모드여도 된다. **최종 관문은 `build-zip`(항상 strict)** 이다.
- 이미지 · 바이너리는 글자 검사가 안 된다. strict 에서는 `scripts/reviewed-images.txt` 에 sha256 이 있어야 통과한다(눈으로 확인한 뒤 등록).

## 저장소 도구 시험

```powershell
python -m pytest
```

`tests/` 의 시험은 임시 git 저장소를 만들어 돈다 — 실제 저장소에 누출 픽스처를 두지 않는다. 시험 코드에도 금지 패턴 리터럴을 쓰지 않는다(문자열 이어 붙이기로 런타임 생성).
