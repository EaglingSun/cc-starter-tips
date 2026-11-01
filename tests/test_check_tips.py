"""check-tips.ps1 시험 — 팁 구조 · 등록 · 버전 판정(플랜 Phase 1-5 · red-green (g)).

판정 원천은 index 내용이다. conftest Repo.tip() 이 구조가 맞는 팁을 만들고, 인자로 한 군데씩 깨뜨린다.
"""
import json

import pytest

from conftest import TIP_SECTIONS


def test_valid_tip_passes(repo):
    repo.tip()
    r = repo.tips()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "check-tips: 1 tips, 0 problems" in r.stdout


def test_zero_tips_passes(repo):
    repo.write(".claude-plugin/marketplace.json", json.dumps({"name": "cc-starter-tips", "plugins": []}) + "\n")
    repo.write("README.md", "# x\n")
    repo.add(".claude-plugin/marketplace.json", "README.md")
    r = repo.tips()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "check-tips: 0 tips, 0 problems" in r.stdout


def test_template_folder_is_not_a_tip(repo):
    repo.tip()
    repo.write("tips/_template/README.md", "# template without sections\n")
    repo.add("tips/_template")
    r = repo.tips()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "check-tips: 1 tips, 0 problems" in r.stdout


def test_missing_marketplace_file_fails(repo):
    repo.write("README.md", "# x\n")
    repo.add("README.md")
    r = repo.tips()
    assert r.returncode == 1
    assert "marketplace.json" in r.stdout


# --- (g) 필수 절 누락 ----------------------------------------------------------------

@pytest.mark.parametrize("missing", TIP_SECTIONS)
def test_g_missing_readme_section_fails(repo, missing):
    repo.tip(sections=[s for s in TIP_SECTIONS if s != missing])
    r = repo.tips()
    assert r.returncode == 1, r.stdout
    assert f"PROBLEM demo-tip: README missing section {missing}" in r.stdout
    assert "check-tips: 1 tips, 1 problems" in r.stdout


def test_g_section_must_be_a_header_line_not_body_text(repo):
    repo.tip(sections=TIP_SECTIONS[:-1] + ["본문에만 ## 되돌리기 라고 적음"])
    r = repo.tips()
    assert r.returncode == 1
    assert "README missing section ## 되돌리기" in r.stdout


def test_g_missing_readme_fails(repo):
    repo.tip()
    repo.git("rm", "-q", "--cached", "tips/demo-tip/README.md")
    r = repo.tips()
    assert r.returncode == 1
    assert "PROBLEM demo-tip: README.md missing" in r.stdout


# --- plugin.json --------------------------------------------------------------------

def test_plugin_name_must_equal_folder(repo):
    repo.tip(plugin_name="other-name")
    r = repo.tips()
    assert r.returncode == 1
    assert "PROBLEM demo-tip: plugin.json name" in r.stdout


def test_plugin_version_must_exist(repo):
    repo.tip(version=None)
    r = repo.tips()
    assert r.returncode == 1
    assert "PROBLEM demo-tip: plugin.json version missing" in r.stdout


# --- (g) 미등록 ----------------------------------------------------------------------

def test_g_tip_not_in_marketplace_fails(repo):
    repo.tip(register=False)
    r = repo.tips()
    assert r.returncode == 1
    assert "PROBLEM demo-tip: not registered in .claude-plugin/marketplace.json" in r.stdout


def test_marketplace_source_must_point_at_tip_folder(repo):
    repo.tip()
    m = {"name": "cc-starter-tips", "plugins": [{"name": "demo-tip", "source": "./elsewhere", "description": "d"}]}
    repo.write(".claude-plugin/marketplace.json", json.dumps(m) + "\n")
    repo.add(".claude-plugin/marketplace.json")
    r = repo.tips()
    assert r.returncode == 1
    assert "PROBLEM demo-tip: not registered in .claude-plugin/marketplace.json" in r.stdout


def test_marketplace_entry_without_folder_fails(repo):
    repo.tip()
    m = json.loads((repo.path / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    m["plugins"].append({"name": "ghost", "source": "./tips/ghost", "description": "d"})
    repo.write(".claude-plugin/marketplace.json", json.dumps(m) + "\n")
    repo.add(".claude-plugin/marketplace.json")
    r = repo.tips()
    assert r.returncode == 1
    assert "PROBLEM ghost: in marketplace.json but tips/ghost/ missing" in r.stdout


def test_root_readme_table_row_missing_fails(repo):
    repo.tip(row=False)
    r = repo.tips()
    assert r.returncode == 1
    assert "PROBLEM demo-tip: no row in root README.md table" in r.stdout


# --- (g) 버전 미변경 -------------------------------------------------------------------

def test_g_changed_tip_without_version_bump_fails_then_bump_passes(repo):
    repo.tip(version="0.1.0")
    assert repo.commit("tip").returncode == 0
    readme = repo.path / "tips/demo-tip/README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + "추가 줄\n", encoding="utf-8")
    repo.add("tips/demo-tip/README.md")
    r = repo.tips()
    assert r.returncode == 1, r.stdout
    assert "PROBLEM demo-tip: files changed but version 0.1.0 equals HEAD" in r.stdout
    repo.tip(version="0.1.1")
    r = repo.tips()
    assert r.returncode == 0, r.stdout + r.stderr


def test_unchanged_tip_after_head_passes(repo):
    repo.tip()
    assert repo.commit("tip").returncode == 0
    r = repo.tips()
    assert r.returncode == 0, r.stdout + r.stderr


def test_new_tip_after_head_passes_without_bump(repo):
    repo.write(".claude-plugin/marketplace.json", json.dumps({"name": "cc-starter-tips", "plugins": []}) + "\n")
    repo.write("README.md", "# x\n")
    repo.add(".claude-plugin/marketplace.json", "README.md")
    assert repo.commit("base").returncode == 0
    repo.tip()
    r = repo.tips()
    assert r.returncode == 0, r.stdout + r.stderr
