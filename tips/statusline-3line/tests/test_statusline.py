"""statusline-3line 시험 — 설치 · 검증 · 되돌리기 스크립트와 files/ 원본.

실행: python -m pytest tips/statusline-3line/tests   (루트 pytest.ini 는 저장소 도구 시험만 기본 수집한다)
래퍼 패턴: powershell.exe -NoProfile -ExecutionPolicy Bypass -File <스크립트> -ConfigDir <임시 폴더>
실설정(~/.claude · ~/.config/ccstatusline)은 건드리지 않는다 — 모든 케이스가 tmp_path 아래 -ConfigDir 로 돌고,
USERPROFILE/HOME 도 tmp 로 바꿔 ccstatusline 의 홈 폴더 쓰기(캐시)를 격리한다.
"""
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
CTX_LITERAL = "Ctx Used: 42.0%"
PIN = "ccstatusline@2.2.19"

OTHER_KEYS = {
    "env": {"A": "1"},
    "permissions": {"allow": ["Bash(git status)"], "additionalDirectories": ["D:/work"]},
    "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo 1"}]}]},
    "한글키": "값",
    "model": "opus",
}
ORIGINAL_STATUSLINE = {"type": "command", "command": "echo original", "padding": 1}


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
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, env=env,
    )


@pytest.fixture(params=["plain", "공백 폴더/설정"])
def config_dir(tmp_path, request) -> Path:
    d = tmp_path / request.param
    d.mkdir(parents=True)
    return d


def install_dir(config_dir: Path) -> Path:
    return config_dir / "cc-starter-tips" / NAME


def installed_config(config_dir: Path) -> Path:
    return install_dir(config_dir) / "ccstatusline-settings.json"


def backup_file(config_dir: Path) -> Path:
    return config_dir / "cc-starter-tips" / "backup" / f"{NAME}.json"


def expected_statusline(config_dir: Path) -> dict:
    return {
        "type": "command",
        "command": f'ccstatusline --config "{installed_config(config_dir)}"',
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


# --- files/ 원본 ------------------------------------------------------------------------------

def test_template_has_one_ctx_placeholder_and_no_personal_widgets():
    text = (FILES / "ccstatusline-settings.template.json").read_text(encoding="utf-8")
    assert "fable" not in text.lower()
    cfg = json.loads(text)
    assert cfg["version"] == 3
    assert len(cfg["lines"]) == 3
    ws = widgets(cfg)
    assert {"25", "26"}.isdisjoint(w["id"] for w in ws)
    paths = [w["commandPath"] for w in ws if "commandPath" in w]
    assert paths == ["{{CTX_CMD}}"]
    assert "git-pr" not in [w["type"] for w in ws]


def test_template_has_no_widgets_needing_session_reset_time():
    # ccstatusline 2.2.19 는 reset-timer · block-timer 에 sessionResetAt 를 요구한다(dist USAGE_WIDGET_REQUIREMENTS).
    # 5시간 창이 시작 전이면 사용량 API 응답에 그 값이 없어 캐시를 버리고 30초마다 재조회 → [Timeout] · [Rate limited]
    cfg = read_json(FILES / "ccstatusline-settings.template.json")
    assert {"reset-timer", "block-timer"}.isdisjoint(w["type"] for w in widgets(cfg))


def test_usage_cells_render_from_cache_without_session_reset_time(config_dir, home):
    # 실물 재현: rate_limits 없는 입력(새 세션 첫 응답 전 · 사용량 헤더 없는 계정) + sessionResetAt 없는 신선한 캐시.
    # 설정 폴더에 로그인 정보가 없으므로 API 로 나가지 않는다 — 캐시를 받아들이면 값, 버리면 오류 칸.
    assert ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home)).returncode == 0
    cache = home / ".cache" / "ccstatusline"
    cache.mkdir(parents=True)
    (cache / "usage.json").write_text(json.dumps({
        "sessionUsage": 0, "weeklyUsage": 26, "weeklyResetAt": "2030-01-01T00:00:00+00:00",
        "weeklySonnetUsage": 0, "weeklyOpusUsage": 0, "extraUsageEnabled": False,
    }), encoding="utf-8")
    sample = read_json(FILES / "sample-input.json")
    sample.pop("rate_limits")
    stdin = home / "no-rate-limits.json"
    stdin.write_text(json.dumps(sample), encoding="utf-8")
    line = f'ccstatusline --config "{installed_config(config_dir)}" < "{stdin}"'
    r = subprocess.run(line, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=60, env=_env(home, CLAUDE_CONFIG_DIR=str(config_dir)))
    out = ANSI.sub("", r.stdout).replace(" ", " ")
    assert "Session: 0.0%" in out and "Weekly: 26.0%" in out, out
    for err in ("[Timeout]", "[Rate limited]", "[No credentials]", "[API Error]", "[Parse Error]"):
        assert err not in out, out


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
    text = json.dumps(sample)
    assert "Users" not in text


