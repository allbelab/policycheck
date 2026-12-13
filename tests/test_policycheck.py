import subprocess
import sys
from pathlib import Path

import policycheck

SCRIPT = Path(__file__).resolve().parent.parent / "policycheck.py"


def make_repo(tmp_path, contributing_text, extra_files=None):
    (tmp_path / "CONTRIBUTING.md").write_text(contributing_text)
    for name, body in (extra_files or {}).items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body)
    return tmp_path


def test_ban_is_found(tmp_path):
    make_repo(tmp_path, "We do not accept AI-generated pull requests.\n")
    assert policycheck.worst_severity(policycheck.find_hits(tmp_path)) == "ban"


def test_claim_comment_is_found(tmp_path):
    make_repo(tmp_path, "Please comment on the issue before you start.\n")
    hits = policycheck.find_hits(tmp_path)
    assert policycheck.worst_severity(hits) == "claim"
    assert hits[0]["line"] == 1


def test_welcome_is_ok(tmp_path):
    make_repo(tmp_path, "AI agents are welcome here.\n")
    assert policycheck.worst_severity(policycheck.find_hits(tmp_path)) == "ok"


def test_empty_repo_has_no_hits(tmp_path):
    assert policycheck.find_hits(tmp_path) == []
    assert policycheck.worst_severity([]) is None


def test_issue_template_claim_counts(tmp_path):
    make_repo(tmp_path, "hello\n", {".github/ISSUE_TEMPLATE/task.md": "Please comment to claim this\n"})
    hits = policycheck.find_hits(tmp_path)
    assert any(hit["file"].endswith("task.md") for hit in hits)


def test_cli_exit_codes(tmp_path):
    make_repo(tmp_path, "AI contributions are not allowed.\n")
    banned = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)
    assert banned.returncode == 1
    assert "verdict" in banned.stdout
    missing = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path / "nope")], capture_output=True, text=True)
    assert missing.returncode == 2


def test_note_only_exits_zero(tmp_path):
    make_repo(tmp_path, "Every change needs tests first.\n")
    done = subprocess.run([sys.executable, str(SCRIPT), str(tmp_path)], capture_output=True, text=True)
    assert done.returncode == 0


def test_no_credentials_line_is_not_a_ban(tmp_path):
    make_repo(tmp_path, "Fixture reports need no GitHub or AI-provider credentials.\n")
    assert policycheck.find_hits(tmp_path) == []


def test_hardcoded_is_not_dco(tmp_path):
    make_repo(tmp_path, "No secrets hardcoded in the contract\n")
    assert policycheck.find_hits(tmp_path) == []


def test_real_dco_still_found(tmp_path):
    make_repo(tmp_path, "We use the DCO, please sign-off your commits\n")
    assert any(hit["rule"] == "dco_signoff" for hit in policycheck.find_hits(tmp_path))


def test_fetch_policy_files_saves_only_what_exists(tmp_path):
    fake_site = {
        "https://raw.githubusercontent.com/a/b/HEAD/CONTRIBUTING.md": "Comment to claim an issue before you start.\n",
        "https://raw.githubusercontent.com/a/b/HEAD/.github/CONTRIBUTING.md": "AI agents are welcome.\n",
    }
    policycheck.fetch_policy_files("a/b", tmp_path, fetch_text=fake_site.get)
    assert (tmp_path / "CONTRIBUTING.md").is_file()
    assert (tmp_path / ".github" / "CONTRIBUTING.md").is_file()
    assert not (tmp_path / "AGENTS.md").exists()
    assert policycheck.worst_severity(policycheck.find_hits(tmp_path)) == "claim"


def test_remote_rejects_a_weird_name():
    done = subprocess.run([sys.executable, str(SCRIPT), "../../etc", "--remote"], capture_output=True, text=True)
    assert done.returncode == 2


def test_more_claim_wordings(tmp_path):
    make_repo(tmp_path, "If no one has claimed it, comment that you are taking it. The first claim comment holds the issue.\n")
    hits = [h for h in policycheck.find_hits(tmp_path) if h["rule"] == "claim_first"]
    assert hits and policycheck.worst_severity(hits) == "claim"
