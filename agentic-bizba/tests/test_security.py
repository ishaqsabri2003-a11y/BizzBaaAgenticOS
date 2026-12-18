import os
import pytest

from security.path_validator import PathValidator, SecurityError
from security.approval_manager import ApprovalManager
from tests.conftest import run


def test_blocks_outside_and_traversal(env):
    v = env.validator
    with pytest.raises(SecurityError):
        v.resolve(str(env.outside / "x.txt"))
    with pytest.raises(SecurityError):
        v.resolve(str(env.root / ".." / "outside"))
    with pytest.raises(SecurityError):
        v.resolve("/etc/passwd")
    assert v.resolve(str(env.root / "ok.txt")).parent == env.root.resolve()


def test_alias_resolves_to_allowed_root(env):
    assert env.validator.resolve("Desktop/Projects") == (env.root / "Projects").resolve()


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_symlink_escape_blocked(env):
    link = env.root / "link"
    link.symlink_to(env.outside)
    with pytest.raises(SecurityError):
        env.validator.resolve(str(link / "secret.txt"))


def test_tool_reports_block_not_crash(env):
    r = run(env, "create_file", path=str(env.outside / "x.txt"), content="hi")
    assert not r["ok"] and "Blocked" in r["message"]
    assert not (env.outside / "x.txt").exists()


def test_approvals_deny_by_default():
    assert ApprovalManager().request("delete?") is False


def test_unknown_and_disabled_tools(env):
    assert not run(env, "format_disk")["ok"]
    assert not run(env, "web_search", query="x")["ok"]  # web tools are off by default


def test_delete_requires_approval_and_uses_trash(env):
    f = env.root / "a.txt"
    f.write_text("x")
    env.approvals.set_handler(lambda m: False)
    r = run(env, "delete_file", path=str(f))
    assert r.get("declined") and f.exists()
    env.approvals.set_handler(lambda m: True)
    r = run(env, "delete_file", path=str(f))
    assert r["ok"] and not f.exists()
    assert len(list((env.root.parent / "trash").iterdir())) == 1