def test_ctx_widget_prints_expected_literal_for_sample(home):
    sample = (FILES / "sample-input.json").read_text(encoding="utf-8")
    r = subprocess.run(
        [str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(FILES / "ccstatusline-ctx.ps1")],
        input=sample, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env=_env(home),
    )
    assert r.returncode == 0, r.stderr
    assert ANSI.sub("", r.stdout).strip() == CTX_LITERAL
    assert "\x1b[33m" in r.stdout  # 30~50% = yellow


# --- 설치 ------------------------------------------------------------------------------------

def test_fresh_install_writes_statusline_and_passes_all_verify(config_dir, home):
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    for n in range(1, 5):
        assert f"PASS verify-{n}" in r.stdout, r.stdout
    settings = read_json(config_dir / "settings.json")
    assert settings == {"statusLine": expected_statusline(config_dir)}
    assert read_json(backup_file(config_dir)) == {"original_absent": True}


def test_install_renders_ctx_command_with_absolute_path(config_dir, home):
    assert ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home)).returncode == 0
    ctx = install_dir(config_dir) / "ccstatusline-ctx.ps1"
    assert ctx.read_bytes() == (FILES / "ccstatusline-ctx.ps1").read_bytes()
    cfg = read_json(installed_config(config_dir))
    template = read_json(FILES / "ccstatusline-settings.template.json")
    rendered = [w.get("commandPath") for w in widgets(cfg) if "commandPath" in w]
    assert rendered == [f'powershell -NoProfile -ExecutionPolicy Bypass -File "{ctx}"']
    for w in widgets(template):
        w.pop("commandPath", None)
    for w in widgets(cfg):
        w.pop("commandPath", None)
    assert cfg == template


def test_install_keeps_other_settings_and_backs_up_original(config_dir, home):
    write_settings(config_dir, {**OTHER_KEYS, "statusLine": ORIGINAL_STATUSLINE})
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    settings = read_json(config_dir / "settings.json")
    assert settings.pop("statusLine") == expected_statusline(config_dir)
    assert settings == OTHER_KEYS
    assert read_json(backup_file(config_dir)) == {"original_absent": False, "statusLine": ORIGINAL_STATUSLINE}


def test_reinstall_is_idempotent_and_backup_written_once(config_dir, home):
    write_settings(config_dir, {**OTHER_KEYS, "statusLine": ORIGINAL_STATUSLINE})
    assert ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home)).returncode == 0
    first = backup_file(config_dir).read_bytes()
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert backup_file(config_dir).read_bytes() == first
    assert read_json(config_dir / "settings.json")["statusLine"] == expected_statusline(config_dir)


def test_install_reads_settings_with_bom_and_writes_without(config_dir, home):
    write_settings(config_dir, OTHER_KEYS, bom=True)
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    settings = read_json(config_dir / "settings.json")
    settings.pop("statusLine")
    assert settings == OTHER_KEYS


def test_install_refuses_invalid_settings_json_and_leaves_it(config_dir, home):
    broken = b'{ "model": "opus", '
    (config_dir / "settings.json").write_bytes(broken)
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL" in r.stdout
    assert (config_dir / "settings.json").read_bytes() == broken


def test_install_uses_claude_config_dir_when_no_parameter(config_dir, home):
    r = ps("install.ps1", env=_env(home, CLAUDE_CONFIG_DIR=str(config_dir)))
    assert r.returncode == 0, r.stdout + r.stderr
    assert installed_config(config_dir).is_file()


def test_foreign_file_is_not_overwritten_without_force(config_dir, home):
    f = install_dir(config_dir) / "ccstatusline-ctx.ps1"
    f.parent.mkdir(parents=True)
    f.write_text("someone else's\n", encoding="utf-8")
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 2, r.stdout + r.stderr
    assert f.read_text(encoding="utf-8") == "someone else's\n"
    assert not (config_dir / "settings.json").exists()
    assert ps("install.ps1", "-ConfigDir", str(config_dir), "-Force", env=_env(home)).returncode == 0


def test_install_prints_installed_ccstatusline_version(config_dir, home):
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert re.search(r"ccstatusline \d+\.\d+\.\d+", r.stdout), r.stdout


