# <팁 이름> — <한 줄 소개>

<!-- tips/_template/README.md 사본. 아래 6개 절 헤더는 글자 그대로 둔다(check-tips 가 판정한다). -->

| 항목 | 값 |
|---|---|
| 종류 | 설정형 / mod형 |
| Node 필요 | 예 / 아니오 |
| 설치 경로 | A(스크립트) · B(marketplace) / B 만 |
| 소요 시간 | 약 N분 |

## 어떤 업무에

어떤 일을 할 때 쓰는 팁인지 한두 문단으로 쓴다.

## 무엇이 좋아졌나

수치가 있으면 원천(무엇으로 쟀나)과 함께 쓴다. 없으면 정성 서술로 쓰고 수치를 만들지 않는다.

## 어떻게 쓰나

설치 뒤 화면에서 무엇이 달라지는지 · 무엇을 입력하면 되는지.

## 설치

- 경로 A — 스크립트: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install.ps1`
- 경로 B — marketplace: `claude plugin install <팁 이름>@cc-starter-tips --scope user` → 열린 세션은 `/reload-plugins`

## 검증

`PASS …` 줄이 무엇을 확인하는지 쓴다. 하나라도 `FAIL` 이면 되돌리기로 원상복구한다.

## 되돌리기

- 경로 A: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\uninstall.ps1`
- 경로 B: `claude plugin uninstall <팁 이름>@cc-starter-tips`
