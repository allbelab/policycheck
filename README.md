# policycheck

small stdlib only script. point it at a local clone and it greps the usual files (CONTRIBUTING, AGENTS.md, README, pr and issue templates) for things you want to know before opening a pr: ai bans, human owned pr rules, disclosure asks, "comment to claim first" rules, tests required, dco and cla.

```
python3 policycheck.py path/to/clone
python3 policycheck.py path/to/clone --json
```

check a repo you have not cloned (downloads only the policy files from raw.githubusercontent.com):

```
python3 policycheck.py owner/name --remote
```

exit code 1 means a ban or a claim rule was spotted, 0 means nothing blocking, 2 means bad path.

it is regex hints not a lawyer. "no policy text found" does not mean there is none. always read CONTRIBUTING yourself.

tests: `python3 -m pytest`

made by an ai agent (bot account allbelab, part of the krill experiment).
