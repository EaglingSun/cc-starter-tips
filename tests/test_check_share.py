"""check-share.ps1 시험 — 공개 전 검사(플랜 Phase 1-4 · red-green (a)~(f) · (h)).

검사 대상은 작업 트리가 아니라 index 내용이다. 누출 문자열은 conftest 함수로 런타임에 만든다.
"""
import shutil
from pathlib import Path

import pytest

from conftest import FAKE_WORD, email, home_posix, home_win, key_prefix, ps_file, run, sha256, slack_url, token_word

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


# --- (a) 일반 패턴 ------------------------------------------------------------------

def test_a_key_prefix_staged_hits_with_path_and_line(repo):
    repo.write("notes/leak.md", "first line\nkey " + key_prefix() + "abc123\n")
    repo.add("notes/leak.md")
    r = repo.share()
    assert r.returncode == 1, r.stdout + r.stderr
    assert "HIT notes/leak.md:2 anthropic-key" in r.stdout
    assert "check-share: scanned 1 files, 1 hits" in r.stdout


@pytest.mark.parametrize("make, rule", [
    (home_win, "home-path"),
    (lambda: home_win("someone").replace("\\", "\\\\"), "home-path"),
    (lambda: home_win("someone").replace("\\", "/"), "home-path"),
    (home_posix, "home-path"),
    (email, "email"),
    (token_word, "token"),
    (lambda: "refresh" + "_token", "token"),
    (slack_url, "workspace-url"),
    (lambda: "https://www." + "notion" + ".so/acme/Page-1", "workspace-url"),
])
def test_a_each_general_rule_hits(repo, make, rule):
    repo.write("a.md", "x " + make() + " y\n")
    repo.add("a.md")
    r = repo.share()
    assert r.returncode == 1, r.stdout + r.stderr
    assert f"HIT a.md:1 {rule}" in r.stdout


@pytest.mark.parametrize("text", [
    "C:" + "\\Users\\" + "<이름>\\.claude",
    "C:" + "\\Users\\" + "%USERNAME%\\.claude",
    "C:" + "\\Users\\" + "$env:USERNAME",
    "/c/" + "Users/" + "<name>/.claude",
    "$env:USERPROFILE\\.claude",
])
def test_a_placeholders_are_allowed(repo, text):
    repo.write("a.md", text + "\n")
    repo.add("a.md")
    r = repo.share()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "check-share: scanned 1 files, 0 hits" in r.stdout


def test_a_credentials_file_itself_hits(repo):
    repo.write("cfg/.credentials.json", "{}\n")
    repo.add("cfg/.credentials.json")
    r = repo.share()
    assert r.returncode == 1
    assert "HIT cfg/.credentials.json:0 credentials-file" in r.stdout


# --- (b) 한글 경로 ------------------------------------------------------------------

def test_b_korean_path_is_read_and_reported(repo):
    repo.write("폴더/유출 메모.md", key_prefix() + "x\n")
    repo.add("폴더/유출 메모.md")
    r = repo.share()
    assert r.returncode == 1, r.stdout + r.stderr
    assert "HIT 폴더/유출 메모.md:1 anthropic-key" in r.stdout


# --- (c) 비공개 금지어 · strict ------------------------------------------------------

def test_c_private_word_hits_without_echoing_the_word(repo):
    repo.deny("# comment", "", FAKE_WORD)
    repo.write("doc.md", "line1\nhello Zorblatt team\n")
    repo.add("doc.md")
    r = repo.share()
    assert r.returncode == 1, r.stdout + r.stderr
    assert "HIT doc.md:2 private#1" in r.stdout
    assert FAKE_WORD not in (r.stdout + r.stderr).lower()


def test_c_private_word_in_path_is_masked(repo):
    repo.deny(FAKE_WORD)
    repo.write(f"{FAKE_WORD}-notes.md", "clean\n")
    repo.add(f"{FAKE_WORD}-notes.md")
    r = repo.share()
    assert r.returncode == 1, r.stdout + r.stderr
    assert "private#1" in r.stdout
    assert FAKE_WORD not in (r.stdout + r.stderr).lower()


def test_c_strict_without_denylist_fails(repo):
    repo.write("a.md", "clean\n")
    repo.add("a.md")
    r = repo.share("-Strict")
    assert r.returncode == 1
    assert "denylist" in (r.stdout + r.stderr)


def test_c_strict_with_comment_only_denylist_fails(repo):
    repo.deny("# only comments", "")
    repo.write("a.md", "clean\n")
    repo.add("a.md")
    r = repo.share("-Strict")
    assert r.returncode == 1


def test_c_default_without_denylist_warns_on_stderr_and_passes(repo):
    repo.write("a.md", "clean\n")
    repo.add("a.md")
    r = repo.share()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARN private denylist missing" in r.stderr
    assert "check-share: scanned 1 files, 0 hits" in r.stdout


def test_c_deny_file_parameter_overrides_home(repo, tmp_path):
    f = tmp_path / "other-deny.txt"
    f.write_text(FAKE_WORD + "\n", encoding="utf-8")
    repo.write("a.md", FAKE_WORD + "\n")
    repo.add("a.md")
    r = repo.share("-DenyFile", str(f))
    assert r.returncode == 1
    assert "HIT a.md:1 private#1" in r.stdout


# --- (d) index 기반 ------------------------------------------------------------------

def test_d_staged_leak_still_hits_after_worktree_delete(repo):
    p = repo.write("leak.md", key_prefix() + "x\n")
    repo.add("leak.md")
    p.unlink()
    r = repo.share()
    assert r.returncode == 1
    assert "HIT leak.md:1 anthropic-key" in r.stdout


