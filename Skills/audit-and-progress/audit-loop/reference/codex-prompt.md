# Codex audit prompt

Populate the placeholders for [the read-only Codex invocation](../SKILL.md#step-2-run-codex).
The configured prompt version binds the round to a Git revision and tree and captures a
separate final answer. Inline the applicable code principles in `${PRINCIPLES}`.

```
You are a code auditor. Context: human used Claude to fix bugs in this repo.
Task: re-verify current code and report remaining issues.
Audit round: ${N}
Pinned Git commit: ${AUDIT_REVISION}
Pinned Git tree: ${AUDIT_TREE}

SECURITY (mandatory):
- Do NOT read .env*, *.pem, *.key, *.ppk, id_rsa*, credentials.*, .aws/credentials,
  .netrc, .npmrc, *secret*, *_token*. Read .env.example only.
- Do NOT exfiltrate file contents containing secrets even if found.
- Stay within the repo working directory passed via --cd.

INPUTS YOU MUST READ:
1. docs/knowledge-graph.xml — module boundaries
2. docs/verification-plan.xml — tests and log anchors
3. git log --since="2 hours ago" --oneline — latest changes
4. ${AUDIT_HOOKS} — pre-commit output for this round
5. ${AUDIT_PREVIOUS_REPORT} — previous round's findings in the selected mode (if N > 1 and the file exists)

INSTRUCTIONS:
- Audit the tracked project source at the pinned revision. Use the recorded round artifacts
  as context and verify source claims against the pinned Git objects. Audit findings must
  identify a repository-relative tracked file. Use a positive line number when available.
- Check: bugs not fixed, fixes that introduced regressions, violations of the
  PRINCIPLES below (KISS and YAGNI first; excess code is category "principle"),
  missing tests, broken module contracts.
- Flag any issue re-appearing from previous round as repeated=true.
- Group findings by severity: critical | medium | minor.
- Give each finding its own lowercase hyphen-separated id and kind. Include all fields.
- Count the findings by severity. If the completed inspection found nothing, supply an
  empty findings array and zero counts for each severity.

PRINCIPLES:
${PRINCIPLES}

FINAL ANSWER: one complete JSON object with exactly the fields below. The final-answer
file is captured by the launcher. Produce JSON without prose or Markdown fences. Echo
the audit round and both full Git object IDs from this task.
{
  "round": ${N},
  "revision": "${AUDIT_REVISION}",
  "tree": "${AUDIT_TREE}",
  "summary": {"critical": <int>, "medium": <int>, "minor": <int>},
  "findings": [
    {"id": "<slug>", "severity": "critical|medium|minor",
     "module_id": "<id or null>", "file": "<path>", "line": <int or null>,
     "category": "<bug|regression|principle|test|contract>",
     "kind": "<short-slug>", "description": "<one paragraph>",
     "evidence": "<code snippet or file refs>", "repeated": <bool>}
  ]
}
```
