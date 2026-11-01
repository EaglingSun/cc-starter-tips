// statusline-3line — ccstatusline 설정 템플릿의 {{CTX_CMD}} 자리표시를 ctx 위젯 실행 명령으로 바꿔 쓴다.
// 경로에 \ 와 " 가 들어가므로 문자열 치환이 아니라 JSON 값으로 넣는다. 출력은 BOM 없음
// (BOM 이 붙으면 ccstatusline 이 설정을 settings.bak.json 으로 옮기고 기본값으로 덮어쓴다).
//
//   node render-config.mjs <template.json> <out.json> <ccstatusline-ctx.ps1 절대경로>
//
// 종료: 0 성공 · 1 실패(out 은 쓰지 않음)
import fs from "node:fs";
import path from "node:path";

const PLACEHOLDER = "{{CTX_CMD}}";
const [templatePath, outPath, ctxPath] = process.argv.slice(2);

function fail(message) {
  console.log(`FAIL render-config: ${message}`);
  process.exit(1);
}

if (!templatePath || !outPath || !ctxPath) fail("사용법: <template.json> <out.json> <ccstatusline-ctx.ps1>");

let text = fs.readFileSync(templatePath, "utf8");
if (text.charCodeAt(0) === 0xfeff) text = text.slice(1);
const config = JSON.parse(text);

let replaced = 0;
for (const line of config.lines ?? []) {
  for (const widget of line) {
    if (widget.commandPath === PLACEHOLDER) {
      widget.commandPath = `powershell -NoProfile -ExecutionPolicy Bypass -File "${ctxPath}"`;
      replaced++;
    }
  }
}
if (replaced !== 1) fail(`${templatePath} 의 ${PLACEHOLDER} 가 ${replaced}개입니다 (1개여야 함)`);

fs.mkdirSync(path.dirname(outPath), { recursive: true });
const tmp = `${outPath}.cc-starter-tips.tmp`;
fs.writeFileSync(tmp, JSON.stringify(config, null, 2) + "\n", "utf8");
fs.renameSync(tmp, outPath);
console.log(`설정: ${outPath}`);
