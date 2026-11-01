// statusline-3line — Claude Code settings.json 의 statusLine 키 하나만 바꾼다.
// JSON.parse → 키 하나 교체 → 2칸 들여쓰기 · BOM 없음 · 임시 파일 뒤 이름 바꾸기. 다른 키는 그대로 둔다.
// (PowerShell 5.1 ConvertTo-Json 은 기본 -Depth 2 에서 잘리고 Set-Content -Encoding UTF8 은 BOM 을 붙여서 쓰지 않는다)
//
//   node merge-settings.mjs install   <settings.json> <backup.json> <ccstatusline 설정.json> <엔진 ccstatusline.js>
//   node merge-settings.mjs uninstall <settings.json> <backup.json> <ccstatusline 설정.json>
//   node merge-settings.mjs get       <settings.json>        → statusLine.command 한 줄 (없으면 exit 3)
//
// 「이 팁의 statusLine」 = command 에 --config "<이 팁 설정>" 이 들어 있음 — v0.1(전역 ccstatusline) · v0.2(팁 전용 엔진) 둘 다
// 종료: 0 성공 · 1 실패(파일은 건드리지 않음) · 3 get 대상 없음
import fs from "node:fs";
import path from "node:path";

const [cmd, settingsPath, backupPath, configPath, enginePath] = process.argv.slice(2);

function fail(message) {
  console.log(`FAIL merge-settings: ${message}`);
  process.exit(1);
}

function readJson(p) {
  let text = fs.readFileSync(p, "utf8");
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1);
  let value;
  try {
    value = JSON.parse(text);
  } catch (e) {
    fail(`${p} 를 JSON 으로 읽지 못했습니다 (${e.message}) — 파일을 고친 뒤 다시 실행하세요. 파일은 바꾸지 않았습니다`);
  }
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    fail(`${p} 의 맨 바깥이 { } 객체가 아닙니다 — 파일은 바꾸지 않았습니다`);
  }
  return value;
}

function writeJson(p, value) {
  fs.mkdirSync(path.dirname(p), { recursive: true });
  const tmp = `${p}.cc-starter-tips.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(value, null, 2) + "\n", "utf8");
  fs.renameSync(tmp, p);
}

const ourCommand = (cfg, engine) => `node "${engine}" --config "${cfg}"`;
const isOurs = (statusLine, cfg) =>
  statusLine !== null && typeof statusLine === "object" && typeof statusLine.command === "string" &&
  statusLine.command.includes(`--config "${cfg}"`);

function install() {
  const settings = fs.existsSync(settingsPath) ? readJson(settingsPath) : {};
  const has = Object.prototype.hasOwnProperty.call(settings, "statusLine");
  if (fs.existsSync(backupPath)) {
    console.log(`백업: 이미 있음 — 그대로 둠 ${backupPath}`);
  } else {
    // 이미 이 팁 값이면(백업만 지워진 경우) 그 값을 원본으로 남기지 않는다
    const backup = has && !isOurs(settings.statusLine, configPath)
      ? { original_absent: false, statusLine: settings.statusLine }
      : { original_absent: true };
    writeJson(backupPath, backup);
    console.log(`백업: ${backupPath}`);
  }
  settings.statusLine = { type: "command", command: ourCommand(configPath, enginePath), padding: 0, refreshInterval: 10 };
  writeJson(settingsPath, settings);
  console.log(`statusLine: ${settingsPath}`);
}

function uninstall() {
  if (!fs.existsSync(settingsPath)) {
    console.log(`settings.json 없음 — 되돌릴 statusLine 이 없습니다 ${settingsPath}`);
    return;
  }
  const settings = readJson(settingsPath);
  if (!isOurs(settings.statusLine, configPath)) {
    console.log("statusLine 이 이 팁 값이 아닙니다 — 설치 뒤 바뀐 값이라 그대로 둡니다");
    return;
  }
  const backup = fs.existsSync(backupPath) ? readJson(backupPath) : null;
  if (backup !== null && typeof backup.original_absent !== "boolean") {
    fail(`백업 형식이 다릅니다 (original_absent 없음) ${backupPath} — settings.json 은 바꾸지 않았습니다`);
  }
  if (backup !== null && backup.original_absent === false) {
    settings.statusLine = backup.statusLine;
    console.log("statusLine: 설치 전 값으로 복원");
  } else {
    delete settings.statusLine;
    console.log(backup === null ? "statusLine: 백업이 없어 키를 지움" : "statusLine: 설치 전에 없던 키라 지움");
  }
  writeJson(settingsPath, settings);
}

function get() {
  if (!fs.existsSync(settingsPath)) process.exit(3);
  const settings = readJson(settingsPath);
  const command = settings.statusLine && settings.statusLine.command;
  if (typeof command !== "string") process.exit(3);
  console.log(command);
}

if (cmd === "install" && settingsPath && backupPath && configPath && enginePath) install();
else if (cmd === "uninstall" && settingsPath && backupPath && configPath) uninstall();
else if (cmd === "get" && settingsPath) get();
else fail("사용법: install <settings.json> <backup.json> <설정.json> <엔진.js> · uninstall <settings.json> <backup.json> <설정.json> · get <settings.json>");
