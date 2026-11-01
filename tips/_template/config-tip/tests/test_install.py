"""my-config-tip 설치 스크립트 시험 — 설정형 팁 뼈대. 복사한 뒤 팁의 동작에 맞게 고친다.

실행: python -m pytest tips/<이름>/tests   (루트 pytest.ini 는 저장소 도구 시험만 기본 수집한다)
래퍼 패턴: powershell.exe -NoProfile -ExecutionPolicy Bypass -File <스크립트> -ConfigDir <임시 폴더>
실설정(~/.claude)은 건드리지 않는다 — 모든 케이스가 tmp_path 아래 -ConfigDir 로 돈다.
"""
import json
import os
import subprocess
from pathlib import Path

import pytest

TIP = Path(__file__).resolve().parents[1]
SCRIPTS = TIP / "scripts"
NAME = json.loads((TIP / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]


def _env(**extra):
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PSMODULEPATH", "CLAUDE_CONFIG_DIR")}
    env["PYTHONUTF8"] = "1"
    env.update(extra)
    return env


def ps(script: str, *args: str, env=None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPTS / script), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, env=env or _env(),
    )


@pytest.fixture(params=["plain", "공백 폴더/설정"])
def config_dir(tmp_path, request) -> Path:
    d = tmp_path / request.param
    d.mkdir(parents=True)
    return d


def installed(config_dir: Path) -> Path:
    return config_dir / "cc-starter-tips" / NAME / "hello.txt"


def test_install_places_file_and_verify_passes(config_dir):
    r = ps("install.ps1", "-ConfigDir", str(config_dir))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PASS verify-1" in r.stdout
    assert installed(config_dir).is_file()


def test_install_twice_is_idempotent(config_dir):
    assert ps("install.ps1", "-ConfigDir", str(config_dir)).returncode == 0
    r = ps("install.ps1", "-ConfigDir", str(config_dir))
    assert r.returncode == 0, r.stdout + r.stderr


def test_install_uses_claude_config_dir_when_no_parameter(config_dir):
    r = ps("install.ps1", env=_env(CLAUDE_CONFIG_DIR=str(config_dir)))
    assert r.returncode == 0, r.stdout + r.stderr
    assert installed(config_dir).is_file()


def test_foreign_file_is_not_overwritten_without_force(config_dir):
    f = installed(config_dir)
    f.parent.mkdir(parents=True)
    f.write_text("someone else's\n", encoding="utf-8")
    r = ps("install.ps1", "-ConfigDir", str(config_dir))
    assert r.returncode == 2, r.stdout + r.stderr
    assert f.read_text(encoding="utf-8") == "someone else's\n"
    assert ps("install.ps1", "-ConfigDir", str(config_dir), "-Force").returncode == 0


def test_verify_fails_when_not_installed(config_dir):
    r = ps("verify.ps1", "-ConfigDir", str(config_dir))
    assert r.returncode == 1
    assert "FAIL verify-1" in r.stdout


def test_uninstall_removes_what_install_made(config_dir):
    assert ps("install.ps1", "-ConfigDir", str(config_dir)).returncode == 0
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir))
    assert r.returncode == 0, r.stdout + r.stderr
    assert not installed(config_dir).parent.exists()


def test_uninstall_leaves_foreign_file(config_dir):
    f = installed(config_dir)
    f.parent.mkdir(parents=True)
    f.write_text("someone else's\n", encoding="utf-8")
    r = ps("uninstall.ps1", "-ConfigDir", str(config_dir))
    assert r.returncode == 2
    assert f.is_file()
