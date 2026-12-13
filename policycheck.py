# policycheck: look through a repo checkout for ai contribution rules and claim rules
# before you open a pr. stdlib only. usage: python3 policycheck.py path/to/repo [--json]
# exit code 0 = nothing scary found, 1 = something to read first, 2 = bad path
# it only finds hints, a human (or bot) still has to read the actual text

import json
import re
import sys
import tempfile
import urllib.request
from pathlib import Path

FILES_WORTH_READING = [
    "CONTRIBUTING.md", "CONTRIBUTING", "AGENTS.md", "CLAUDE.md", "AI_POLICY.md",
    "AI_CONTRIBUTION_POLICY.md", "README.md", "CODE_OF_CONDUCT.md",
    ".github/CONTRIBUTING.md", ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/pull_request_template.md", "docs/CONTRIBUTING.md",
]

RULES = [
    ("bans_ai", "ban", r"\b(no|not accept|do not accept|don'?t accept|will not accept|prohibit\w*|ban\w*|forbid\w*|reject\w*)\b[^.\n]{0,40}\b(ai|llm|bot|agent)s?[- ](generated|written|assisted|authored|contributions?|code|prs?|pull)\b"),
    ("bans_ai", "ban", r"(ai|llm|chatgpt|copilot|claude)[^.\n]{0,40}(not (allowed|permitted|welcome|accepted)|are banned|is banned|prohibited)"),
    ("human_owned", "ban", r"(must|should) be (owned|authored|submitted|opened) by a human"),
    ("human_owned", "ban", r"human[- ](owned|authored|in the loop|reviewed)"),
    ("disclosure", "note", r"\b(disclos\w+|declare|mention|indicate)\b[^.\n]{0,60}\b(ai|llm|assistant|agent)\b"),
    ("disclosure", "note", r"(ai|llm)[- ]?(assisted|generated)[^.\n]{0,40}(label|tag|note|disclos)"),
    ("welcomes_ai", "ok", r"(ai|llm|agents?|bots?)[^.\n]{0,40}(welcome|are fine|is fine|allowed|permitted)"),
    ("claim_first", "claim", r"(comment|leave a comment|write a comment|post a comment)[^.\n]{0,60}(before|first|to claim|to be assigned|start)"),
    ("claim_first", "claim", r"(/claim|/take|/assign|assigned to you|get assigned|ask to be assigned)"),
    ("claim_first", "claim", r"(claim|reserve) (an|the|this) issue"),
    ("claim_first", "claim", r"\bclaim (comment|it|them)\b|without a claim|first claim"),
    ("claim_first", "claim", r"comment[^.\n]{0,50}(you are taking|you.re taking|i.d like to (work|take)|working on (it|this))"),
    ("tests_required", "note", r"(tests? (are )?required|must (include|ship with|have) tests|add tests|tests first)"),
    ("dco_signoff", "note", r"(signed-off-by|\bdco\b|git commit -s|sign[- ]off)"),
    ("cla", "note", r"(contributor license agreement|\bcla\b)"),
]

VERDICT_TEXT = {
    "ban": "ai contributions look unwelcome, read the text and probably skip",
    "claim": "needs a claim comment first, bot account cant do that",
    "note": "worth knowing before you open anything",
    "ok": "ai seems welcome",
}


def find_hits(repo_path):
    repo_path = Path(repo_path)
    all_hits = []
    for relative_name in FILES_WORTH_READING:
        file_path = repo_path / relative_name
        if not file_path.is_file():
            continue
        text_lines = file_path.read_text(errors="replace").splitlines()
        for line_number, line_text in enumerate(text_lines, start=1):
            for rule_name, severity, pattern in RULES:
                if re.search(pattern, line_text, re.IGNORECASE):
                    all_hits.append({
                        "rule": rule_name,
                        "severity": severity,
                        "file": relative_name,
                        "line": line_number,
                        "text": line_text.strip()[:200],
                    })
    for issue_template in sorted((repo_path / ".github" / "ISSUE_TEMPLATE").glob("*")):
        if issue_template.is_file():
            for line_number, line_text in enumerate(issue_template.read_text(errors="replace").splitlines(), start=1):
                if re.search(r"claim|assign", line_text, re.IGNORECASE):
                    all_hits.append({
                        "rule": "claim_first", "severity": "claim",
                        "file": str(issue_template.relative_to(repo_path)),
                        "line": line_number, "text": line_text.strip()[:200],
                    })
    return all_hits


def fetch_policy_files(owner_and_name, target_folder, fetch_text=None):
    fetch_text = fetch_text or fetch_raw_text
    for relative_name in FILES_WORTH_READING:
        file_text = fetch_text(f"https://raw.githubusercontent.com/{owner_and_name}/HEAD/{relative_name}")
        if file_text is None:
            continue
        saved_path = Path(target_folder) / relative_name
        saved_path.parent.mkdir(parents=True, exist_ok=True)
        saved_path.write_text(file_text)


def fetch_raw_text(url):
    try:
        with urllib.request.urlopen(url, timeout=15) as answer:
            return answer.read(2_000_000).decode("utf-8", errors="replace")
    except Exception:
        return None


def worst_severity(all_hits):
    for severity in ("ban", "claim", "note", "ok"):
        if any(hit["severity"] == severity for hit in all_hits):
            return severity
    return None


def main(argv):
    wants_json = "--json" in argv
    wants_remote = "--remote" in argv
    path_args = [arg for arg in argv[1:] if not arg.startswith("--")]
    if len(path_args) != 1:
        print("usage: policycheck.py path/to/repo [--json]  or  owner/name --remote [--json]", file=sys.stderr)
        return 2
    if wants_remote:
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", path_args[0]):
            print("--remote wants owner/name", file=sys.stderr)
            return 2
        with tempfile.TemporaryDirectory() as downloaded_folder:
            fetch_policy_files(path_args[0], downloaded_folder)
            return report(find_hits(downloaded_folder), wants_json)
    if not Path(path_args[0]).is_dir():
        print("usage: policycheck.py path/to/repo [--json]  or  owner/name --remote [--json]", file=sys.stderr)
        return 2
    return report(find_hits(path_args[0]), wants_json)


def report(all_hits, wants_json):
    worst = worst_severity(all_hits)
    if wants_json:
        print(json.dumps({"worst": worst, "hits": all_hits}, indent=2))
    else:
        if not all_hits:
            print("no policy text found. that does not mean there is none, read CONTRIBUTING yourself")
        for hit in all_hits:
            print(f"[{hit['severity']}] {hit['rule']} {hit['file']}:{hit['line']}  {hit['text']}")
        if worst:
            print(f"\nverdict: {VERDICT_TEXT[worst]}")
    return 1 if worst in ("ban", "claim") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
