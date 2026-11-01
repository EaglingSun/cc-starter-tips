"""저장소 도구 시험 공통 — 임시 git 저장소에 scripts/ 사본을 두고 실행한다.

- 실제 저장소에는 누출 픽스처를 두지 않는다: 모든 케이스는 tmp_path 의 임시 저장소에서 돈다.
- 테스트 코드에 금지 패턴 리터럴을 쓰지 않는다(R1-08): 누출 문자열은 아래 함수가 런타임에 이어 붙인다.
- 비공개 금지어는 가짜 단어 + 임시 홈(USERPROFILE)의 denylist.txt 로만 시험한다.
"""
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FAKE_WORD = "zorblatt"
TIP_SECTIONS = ["## 어떤 업무에", "## 무엇이 좋아졌나", "## 어떻게 쓰나", "## 설치", "## 검증", "## 되돌리기"]


# --- 누출 문자열 (런타임 생성) -------------------------------------------------

def key_prefix() -> str:
    return "sk-" + "ant-"


def home_win(name: str = "someone") -> str:
    return "C:" + "\\" + "Users" + "\\" + name


def home_posix(name: str = "someone") -> str:
    return "/c/" + "Users/" + name


def email() -> str:
    return "someone" + "@" + "corp-mail" + ".kr"


def token_word() -> str:
    return "access" + "Token"


def slack_url() -> str:
    return "https://" + "acme-team" + ".slack" + ".com/archives/C1"


# --- 실행 ------------------------------------------------------------------------

def _env(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH" and not k.upper().startswith("GIT_")}
    env["PYTHONUTF8"] = "1"
    env["USERPROFILE"] = str(home)
    env["HOME"] = str(home)
    return env


def run(cmd, cwd: Path, home: Path, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=_env(home)
    )


def ps_file(script: Path, *args: str) -> list:
    return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *args]


class Repo:
    def __init__(self, path: Path, home: Path):
        self.path = path
        self.home = home

    def git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        r = run(["git", *args], self.path, self.home)
        if check and r.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} failed: {r.stdout}{r.stderr}")
        return r

    def write(self, rel: str, data) -> Path:
        p = self.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            p.write_bytes(data)
        else:
            p.write_bytes(data.encode("utf-8"))
        return p

    def add(self, *rels: str) -> None:
        self.git("add", "-f", "--", *rels)

    def commit(self, msg: str = "c") -> subprocess.CompletedProcess:
        return self.git("commit", "-m", msg, check=False)

    def deny(self, *lines: str) -> Path:
        f = self.home / ".cc-starter-tips" / "denylist.txt"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("".join(f"{x}\n" for x in lines), encoding="utf-8")
        return f

    def share(self, *args: str) -> subprocess.CompletedProcess:
        return run(ps_file(self.path / "scripts" / "check-share.ps1", *args), self.path, self.home)

    def tips(self, *args: str) -> subprocess.CompletedProcess:
        return run(ps_file(self.path / "scripts" / "check-tips.ps1", *args), self.path, self.home)

    def tip(self, name: str = "demo-tip", version: str = "0.1.0", sections=None, register: bool = True,
            row: bool = True, plugin_name=None) -> None:
        """구조가 맞는 팁 하나를 만들고 index 에 올린다 — 인자로 한 군데씩 깨뜨린다."""
        sections = TIP_SECTIONS if sections is None else sections
        self.write(f"tips/{name}/README.md", f"# {name}\n\n" + "".join(f"{s}\n\n내용\n\n" for s in sections))
        meta = {"name": plugin_name or name, "description": "demo"}
        if version is not None:
            meta["version"] = version
        import json
        self.write(f"tips/{name}/.claude-plugin/plugin.json", json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
        plugins = [{"name": name, "source": f"./tips/{name}", "description": "demo"}] if register else []
        self.write(".claude-plugin/marketplace.json", json.dumps(
            {"name": "cc-starter-tips", "owner": {"name": "cc-starter-tips"}, "plugins": plugins}, indent=2) + "\n")
        table = "| 팁 | 설명 |\n|---|---|\n" + (f"| [{name}](tips/{name}/) | demo |\n" if row else "")
        self.write("README.md", "# cc-starter-tips\n\n" + table)
        self.add(f"tips/{name}", ".claude-plugin/marketplace.json", "README.md")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    home = tmp_path / "home"
    home.mkdir()
    path = tmp_path / "work"
    path.mkdir()
    r = Repo(path, home)
    r.git("init", "-q")
    r.git("config", "user.name", "t")
    r.git("config", "user.email", "t@example.com")
    r.git("config", "core.autocrlf", "false")
    if SCRIPTS.is_dir():
        shutil.copytree(SCRIPTS, path / "scripts")
    return r
