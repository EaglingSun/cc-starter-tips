"""scripts/hooks/pre-commit 시험 — check-share → check-tips 연쇄(플랜 Phase 1-6 · red-green (i)).

실제 git commit 으로 훅을 발동시킨다(core.hooksPath = scripts/hooks). 커밋이 거부되면 HEAD 가 생기지 않는다.
"""
import pytest

from conftest import FAKE_WORD, TIP_SECTIONS, key_prefix


@pytest.fixture
def hooked(repo):
    repo.git("config", "core.hooksPath", "scripts/hooks")
    return repo


def has_head(repo) -> bool:
    return repo.git("rev-parse", "--verify", "-q", "HEAD", check=False).returncode == 0


def test_i_clean_commit_runs_both_checks(hooked):
    hooked.tip()
    r = hooked.commit()
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert "check-share: scanned 4 files, 0 hits" in out
    assert "check-tips: 1 tips, 0 problems" in out
    assert has_head(hooked)


def test_i_check_tips_failure_rejects_commit_even_when_share_passes(hooked):
    hooked.tip(sections=TIP_SECTIONS[:-1])
    r = hooked.commit()
    out = r.stdout + r.stderr
    assert r.returncode != 0, out
    assert "check-share: scanned 4 files, 0 hits" in out
    assert "check-tips: 1 tips, 1 problems" in out
    assert not has_head(hooked)


def test_i_check_share_failure_rejects_commit(hooked):
    hooked.tip()
    hooked.write("leak.md", key_prefix() + "x\n")
    hooked.add("leak.md")
    r = hooked.commit()
    assert r.returncode != 0
    assert "HIT leak.md:1 anthropic-key" in r.stdout + r.stderr
    assert not has_head(hooked)


def test_i_strict_config_without_denylist_rejects_commit(hooked):
    hooked.git("config", "cc-starter-tips.strict", "true")
    hooked.tip()
    r = hooked.commit()
    assert r.returncode != 0, r.stdout + r.stderr
    assert "denylist" in r.stdout + r.stderr
    assert not has_head(hooked)


def test_i_strict_config_with_denylist_commits(hooked):
    hooked.git("config", "cc-starter-tips.strict", "true")
    hooked.deny(FAKE_WORD)
    hooked.tip()
    r = hooked.commit()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "WARN private denylist missing" not in r.stdout + r.stderr


def test_i_strict_private_word_rejects_commit(hooked):
    hooked.git("config", "cc-starter-tips.strict", "true")
    hooked.deny(FAKE_WORD)
    hooked.tip()
    hooked.write("note.md", FAKE_WORD + "\n")
    hooked.add("note.md")
    r = hooked.commit()
    assert r.returncode != 0
    assert "private#1" in r.stdout + r.stderr
    assert not has_head(hooked)