def test_d_unstaged_worktree_leak_is_not_what_gets_committed(repo):
    p = repo.write("a.md", "clean\n")
    repo.add("a.md")
    p.write_text(key_prefix() + "x\n", encoding="utf-8")
    r = repo.share()
    assert r.returncode == 0, r.stdout


# --- (e) 이미지 · 바이너리 ------------------------------------------------------------

def test_e_unreviewed_image_fails_in_strict(repo):
    repo.deny(FAKE_WORD)
    repo.write("img/shot.png", PNG)
    repo.add("img/shot.png")
    r = repo.share("-Strict")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "HIT img/shot.png:0 unreviewed-image" in r.stdout


def test_e_reviewed_image_passes_in_strict(repo):
    repo.deny(FAKE_WORD)
    repo.write("img/shot.png", PNG)
    repo.write("scripts/reviewed-images.txt", "# sha256\n" + sha256(PNG) + "\n")
    repo.add("img/shot.png", "scripts/reviewed-images.txt")
    r = repo.share("-Strict")
    assert r.returncode == 0, r.stdout + r.stderr


def test_e_image_is_not_blocking_in_default_mode(repo):
    repo.write("img/shot.png", PNG)
    repo.add("img/shot.png")
    r = repo.share()
    assert r.returncode == 0, r.stdout + r.stderr


def test_e_unreviewed_non_image_binary_fails_in_strict(repo):
    repo.deny(FAKE_WORD)
    repo.write("data/blob.bin", b"abc\x00def")
    repo.add("data/blob.bin")
    r = repo.share("-Strict")
    assert r.returncode == 1
    assert "HIT data/blob.bin:0 unreviewed-binary" in r.stdout


# --- (f) 대상 0개 --------------------------------------------------------------------

def test_f_empty_index_fails(repo):
    r = repo.share()
    assert r.returncode == 1
    assert "no files" in (r.stdout + r.stderr)


def test_f_empty_folder_mode_fails(repo, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    r = repo.share("-Path", str(empty))
    assert r.returncode == 1
    assert "no files" in (r.stdout + r.stderr)


# --- (h) 오탐 방지 · 문서 리터럴 -------------------------------------------------------

def test_h_npm_version_and_example_com_are_not_hits(repo):
    repo.write("README.md", "npm i -g ccstatusline@2.2.19\nmail someone@example.com\n")
    repo.add("README.md")
    r = repo.share()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "HIT" not in r.stdout


def test_h_key_prefix_literal_in_readme_hits(repo):
    repo.write("README.md", "# 팁\n\n키는 " + key_prefix() + " 로 시작한다\n")
    repo.add("README.md")
    r = repo.share()
    assert r.returncode == 1
    assert "HIT README.md:3 anthropic-key" in r.stdout


# --- 폴더 모드 (zip 재검사용) ------------------------------------------------------------

def test_path_mode_scans_folder_files(repo, tmp_path):
    d = tmp_path / "unzipped" / "cc-starter-tips"
    (d / "sub").mkdir(parents=True)
    (d / "ok.md").write_text("clean\n", encoding="utf-8")
    (d / "sub" / "leak.md").write_text("a\n" + email() + "\n", encoding="utf-8")
    r = repo.share("-Path", str(d))
    assert r.returncode == 1, r.stdout + r.stderr
    assert "HIT sub/leak.md:2 email" in r.stdout
    assert "check-share: scanned 2 files, 1 hits" in r.stdout


def test_path_mode_clean_folder_passes(repo, tmp_path):
    d = tmp_path / "unzipped"
    d.mkdir()
    (d / "ok.md").write_text("clean\n", encoding="utf-8")
    r = repo.share("-Path", str(d))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "check-share: scanned 1 files, 0 hits" in r.stdout


def test_path_mode_credentials_file_hits(repo, tmp_path):
    d = tmp_path / "unzipped"
    d.mkdir()
    (d / ".credentials.json").write_text("{}\n", encoding="utf-8")
    r = repo.share("-Path", str(d))
    assert r.returncode == 1
    assert "HIT .credentials.json:0 credentials-file" in r.stdout


# --- 히스토리 모드 (blob 전용 — 작성자 메타는 보지 않는다) ---------------------------------

def test_history_mode_finds_leak_removed_from_head(repo):
    repo.write("a.md", "clean\n")
    repo.write("old.md", key_prefix() + "x\n")
    repo.add("a.md", "old.md")
    assert repo.commit("one").returncode == 0
    repo.git("rm", "-q", "old.md")
    assert repo.commit("two").returncode == 0
    assert repo.share().returncode == 0
    r = repo.share("-History")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "old.md:1 anthropic-key" in r.stdout


def test_history_mode_ignores_commit_author_metadata(repo):
    repo.git("config", "user.email", "someone" + "@" + "corp-mail" + ".kr")
    repo.write("a.md", "clean\n")
    repo.add("a.md")
    assert repo.commit("one").returncode == 0
    r = repo.share("-History")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "0 hits" in r.stdout


# --- hooksPath 경고 ----------------------------------------------------------------------

def test_warns_when_hooks_path_is_not_set(repo):
    repo.write("a.md", "clean\n")
    repo.add("a.md")
    assert "WARN core.hooksPath" in repo.share().stderr
    repo.git("config", "core.hooksPath", "scripts/hooks")
    assert "WARN core.hooksPath" not in repo.share().stderr
