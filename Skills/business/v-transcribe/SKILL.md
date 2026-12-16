---
name: v-transcribe
description: >-
  Use when scoped to ML_CAREER_2026 and a confirmed vacancy needs its video/audio media transcribed; produces derived transcript JSON + HTML in raw/, reusing prior results whenever the media hash already matches. Skip written notes and requests to interpret or review an interview.
---

# v-transcribe

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Transcribe media for exactly one resolved vacancy.

Execute the steps in this order. No reordering.

1. **Resolve the vacancy.** Read the project `AGENTS.md`. Resolve exactly one vacancy from the request. If the resolution is ambiguous, stop and ask.
2. **Reuse before recognition (before any recognition call).** Compute the media's SHA-256 and compare it to `source_sha256` in existing derived JSON. Search the project, `~/Videos/Kooha/`, and `~/Downloads/Telegram Desktop/` for an existing match by: `source_sha256` of a finished transcript JSON, the media file's hash, file name, date, time, duration, company, recruiter, and role.
   - Hash matches → reuse the existing JSON and HTML as-is.
   - Hash matches but the HTML is missing → regenerate/restore the HTML from the existing JSON; no recognition.
   - No JSON, or hash differs → continue to step 3.
3. **Preserve the original media.** If the original media is not yet stored, copy it into the confirmed vacancy's git-ignored `raw/media/` and record its checksum. Leave existing legacy media files untouched, per the project convention.
4. **Recognize only if needed.** Only when no suitable transcript exists, run the local `tg-video-downloader` command exactly as referenced in the project `AGENTS.md`.
5. **Store derived outputs.** Write both the derived JSON and the HTML into the vacancy's `raw/` directory (outside `raw/media/`). Keep optional grading fields. Use the original dates and links; invent nothing.

**Verify.** After any run, confirm both files exist, are non-empty, and parse/validate.

**Rerun after partial failure.** Repeat step 2 first: reuse any artifact whose `source_sha256` matches; redo only the missing or invalid part.

**Approvals.** Reads need no extra approval. A resolved, authorized recognition run needs no extra approval. Keep the work local and perform no push, upload or message send in this procedure.

**Workspace.** Write only in the verified isolated worktree. Sync directly per `AGENTS.md`; when called from `v-review-round` or `v-update-all`, return the affected paths for one final sync instead.
