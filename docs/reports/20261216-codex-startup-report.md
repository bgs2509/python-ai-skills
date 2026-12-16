# Codex startup and recovery

The rehearsal used Codex CLI 0.177.4 and Beads 1.3.4 on Linux. It changed only
the candidate checkout and disposable profiles. Activating a user profile,
changing trust on the machine and enabling a remote CI job require separate
authority.

## Load the selected release

1. Follow the [installation and rollback instructions](../../README.md#installation)
   from the approved release. Resolve the profile's `AGENTS.md` symbolic link
   before resolving relative resources. It points at [shared instructions](../../shared/AGENTS.md).
   The [project instructions](../../AGENTS.md) have separate scope.
2. In a disposable, trusted copy run `codex debug prompt-input probe`. Check the
   shared, project and final project markers defined in the
   [instruction checks](../../shared/test_instructions.py). The prompt preview
   alone cannot prove hook execution. Keep the output private.
3. Use a fresh Codex process. Inspect `hooks/list` with the selected checkout as
   the working directory. Check enabled state, trusted definitions, matchers,
   source paths and errors. The [Codex hook guide](https://learn.chatgpt.com/docs/hooks)
   explains review of a changed definition. Do not copy trust entries from a
   different path or grant trust to unseen commands.
4. Verify startup, resume, ordinary prompts, compaction and the next two prompts
   with the selected profile. Compare new deliveries separately from retained
   conversation history. Require one delivery per start or resume and one on
   the first prompt after compaction. Check the last project marker after each
   transition. A missing marker, conflicting instruction or additional delivery
   blocks activation.

## Project authority

The [repository setting](../../.beads/config.yaml) allows Beads to defer local
Git operations to [Commit Authority](../../AGENTS.md#commit-authority).
Keep the conservative profile. Use `bd where` to identify the active workspace.
A linked checkout may share its primary checkout's Beads settings. Verify the
primary release before relying on the setting in linked checkouts. Preserve
explicit read-only restrictions.

In a clean checkout with no process override, exercise `bd prime --hook-json`
and `bd codex-hook SessionStart` separately. The
[startup tests](../../scripts/test_codex_startup.py) also exercise prompt refresh,
the original global restriction in another checkout and explicit read-only mode.
Keep all five repository Git wrappers. Check a verified local commit, a
deliberately failing staged gate and rejection of an unauthorized push using
synthetic input. Never send a push as a test.

Trust the project Bash handler only after verifying the installed profile link
and its adjacent `git_guard.py` in the approved release. The handler uses this
source even when the working directory is a different nested checkout. If the
installation is unavailable, the handler blocks Bash requests. Restore the
verified installation before proceeding.

The project Bash handler checks direct Git commands for naming, hook bypass
and push authority. The ordinary Bash event carries no trusted proof of user
permission to push. The handler rejects an unverified direct push. Finish an
authorized branch through the [Git finish procedure](../../Skills/git-and-sync/git-finish/SKILL.md),
including its separate approval for remote deletion. For a supported
synchronization use the [project synchronization procedure](../../Skills/git-and-sync/project-sync/SKILL.md)
with explicit authorization and its verified report. Command inspection alone
cannot enforce a policy on arbitrary programs. Retain the Git gates and the
approval requirements for every other execution route.

## User profile transition

Begin from the [reviewed handler inventory](2026-12-15-codex-hooks-and-tools.md#effective-codex-hooks).
Compare exact definitions with the approved inventory, retain the previous
definitions privately and stop on unexpected drift. The installer only changes
managed links. The following actions belong to the separately authorized user
profile rollout.

1. Retain all nine Orca handlers under their owner and the MarkItDown handler.
   The path-resolution issue `python-ai-skills-1ds` remains separate. Remove
   only the reviewed workflow reminder, RTK announcement, unconditional banner
   and transcript counter. Keep all other handlers and unrelated settings.
2. Verify the four project Beads events and the project Bash handler before
   changing the user-level Beads command. For its existing startup and resume
   matcher, prepare the following command using shell-quoted absolute paths
   and values obtained from the approved checkout.

   ```bash
   python3 -I "$release/shared/beads_startup.py" "$project" "$hooks_digest" "$trusted_hash"
   ```

   Substitute literal arguments in the registration. Use the physical project
   root, the hexadecimal SHA-256 of that project's approved `.codex/hooks.json`
   and the trusted project SessionStart `currentHash` returned by `hooks/list`.
   The [fallback](../../shared/beads_startup.py) runs the original user command
   outside that project or when the checked evidence no longer matches.
   Repeat effective discovery after edits, including directory moves. Three
   preserved registration keys changed position in the rehearsal. Recheck
   trust even for unchanged commands. A repository with no project-level
   Beads registration must still receive its original startup context.
3. In the approved profile change only the legacy `features.codex_hooks`
   spelling to `features.hooks` with the same value. Verify `codex features list`
   and fresh hook discovery. Keep the existing explicit `multi_agent = false`
   pending equivalent policy evidence. Replacing it with `multi_agent_v2 = false`
   changed the reported legacy feature to enabled in this CLI. The isolated
   tool catalogs matched, which does not establish equivalent execution policy.
4. To reverse, restore only the reviewed settings and handlers if the current
   definitions still match the changes made in this rollout. Preserve intervening
   changes and hold on conflicts. Verify trust and event delivery again.
   Reverse managed links with the installer's recorded rollback while both
   releases remain available.

## Historical event disposition

The [original inventory](2026-12-15-codex-hooks-and-tools.md#claude-template-inventory)
identifies each of the 22 historical registrations. The dispositions below
apply to this collection. Other applications retain their own policies.

| Event | Registrations | Disposition |
|---|---:|---|
| SessionStart | 2 | Retire the duplicate workflow reminder. Keep statistics optional and on demand. |
| PreCompact | 1 | Supersede with the project Beads lifecycle. |
| PreToolUse Bash | 4 | Move branch naming and verification refusal to the shared Git check. Retire both RTK handlers. |
| EnterWorktree | 1 | Supersede with the shared worktree procedure and the branch check for Git commands. |
| PreToolUse Agent and Write | 2 | Move independent verification to the workflow. Retire the general XML reminder. |
| PreToolUse Read and Task | 2 | Retire the reading hint. Move delegation choice to routing policy. |
| PreToolUse Skill | 3 | Move Git finish routing, principle lookup and level selection to shared procedures. |
| PostToolUse Edit or Write | 1 | Retire automatic XML generation for this collection. Keep historical summaries. |
| Stop | 2 | Retain terminology guidance and staged glossary enforcement. Retire both reminders. |
| UserPromptSubmit | 4 | Retire the counter. Move finish routing, question guidance and glossary lookup to their owning instructions. |

## Local checks

Run `make ci` in a disposable checkout of the selected commit. Verify the
[staged gates](../../.pre-commit-config.yaml) separately against the real index.
The [selection tests](../../scripts/test_commit_gates.py) exercise negative
controls with a single changed path. The audited checkout has no tracked
remote CI workflow. External CI state is unverified. Any remote rollout needs
repository authorization and a check for existing jobs before enabling a new one.