def test_install_fails_without_node_and_touches_nothing(config_dir, home):
    path = os.pathsep.join([str(SYSTEM32), str(POWERSHELL.parent)])
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home, PATH=path))
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL" in r.stdout and "시작하기.md" in r.stdout
    assert not (config_dir / "settings.json").exists()
    assert not (config_dir / "cc-starter-tips").exists()


def test_install_runs_pinned_npm_install_when_ccstatusline_missing(tmp_path, home):
    node = shutil.which("node")
    assert node, "node 가 PATH 에 없다"
    fake = tmp_path / "fakebin"
    fake.mkdir()
    (fake / "npm.cmd").write_bytes(b'@echo %*> "%~dp0npm-args.txt"\r\n@exit /b 0\r\n')
    (fake / "npm.ps1").write_bytes(b"$args -join ' ' | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'npm-args.txt')\r\n")
    path = os.pathsep.join([str(fake), str(Path(node).parent), str(SYSTEM32), str(POWERSHELL.parent)])
    if shutil.which("ccstatusline", path=path):
        pytest.skip("node 폴더에 ccstatusline 이 같이 있다 — 미설치 상태를 만들 수 없음")
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    r = ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home, PATH=path))
    assert (fake / "npm-args.txt").read_text(encoding="utf-8", errors="replace").split() == ["i", "-g", PIN]
    # 가짜 npm 은 아무것도 설치하지 않는다 → 설치 뒤에도 없으면 FAIL, 설정은 그대로
    assert r.returncode == 1, r.stdout + r.stderr
    assert "FAIL" in r.stdout
    assert not (config_dir / "settings.json").exists()


@pytest.mark.parametrize("codepage", ["65001", "949"])
def test_install_works_under_console_codepage(tmp_path, home, codepage):
    config_dir = tmp_path / "공백 폴더" / "설정"
    config_dir.mkdir(parents=True)
    # cmd 는 \" 이스케이프를 모른다 — 명령줄을 문자열 그대로 넘긴다
    line = (f'cmd /d /c "chcp {codepage} >nul & "{POWERSHELL}" -NoProfile -ExecutionPolicy Bypass '
            f'-File "{SCRIPTS / "install.ps1"}" -ConfigDir "{config_dir}""')
    r = subprocess.run(line, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180, env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    for n in range(1, 5):
        assert f"PASS verify-{n}" in r.stdout, r.stdout


# --- 검증 ------------------------------------------------------------------------------------

def test_verify_fails_when_not_installed(config_dir, home):
    r = ps("verify.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 1
    assert "FAIL verify-1" in r.stdout


def test_verify_3_fails_when_statusline_points_elsewhere(config_dir, home):
    assert ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home)).returncode == 0
    write_settings(config_dir, {"statusLine": ORIGINAL_STATUSLINE})
    r = ps("verify.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 1
    assert "PASS verify-1" in r.stdout and "FAIL verify-3" in r.stdout


def test_verify_4_fails_when_config_has_bom(config_dir, home):
    assert ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home)).returncode == 0
    cfg = installed_config(config_dir)
    cfg.write_bytes(BOM + cfg.read_bytes())
    # verify-2 가 ccstatusline 을 돌리면 BOM 파일을 기본값으로 덮어쓴다 — 그 전에 판정해야 한다
    r = ps("verify.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 1
    assert "FAIL verify-4" in r.stdout


# --- 되돌리기 ---------------------------------------------------------------------------------

def test_uninstall_restores_original_statusline_and_keeps_others(config_dir, home):
    write_settings(config_dir, {**OTHER_KEYS, "statusLine": ORIGINAL_STATUSLINE})
    assert ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home)).returncode == 0
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert read_json(config_dir / "settings.json") == {**OTHER_KEYS, "statusLine": ORIGINAL_STATUSLINE}
    assert not (config_dir / "cc-starter-tips").exists()


def test_uninstall_deletes_key_when_original_absent(config_dir, home):
    write_settings(config_dir, OTHER_KEYS)
    assert ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home)).returncode == 0
    assert read_json(config_dir / "settings.json")["statusLine"] == expected_statusline(config_dir)
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir), env=_env(home))
    assert r.returncode == 0, r.stdout + r.stderr
    assert read_json(config_dir / "settings.json") == OTHER_KEYS


def test_uninstall_leaves_statusline_changed_after_install(config_dir, home):
    write_settings(config_dir, OTHER_KEYS)
    assert ps("install.ps1", "-ConfigDir", str(config_dir), env=_env(home)).returncode == 0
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
