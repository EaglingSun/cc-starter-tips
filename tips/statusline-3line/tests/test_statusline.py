"""statusline-3line 시험 — 설치 · 검증 · 되돌리기 스크립트와 files/ 원본.

실행: python -m pytest tips/statusline-3line/tests   (루트 pytest.ini 는 저장소 도구 시험만 기본 수집한다)
래퍼 패턴: powershell.exe -NoProfile -ExecutionPolicy Bypass -File <스크립트> -ConfigDir <임시 폴더>
실설정(~/.claude · ~/.config/ccstatusline)과 전역 ccstatusline 은 건드리지 않는다 — 모든 케이스가 tmp_path 아래
-ConfigDir 로 돌고, USERPROFILE/HOME 도 tmp 로 바꿔 ccstatusline 의 홈 폴더 쓰기(캐시)를 격리한다.
팁 전용 엔진(ccstatusline@2.2.33)은 세션당 한 번 npm pack 한 tgz 를 -Package 로 넘겨 설치한다(오프라인 · 빠름).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

TIP = Path(__file__).resolve().parents[1]
SCRIPTS = TIP / "scripts"
FILES = TIP / "files"
NAME = json.loads((TIP / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]
SYSTEM32 = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
POWERSHELL = SYSTEM32 / "WindowsPowerShell" / "v1.0" / "powershell.exe"
BOM = b"\xef\xbb\xbf"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
CTX_LITERAL = "Ctx Used: 84K"
PIN_VERSION = "2.2.33"
PIN = f"ccstatusline@{PIN_VERSION}"
USAGE_ERRORS = ("[Timeout]", "[Rate limited]", "[No credentials]", "[API Error]", "[Parse Error]")

OTHER_KEYS = {
    "env": {"A": "1"},
    "permissions": {"allow": ["Bash(git status)"], "additionalDirectories": ["D:/work"]},
    "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo 1"}]}]},
    "한글키": "값",
    "model": "opus",
}
ORIGINAL_STATUSLINE = {"type": "command", "command": "echo original", "padding": 1}


@pytest.fixture(scope="session")
def pkg(tmp_path_factory) -> Path:
    # 오프라인 PC · 결함 주입 시험: 미리 만든 tgz 를 CC_STARTER_TIPS_ENGINE_TGZ 로 준다
    override = os.environ.get("CC_STARTER_TIPS_ENGINE_TGZ")
    if override:
        return Path(override)
    npm = shutil.which("npm")
    assert npm, "npm 이 PATH 에 없다"
    d = tmp_path_factory.mktemp("pkg")
    r = subprocess.run([npm, "pack", PIN, "--pack-destination", str(d)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    tgz = list(d.glob("ccstatusline-*.tgz"))
    assert len(tgz) == 1, list(d.iterdir())
    return tgz[0]


@pytest.fixture
def home(tmp_path) -> Path:
    h = tmp_path / "home"
    h.mkdir()
    return h


def _env(home: Path, **extra):
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PSMODULEPATH", "CLAUDE_CONFIG_DIR")}
    env["PYTHONUTF8"] = "1"
    env["USERPROFILE"] = str(home)
    env["HOME"] = str(home)
    env.update(extra)
    return env


def ps(script: str, *args: str, env) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPTS / script), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240, env=env,
    )


def install(*args: str, env, pkg: Path) -> subprocess.CompletedProcess:
    return ps("install.ps1", *args, "-Package", str(pkg), env=env)


def fake_npm_path(tmp_path: Path) -> tuple[Path, str]:
    """npm 을 부르면 인자만 적고 아무것도 설치하지 않는 가짜 npm 을 PATH 맨 앞에 둔다(node 는 진짜)."""
    node = shutil.which("node")
    assert node, "node 가 PATH 에 없다"
    fake = tmp_path / "fakebin"
    fake.mkdir()
    (fake / "npm.cmd").write_bytes(b'@echo %*> "%~dp0npm-args.txt"\r\n@exit /b 0\r\n')
    (fake / "npm.ps1").write_bytes(b"$args -join ' ' | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'npm-args.txt')\r\n")
    return fake, os.pathsep.join([str(fake), str(Path(node).parent), str(SYSTEM32), str(POWERSHELL.parent)])


@pytest.fixture(params=["plain", "공백 폴더/설정"])
def config_dir(tmp_path, request) -> Path:
    d = tmp_path / request.param
    d.mkdir(parents=True)
    return d


def install_dir(config_dir: Path) -> Path:
    return config_dir / "cc-starter-tips" / NAME


def installed_config(config_dir: Path) -> Path:
    return install_dir(config_dir) / "ccstatusline-settings.json"


def engine_js(config_dir: Path) -> Path:
    return install_dir(config_dir) / "engine" / "node_modules" / "ccstatusline" / "dist" / "ccstatusline.js"


def backup_file(config_dir: Path) -> Path:
    return config_dir / "cc-starter-tips" / "backup" / f"{NAME}.json"


def expected_statusline(config_dir: Path) -> dict:
    return {
        "type": "command",
        "command": f'node "{engine_js(config_dir)}" --config "{installed_config(config_dir)}"',
        "padding": 0,
        "refreshInterval": 10,
    }


def read_json(p: Path):
    raw = p.read_bytes()
    assert not raw.startswith(BOM), f"BOM: {p}"
    return json.loads(raw.decode("utf-8"))


def write_settings(config_dir: Path, data: dict, bom: bool = False):
    raw = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    (config_dir / "settings.json").write_bytes((BOM if bom else b"") + raw)


def widgets(cfg: dict):
    return [w for line in cfg["lines"] for w in line]


def render(config_dir: Path, home: Path, data: dict) -> str:
    stdin = home / "status-input.json"
    stdin.write_text(json.dumps(data), encoding="utf-8")
    line = f'node "{engine_js(config_dir)}" --config "{installed_config(config_dir)}" < "{stdin}"'
    r = subprocess.run(line, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=60, env=_env(home, CLAUDE_CONFIG_DIR=str(config_dir)))
    return ANSI.sub("", r.stdout).replace("\u00a0", " ")


# --- files/ 원본 ------------------------------------------------------------------------------

def test_template_has_one_ctx_placeholder_and_no_personal_scripts():
    text = (FILES / "ccstatusline-settings.template.json").read_text(encoding="utf-8")
    assert ".ps1" not in text and "credentials" not in text.lower()
    cfg = json.loads(text)
    assert cfg["version"] == 4  # ccstatusline 2.2.33 의 CURRENT_VERSION — 낮으면 첫 실행 때 파일을 다시 쓴다
    assert len(cfg["lines"]) == 3
    ws = widgets(cfg)
    assert [w["commandPath"] for w in ws if "commandPath" in w] == ["{{CTX_CMD}}"]
    assert "git-pr" not in [w["type"] for w in ws]


def test_template_has_fable_weekly_and_reset_timers():
    types = [w["type"] for w in widgets(read_json(FILES / "ccstatusline-settings.template.json"))]
    for t in ("session-usage", "weekly-usage", "fable-weekly-usage", "reset-timer", "weekly-reset-timer", "block-timer"):
        assert t in types, t


def test_template_separators_never_double_or_dangle():
    cfg = read_json(FILES / "ccstatusline-settings.template.json")
    for line in cfg["lines"]:
        types = [w["type"] for w in line]
        assert types[0] != "separator" and types[-1] != "separator", types
        for a, b in zip(types, types[1:]):
            assert not (a == b == "separator"), types


def test_ctx_widget_is_bom_and_ascii_only():
    raw = (FILES / "ccstatusline-ctx.ps1").read_bytes()
    assert raw.startswith(BOM)
    raw[len(BOM):].decode("ascii")
    assert f"cc-starter-tips:{NAME}".encode() in raw


def test_sample_input_is_neutral():
    sample = read_json(FILES / "sample-input.json")
    assert sample["context_window"]["used_percentage"] == 42
    assert sample["rate_limits"]["five_hour"]["used_percentage"] is not None
    assert sample["rate_limits"]["seven_day"]["used_percentage"] is not None
    assert "Users" not in json.dumps(sample)


def _run_ctx_widget(payload: str, home: Path) -> subprocess.CompletedProcess:
    r = subprocess.run(
        [str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(FILES / "ccstatusline-ctx.ps1")],
        input=payload, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env=_env(home),
    )
    assert r.returncode == 0, r.stderr
    return r


def test_ctx_widget_prints_expected_literal_for_sample(home):
    # 샘플은 current_usage 가 없다 → total_input_tokens(84,000) 를 K 로 표시
    r = _run_ctx_widget((FILES / "sample-input.json").read_text(encoding="utf-8"), home)
    assert ANSI.sub("", r.stdout).strip() == CTX_LITERAL
    assert "\x1b[32m" in r.stdout  # 300K 미만 = green


@pytest.mark.parametrize("tokens, text, color", [
    (140_494, "Ctx Used: 140K", "\x1b[32m"),
    (299_999, "Ctx Used: 299K", "\x1b[32m"),  # 내림 — 색 경계를 숫자가 먼저 넘지 않는다
    (300_000, "Ctx Used: 300K", "\x1b[33m"),
    (499_999, "Ctx Used: 499K", "\x1b[33m"),
    (500_000, "Ctx Used: 500K", "\x1b[31m"),
    (700_000, "Ctx Used: 700K", "\x1b[91m"),
])
def test_ctx_widget_shows_tokens_with_1m_thresholds_ignoring_used_percentage(home, tokens, text, color):
    # used_percentage 는 /autocompact 창(auto = 400K) 기준이라 쓰지 않는다 — 90 을 줘도 토큰 수로만 판정
    payload = json.dumps({"context_window": {
        "current_usage": {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": tokens},
        "used_percentage": 90, "context_window_size": 400000}})
    r = _run_ctx_widget(payload, home)
    assert ANSI.sub("", r.stdout).strip() == text
    assert color in r.stdout


def test_ctx_widget_prints_nothing_before_first_response(home):
    payload = json.dumps({"context_window": {"current_usage": None, "total_input_tokens": 0, "used_percentage": 0}})
    assert _run_ctx_widget(payload, home).stdout.strip() == ""


# --- 사용량 칸 (엔진 실물) --------------------------------------------------------------------

def test_usage_cells_render_from_cache_without_session_reset_time(config_dir, home, pkg):
    # 2.2.19 는 reset-timer · block-timer 가 sessionResetAt 를 요구해, 5시간 창이 시작 전이면 캐시를 버리고
    # 30초마다 사용량 API 를 재조회했다([Timeout] · [Rate limited]). 팁 전용 2.2.33 은 sessionUsage 로 대신한다.
    # 실물 재현: rate_limits 없는 입력 + sessionResetAt 없는 신선한 캐시(설정 폴더별 usage-<해시>.json).
    # 설정 폴더에 로그인 정보가 없으므로 API 로 나가지 않는다 — 캐시를 받아들이면 값, 버리면 오류 칸.
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    cache = home / ".cache" / "ccstatusline"
    cache.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(str(config_dir).encode("utf-8")).hexdigest()[:16]
    (cache / f"usage-{key}.json").write_text(json.dumps({
        "sessionUsage": 0, "weeklyUsage": 26, "weeklyResetAt": "2030-01-01T00:00:00+00:00", "fableUsage": 3,
    }), encoding="utf-8")
    sample = read_json(FILES / "sample-input.json")
    sample.pop("rate_limits")
    out = render(config_dir, home, sample)
    assert "5h: 0.0%" in out and "Weekly: 26.0%" in out, out
    assert re.search(r"Fable[^|]*3(\.0)?%", out), out
    for err in USAGE_ERRORS:
        assert err not in out, out


# --- 설치 ------------------------------------------------------------------------------------

def test_fresh_install_writes_statusline_and_passes_all_verify(config_dir, home, pkg):
    r = install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg)
    assert r.returncode == 0, r.stdout + r.stderr
    for n in range(1, 5):
        assert f"PASS verify-{n}" in r.stdout, r.stdout
    assert read_json(config_dir / "settings.json") == {"statusLine": expected_statusline(config_dir)}
    assert read_json(backup_file(config_dir)) == {"original_absent": True}
    assert engine_js(config_dir).is_file()


def test_install_renders_ctx_command_with_absolute_path(config_dir, home, pkg):
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    ctx = install_dir(config_dir) / "ccstatusline-ctx.ps1"
    assert ctx.read_bytes() == (FILES / "ccstatusline-ctx.ps1").read_bytes()
    cfg = read_json(installed_config(config_dir))
    template = read_json(FILES / "ccstatusline-settings.template.json")
    rendered = [w.get("commandPath") for w in widgets(cfg) if "commandPath" in w]
    assert rendered == [f'powershell -NoProfile -ExecutionPolicy Bypass -File "{ctx}"']
    for w in widgets(template) + widgets(cfg):
        w.pop("commandPath", None)
    assert cfg == template


def test_install_keeps_other_settings_and_backs_up_original(config_dir, home, pkg):
    write_settings(config_dir, {**OTHER_KEYS, "statusLine": ORIGINAL_STATUSLINE})
    r = install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg)
    assert r.returncode == 0, r.stdout + r.stderr
    settings = read_json(config_dir / "settings.json")
    assert settings.pop("statusLine") == expected_statusline(config_dir)
    assert settings == OTHER_KEYS
    assert read_json(backup_file(config_dir)) == {"original_absent": False, "statusLine": ORIGINAL_STATUSLINE}


def test_reinstall_is_idempotent_and_backup_written_once(config_dir, home, pkg):
    write_settings(config_dir, {**OTHER_KEYS, "statusLine": ORIGINAL_STATUSLINE})
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    first = backup_file(config_dir).read_bytes()
    r = install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg)
    assert r.returncode == 0, r.stdout + r.stderr
    assert backup_file(config_dir).read_bytes() == first
    assert read_json(config_dir / "settings.json")["statusLine"] == expected_statusline(config_dir)


def test_reinstall_does_not_download_engine_again(tmp_path, home, pkg):
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    fake, path = fake_npm_path(tmp_path)
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home, PATH=path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (fake / "npm-args.txt").exists()


def test_install_downloads_pinned_engine_into_install_folder_not_global(tmp_path, home):
    fake, path = fake_npm_path(tmp_path)
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home, PATH=path))
    args = (fake / "npm-args.txt").read_text(encoding="utf-8", errors="replace")
    assert PIN in args.split() and "--prefix" in args.split(), args
    assert str(install_dir(config_dir) / "engine") in args, args
    assert "-g" not in args.split() and "--global" not in args.split(), args
    # 가짜 npm 은 아무것도 설치하지 않는다 → 엔진이 없으면 FAIL, 설정은 그대로
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL" in r.stdout
    assert not (config_dir / "settings.json").exists()


def test_install_reads_settings_with_bom_and_writes_without(config_dir, home, pkg):
    write_settings(config_dir, OTHER_KEYS, bom=True)
    r = install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg)
    assert r.returncode == 0, r.stdout + r.stderr
    settings = read_json(config_dir / "settings.json")
    settings.pop("statusLine")
    assert settings == OTHER_KEYS


def test_install_refuses_invalid_settings_json_and_leaves_it(config_dir, home, pkg):
    broken = b'{ "model": "opus", '
    (config_dir / "settings.json").write_bytes(broken)
    r = install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL" in r.stdout
    assert (config_dir / "settings.json").read_bytes() == broken


def test_install_uses_claude_config_dir_when_no_parameter(config_dir, home, pkg):
    r = install(env=_env(home, CLAUDE_CONFIG_DIR=str(config_dir)), pkg=pkg)
    assert r.returncode == 0, r.stdout + r.stderr
    assert installed_config(config_dir).is_file()


def test_foreign_file_is_not_overwritten_without_force(config_dir, home, pkg):
    f = install_dir(config_dir) / "ccstatusline-ctx.ps1"
    f.parent.mkdir(parents=True)
    f.write_text("someone else's\n", encoding="utf-8")
    r = install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg)
    assert r.returncode == 2, r.stdout + r.stderr
    assert f.read_text(encoding="utf-8") == "someone else's\n"
    assert not (config_dir / "settings.json").exists()
    assert install("-ConfigDir", str(config_dir), "-Force", env=_env(home), pkg=pkg).returncode == 0


def test_install_prints_engine_version(config_dir, home, pkg):
    r = install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg)
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"ccstatusline {PIN_VERSION}" in r.stdout, r.stdout


def test_install_fails_without_node_and_touches_nothing(config_dir, home, pkg):
    path = os.pathsep.join([str(SYSTEM32), str(POWERSHELL.parent)])
    r = install("-ConfigDir", str(config_dir), env=_env(home, PATH=path), pkg=pkg)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL" in r.stdout and "시작하기.md" in r.stdout
    assert not (config_dir / "settings.json").exists()
    assert not (config_dir / "cc-starter-tips").exists()


@pytest.mark.parametrize("codepage", ["65001", "949"])
def test_install_works_under_console_codepage(tmp_path, home, pkg, codepage):
    config_dir = tmp_path / "공백 폴더" / "설정"
    config_dir.mkdir(parents=True)
    # cmd 는 \" 이스케이프를 모른다 — 명령줄을 문자열 그대로 넘긴다
    line = (f'cmd /d /c "chcp {codepage} >nul & "{POWERSHELL}" -NoProfile -ExecutionPolicy Bypass '
            f'-File "{SCRIPTS / "install.ps1"}" -ConfigDir "{config_dir}" -Package "{pkg}""')
    r = subprocess.run(line, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240, env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    for n in range(1, 5):
        assert f"PASS verify-{n}" in r.stdout, r.stdout


# --- 검증 ------------------------------------------------------------------------------------

def test_verify_fails_when_not_installed(config_dir, home):
    r = ps("verify.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 1
    assert "FAIL verify-1" in r.stdout


def test_verify_2_fails_when_engine_missing(config_dir, home, pkg):
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    shutil.rmtree(install_dir(config_dir) / "engine")
    r = ps("verify.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 1
    assert "PASS verify-1" in r.stdout and "FAIL verify-2" in r.stdout


def test_verify_3_fails_when_statusline_points_elsewhere(config_dir, home, pkg):
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    write_settings(config_dir, {"statusLine": ORIGINAL_STATUSLINE})
    r = ps("verify.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 1
    assert "PASS verify-1" in r.stdout and "FAIL verify-3" in r.stdout


def test_verify_4_fails_when_config_has_bom(config_dir, home, pkg):
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    cfg = installed_config(config_dir)
    cfg.write_bytes(BOM + cfg.read_bytes())
    # verify-2 가 ccstatusline 을 돌리면 BOM 파일을 기본값으로 덮어쓴다 — 그 전에 판정해야 한다
    r = ps("verify.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 1
    assert "FAIL verify-4" in r.stdout


# --- 되돌리기 ---------------------------------------------------------------------------------

def test_uninstall_restores_original_statusline_and_keeps_others(config_dir, home, pkg):
    write_settings(config_dir, {**OTHER_KEYS, "statusLine": ORIGINAL_STATUSLINE})
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert read_json(config_dir / "settings.json") == {**OTHER_KEYS, "statusLine": ORIGINAL_STATUSLINE}
    assert not (config_dir / "cc-starter-tips").exists()


def test_uninstall_deletes_key_when_original_absent(config_dir, home, pkg):
    write_settings(config_dir, OTHER_KEYS)
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    assert read_json(config_dir / "settings.json")["statusLine"] == expected_statusline(config_dir)
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert read_json(config_dir / "settings.json") == OTHER_KEYS


def test_uninstall_recognizes_v010_statusline(config_dir, home):
    # v0.1.0 은 전역 ccstatusline 을 불렀다(ccstatusline --config "<설정>"). 그 설치본도 되돌릴 수 있어야 한다.
    d = install_dir(config_dir)
    d.mkdir(parents=True)
    shutil.copyfile(FILES / "ccstatusline-ctx.ps1", d / "ccstatusline-ctx.ps1")
    v010 = {"type": "command", "command": f'ccstatusline --config "{installed_config(config_dir)}"',
            "padding": 0, "refreshInterval": 10}
    write_settings(config_dir, {**OTHER_KEYS, "statusLine": v010})
    backup_file(config_dir).parent.mkdir(parents=True)
    backup_file(config_dir).write_text(json.dumps({"original_absent": False, "statusLine": ORIGINAL_STATUSLINE}), encoding="utf-8")
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert read_json(config_dir / "settings.json") == {**OTHER_KEYS, "statusLine": ORIGINAL_STATUSLINE}
    assert not (config_dir / "cc-starter-tips").exists()


def test_uninstall_leaves_statusline_changed_after_install(config_dir, home, pkg):
    write_settings(config_dir, OTHER_KEYS)
    assert install("-ConfigDir", str(config_dir), env=_env(home), pkg=pkg).returncode == 0
    assert read_json(backup_file(config_dir)) == {"original_absent": True}
    mine = {"type": "command", "command": "echo mine-later"}
    write_settings(config_dir, {**OTHER_KEYS, "statusLine": mine})
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert read_json(config_dir / "settings.json") == {**OTHER_KEYS, "statusLine": mine}
    assert not install_dir(config_dir).exists()


def test_uninstall_leaves_foreign_file(config_dir, home):
    f = install_dir(config_dir) / "ccstatusline-ctx.ps1"
    f.parent.mkdir(parents=True)
    f.write_text("someone else's\n", encoding="utf-8")
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 2
    assert f.is_file()


def test_uninstall_when_nothing_installed_is_noop(config_dir, home):
    write_settings(config_dir, OTHER_KEYS)
    before = (config_dir / "settings.json").read_bytes()
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert (config_dir / "settings.json").read_bytes() == before
