---
name: v-intake
description: >-
  Use in ML_CAREER_2026 to accept, process, or analyze a new concrete job offer that is not yet recorded in a vacancy master. This includes a recruiter message that contains only the vacancy URL: start with v-intake and use v-fetch-description within the intake. Also use for a new vacancy received as text, PDF, or DOCX. Use v-update for new evidence about an already recorded vacancy and v-check-sources for read-only collection or duplicate checks.
---

# /v-intake — incoming job offer analysis (ML_CAREER_2026)

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../shared/codex-qwen.md#skill-execution-modes).

> Read the current project `AGENTS.md` for «Одна вакансия — одна папка», the stop-list, negotiation and reconnaissance rules, source precedence, and «Порядок обновления вакансии». Read the authoritative `site/vacancy_master_template.md` before editing a vacancy. The [historical skeletons](template.md) apply only as examples for identifying older records.
> Output documents are in Russian (project language); this file is in English (repository rule).

## Preconditions

For discovery or duplicate checking only, do not archive or create any vacancy. Follow `v-check-sources` and report the candidates.

1. `docs/owners/` exists in the working directory. If not, stop: this is not ML_CAREER_2026.
2. **Owner of the profile:** default `docs/owners/2026-10-budov/`. The archive owner (`2026-08-gennady-archive`) only when the user says so. Facts of one owner's legends never confirm the other's (`AGENTS.md`, «Несколько владельцев профилей»).

## Procedure

### 1. Split the pasted text

Separate: recruiter message / vacancy text / the owner's own reply / **restatement of the owner's profile**. A whole conversation pasted as one piece (both sides) goes to `raw/` as it came; a letter or document the owner sends on its own goes to `outbox/` (step 4). A letter that lists the owner's own projects and numbers back to them (gateway failover, token cost, retrieval metrics) is the recruiter's flattery, often machine-generated from the profile: mark it «пересказ профиля, не требования вакансии» and never extract requirements from it.

Identify each distinct vacancy in the input before choosing destinations. Complete step 2 for all vacancies in the input before writing. Run steps 3–8 for each confirmed vacancy. If one message covers several vacancies, preserve a verbatim copy in each relevant `raw/` and cite the relevant lines in each master. Market research or a contact without a concrete vacancy gets no folder under `inbound_offers/`.

When a concrete vacancy arrives only as a recruiter's letter (or other short message) and the full text is needed, apply the [Inline procedure: retrieve the exact description](../v-fetch-description/SKILL.md) within the existing source and privacy scope. Retrieval is read-only: the exact recruiter link is fetched as-is; there is no login to LinkedIn. The original source is archived into `raw/` only after the duplicate check passes and the role folder is confirmed. If the full original cannot be obtained, record the open alert in §11.2 only after the vacancy folder is confirmed. While placement is unresolved, report it without writing with the exact wording required by the authoritative AGENTS.md rules, then continue collecting the facts that do not depend on the full text.

### 2. Duplicate alarm — before anything is written

1. Take keys from each vacancy: recruiter name, employer, recruiting agency or other represented company, end client, platform, vacancy URL or ID, and 3–5 distinctive requirement phrases. Keep company roles separate. Read the project’s `docs/shared/vacancy_spammers.md` and check each identified employer, recruiting agency or other represented company, and end client against its names and aliases independently. Verify ambiguous short names against the vacancy source or a company identifier. Record unknown companies or an unavailable list as unchecked. A list match is informational and does not establish a duplicate or change the vacancy status.
2. From the project root, search every owner's `00_master.md`, surviving top-level `01_vacancy.md` and `03_recruiter_contact.md`, and textual material under each offer's `raw/`, together with the shared contact and keyword records. Replace the sample keys with the actual nonempty keys. Search literal strings so punctuation in a name, URL or ID keeps its meaning.

   ```bash
   (
     keys=('Example Company' 'Example Recruiter' 'REQ.42' 'distinctive requirement')
     patterns=()
     for key in "${keys[@]}"; do
       [[ -n $key ]] || exit 2
       patterns+=(-e "$key")
     done

     mapfile -d '' -t offer_files < <(
       find docs/owners -regextype posix-extended -type f \( \
         -regex 'docs/owners/[^/]+/job_search/inbound_offers/[^/]+/(00_master|01_vacancy|03_recruiter_contact)\.md' -o \
         -iregex 'docs/owners/[^/]+/job_search/inbound_offers/[^/]+/raw/(.*/)?[^/]+\.(txt|md|html|json)' \
       \) -print0
     ) || exit 2
     wait "$!" || exit 2

     files=(
       "${offer_files[@]}"
       docs/shared/contacts_log.md
       docs/shared/analytics/recruiter_keywords.md
     )
     printf 'Duplicate search files: %s\n' "${#files[@]}" >&2
     grep -ilF "${patterns[@]}" -- "${files[@]}"
   )
   ```

   Exit status `0` means there are candidate files to read. Status `1` means there were no literal hits. For any other status, report the discovery or read error and stop before writing, even if some files matched. Read the returned files, identify the matching keys and group the vacancy sources by offer. Report qualifying mentions in passing too, so the user can decide.
3. Treat matches on the client, employer, recruiting agency, recruiter, URL or ID, or on at least half of the requirement phrases as candidates to review. Resolve the identity of the vacancy independently of the recruiter. Use the client's requisition ID, the official posting or evidence that the client, duties and hiring process match. Distinct confirmed requisitions or hiring processes are handled as separate vacancies. Reuse an existing vacancy folder once the match and owner are established.
4. If the vacancy identity is unresolved or a confirmed match belongs to another profile, print this block first and **stop**:
   - `ТРЕВОГА: возможный дубликат`;
   - for each match: the file path, the keys that matched, same owner or other owner;
   - what is identical and what differs (vacancy text, recruiter, client, date).
   Before stopping, report any [cross-profile overlap](#cross-profile-overlap-alert) and the vacancy-spammer list notices required in step 7. Create no folder, add no row to `contacts_log.md`, draft no reply. Continue after the user resolves the identity or placement. Keep the profile owners' material separate.
5. In `00_master.md` §1.3.1, record the outcome and its basis once step 4 establishes the destination. For a search without candidates, record «Совпадений нет (проверено <дата>, <N> файлов)». For a confirmed match or a confirmed distinct vacancy among the candidates, record the reason. Record the user's resolution there when an alarm was raised.

#### Cross-profile overlap alert

1. Use the vacancy search results from this step and check the contact log for both profiles. Match independently on (a) the same recruiter, (b) the same employer, or (c) the same recruiting agency or other company the recruiter represents. Check active, paused, closed and archived records. Any one confirmed match across profiles triggers the alert even when the vacancy, client, date, requisition or contact channel differs. An end client counts as an employer only when the evidence establishes that role. Distinguish an employer from a company the recruiter represents and identify each company's role on each side.
2. Confirm people and organizations from the sources. A shared display name or similar company spelling without corroboration is a possible match: mark it unconfirmed and explain what is missing. Use verified aliases or identifiers when available. Skip unknown values as matching keys and distinguish unrelated mentions from recorded contacts.
3. Display **«ТРЕВОГА: совпадение между профилями»** in the user-facing chat before writing the matched vacancy or preparing a reply for it. For each match, give the matched name and category, both profile names, vacancy and contact dates, full roles and requisition IDs when known, recruiters, employers, agencies and clients where named, channels, and sources on both sides. State what matches, what differs, and whether the two vacancies are distinct or their identity is unresolved. Report each category that matched. If any fact is missing, say so without inferring it.
4. Apply the separate duplicate rule above to placement and writes. If the role is ambiguous or the same vacancy belongs to another profile, show «ТРЕВОГА: возможный дубликат» first, then the overlap alert, and stop as required by that rule. A confirmed match of people or companies across distinct vacancies triggers the overlap alert and leaves the authorized intake or update available.
5. For a delegated or batch run, return the full alert with source links or exact paths to the calling session before writing the affected vacancy or preparing its reply. The calling session displays it in the original chat, then resumes the authorized work and includes the alert in the final report. Confirmed distinct roles require no additional user approval for this handoff. A note in the master, artifact, or worker log is insufficient.

### 3. Stop-list and contact log

The stop-list is the only filter that can close a vacancy at once (`AGENTS.md`, «Стоп-лист»). Check the client, the recruiter's employer and `docs/shared/contacts_log.md`. Client not named → write «заказчик не назван, проверить нельзя».

For a new vacancy, follow «Проверка связей компании с Украиной и сведений о помощи в связи с конфликтом» in the project `AGENTS.md` before proceeding to step 4. Use its reporting and outreach rules. Record the stop-list, contact log and vacancy-spammer list results separately in §2.7. For a list match, identify the company, its role in the vacancy, and the supporting list entry. Record the company check in §3.

### 4. Folder

Before the first affected write, use the [vacancy action check](../../../shared/codex-qwen.md#confirm-a-vacancy-action) for the resolved placement and any displayed overlap.

**Choose exactly one destination per confirmed vacancy before any write.** One vacancy is one role and has one folder with one `00_master.md`, across both profiles.

1. For each confirmed new vacancy, use a separate `docs/owners/<owner>/job_search/inbound_offers/ГГГГММДД_Компания-Площадка_Роль/` with today's date and source names. If distinct vacancies would have identical paths, use their verified distinctions to select unique paths. Create `00_master.md` from the project's `site/vacancy_master_template.md`.
2. For a confirmed existing vacancy, reuse its folder for every recruiter and channel. Record the match and channel in §1, the recruiter and correspondence in §8, and keep the related originals in that folder's `raw/` and outgoing materials in its `outbox/`. Preserve the existing section and item numbers.
3. If a match spans profiles, existing folders contain multiple roles or the canonical folder is still ambiguous, leave placement to the user's decision or the approved migration plan. If the confirmed folder has no `00_master.md`, report its path and stop before writing. Handle migration of the old material separately.

Keep the existing `Архив/` and historical copies intact. Apply the template's rules R1–R5 to every master.

**Source material lives only in `raw/`** (project `AGENTS.md`, the `inbound_offers/` paragraph). Create `raw/` first and save everything as it came:

- pasted text (recruiter message, vacancy, the owner's reply, a client's answer) — verbatim, `raw/ГГГГММДД_<откуда>.txt`;
- `.pdf` / `.docx` — the file itself plus its text (`pdftotext -layout` → `.txt` of the same name);
- a file supplied from outside the project (such as `~/Downloads/…`) goes into `raw/`. For a matched call recording, follow the project's `raw/media/` rule for audio and video, keep media outside git, and save the HTML and JSON transcripts under `raw/`. Existing legacy recordings under `raw/` stay in place;
- call transcripts and **translations of any of these** — a translation is the Russian version of the source, not analysis; it goes next to the original.

**Everything the owner sends lives only in `outbox/`** (project `AGENTS.md`, the same paragraph): letters and messages to the recruiter or the client, answers to their questions, cover letters, the CV exactly as sent (a copy of the PDF; the `.tex` source of truth stays in `docs/owners/<owner>/resume/`), presentations, test task solutions — drafts and sent versions alike. Create `outbox/` when the first outgoing document appears, not before.

- file name `outbox/ГГГГММДД_<кому>_<что>.<ext>` (date = written or sent; e.g. `outbox/20261102_james_cover_letter.md`, `outbox/20261102_storyful_cv.pdf`); a new version of a sent document is a new file, the sent one is never edited;
- the header of a text file: date, status (`черновик` / `отправлено <дата>, <канал>`), addressee, language, attachments;
- the sent CV: copy the very PDF that went out at the moment of sending, never regenerate it later;
- log what went out and when in `00_master.md` §8.4;
- facts in an outgoing document follow the owner's legends (`AGENTS.md`, «Правила согласования слоёв»).

Outside `raw/` and `outbox/` there is only analysis: a quote is at most one sentence (≈ 300 characters) and always cites `` `raw/<файл>`, строки N–M `` (a call — its time mark); a call is retold with time marks, never copied.

Use §1 for vacancy identification, related contacts and status, §2 for critical facts and checks, and §3 for the company and client. Record duties in §4.2 and requirements in §6, with a line or time reference to `raw/` for each sourced item. Keep work terms and conversions in §5 and technical fit in §7. Record recruiter correspondence in §8, the selection process in §9, preparation references in §10, decisions in §11, dated history in §12, and supporting data for shared analytics in §13. Preserve empty items as required by the template and apply the project's source precedence when evidence conflicts.

Draft `outbox/ГГГГММДД_<кому>_outreach.md` only on request. The draft presents confirmed skills and leaves work terms for negotiations. Keep older outgoing documents under their existing names.

#### Conversions inside the vacancy description

The vacancy text stays verbatim in `raw/`. Record the original time zones and pay figures beside their conversions in `00_master.md` §§5.3 and 5.1. Repeat both in block 2 of the answer.

1. **Working time zone and required overlap** are key work conditions in every intake. Follow the working time procedure below. Keep them out of technical fit and the decision to pursue the role.
2. **Pay → euro per month at 40 hours a week, 4 weeks a month (160 hours a month).** Hourly × 160; daily × 20 (8 hours a day); weekly × 4; annual ÷ 12; monthly as stated. Pay stated for another load (part-time, hours a week named) → convert through the hourly rate, then × 160, and say so. Show the original, the arithmetic and the result, e.g. «400 GBP в день × 20 = 8 000 GBP в мес → ≈ N EUR в мес (курс …)».
3. **Rate:** take the reference rate (ECB) for the day of the analysis from a source you can open, and write the rate, the source and the date next to the result. Rate unavailable → write the pay in its own currency per month and «курс не получен»; never guess a rate. Pay already in euro → only the monthly conversion.
4. **Gross or net, with or without taxes, employer contributions** — as stated; not stated → «не названо». The conversion is arithmetic on the posted figure, not an estimate of take-home pay.
5. A range stays a range (both ends converted). A bonus, share of sales or other variable pay is not folded into the monthly figure; it is listed beside it.

#### Working time and time zone forecast (every intake)

1. Lead block 2 with **«Часовой пояс и рабочие часы»**. Record confirmed terms in §2.4.1 and §5.3.3 with source lines or timestamps. Preserve the employer's zone, working hours, overlap duration and any mandatory window separately. If only a zone is given, show its difference from Istanbul and mark the hours unknown. An interview slot or the timestamp of a message does not establish a work schedule.
2. If the zone is missing or ambiguous, retain «часовой пояс не назван» or the exact ambiguous wording in the factual fields. Add **«Прогноз часового пояса»** in block 2 and as separate analysis in §5.3.3. Give the most likely zone or plausible alternatives, confidence, cited evidence and assumptions. Prefer the actual team's or client's working location and explicit collaboration constraints. Treat company headquarters and hiring geography as weak clues. A recruiter location, “remote” or “US business hours” alone cannot identify a single zone. If evidence is insufficient, say «недостаточно данных для прогноза», explain why and record the missing zone and required overlap for later clarification in §11.3. Never put estimates in confirmed fields or analytics.
3. For each confirmed or estimated zone, show the original and the equivalent in Turkey (`Europe/Istanbul`, UTC+3). Verify both endpoints with `TZ=Europe/Istanbul date -d 'TZ="<IANA zone>" <YYYY-MM-DD> <HH:MM>' '+%F %R'`. Mark changes of day. For zones with daylight saving time, give dated values for the analysis date and the other season. Keep explicit fixed UTC offsets fixed. Do not silently interpret an ambiguous abbreviation or invent a start time from an overlap duration. Label any illustrative hours as assumptions.

#### Independent pay forecast (every intake)

1. Estimate the candidate-facing base rate before comparing any stated amount. Exclude this vacancy and its reposts, candidate expectations and client billing rates from benchmarks. Infer the hiring market from eligibility and contract terms. Flag uncertain geography and seniority. Consider duties, stack, industry, ownership, hours, duration and intermediary.
2. Follow the shared public lookup procedure within authorized scope. Search with generic public role attributes only. Prefer at least two recent independent comparable vacancies with explicit pay. Cite dated links or verified local sources, amounts, differences and why they support each bound. Separate employment from contracting and gross from net. With sparse evidence, state assumptions and lower confidence. If no defensible numeric range exists, explain the missing evidence.
3. Show «Прогноз» with a rounded range, a most likely rate justified by the closest benchmark, confidence and reasoning in the natural unit and EUR per 160-hour month using the conversion rules above. For phased work separate expected billable days and conditional totals. Keep the forecast in block 2 and as labeled analysis under §5.1 when writing. Never populate reported pay fields or analytics with estimates. Pay does not affect technical fit.
4. Without a stated budget, show only the forecast. A request for expectations is not a budget. Otherwise add «Указано» with the original terms and «Сравнение» on a common basis. Report below, within, above or partial overlap. Report signed deviations (stated minus most likely) for each available endpoint in both units, including inside the range. Quantify gaps to the nearest boundary, or the overlap for ranges. Preserve one-sided limits. For differences explain documented factors separately from plausible hypotheses, and say when the cause is unknown. If bases cannot be reconciled, show both and explain why a numerical comparison is unavailable.

### 5. Technical fit in `00_master.md` §7

1. Compare every numbered requirement and duty with `docs/owners/<owner>/legends/` for the owner named in the master header. Cite the item number and the legend file and section. Use «прямое», «частично», «пробел» or «превышение уровня».
2. A requirement without proof is a gap, never counted as a match.
3. Add the list «заявлять нельзя»: skills the legends exclude or confirm only partly (read the legend's own notes; example: a framework the owner used only through its adapters).
4. Gaps are recorded where found: a new subsection of section 7 of `docs/owners/<owner>/derived/gaps_to_close.md`; a repeated gap is a reference to the earlier subsection.
5. Never edit a legend. A new fact enters a legend only from the owner's own words.

### 6. Verdict

Record the decision and its technical basis in §11 using the assessment in §7. Record format, location, contract type and pay in §§2 and 5. Follow the project `AGENTS.md` for negotiation rules, any later status changes, and questions for the recruiter.

### 7. Answer to the user (Russian, in this order)

1. Duplicate check result and any cross-profile overlap alert, including when the roles are distinct. Then show **«Компания в списке спамеров вакансиями»** for each confirmed list match, with the company’s role and a link to the list entry. Report an unavailable list explicitly. In caller mode include this result in the handoff so the caller reports it in the original chat.
2. Conditions. Highlight working time first, including the forecast when needed (step 4). Then give location, pay, contract type and visa. Show original pay alongside EUR per 160-hour month. Always include the independent pay forecast and any applicable comparison from step 4.
3. Client and recruiting company: size, place, main services.
4. The work itself.
5. Unusual requirements and non-standard terms.
6. Verdict and questions to the owner (before any reply to the recruiter).

What the text does not state is «не названо». Every inference is marked «вывод, не факт из текста».

### 8. Records and commit

Execution scope for the steps in this section. Direct intake executes all steps 1-6, including normal verification and update. In caller mode, only verified items are applied inside v-intake: verified primary materials, contact facts, the master record, and other direct records (not shared analytics) are applied and independently checked here (steps 1 and 3). Steps 2 and 4, covering shared analytics and the derived builds, snapshot, and overview checks, must NOT run inside this batch intake: they are deferred to v-update-all, which also owns the eventual commit gate (step 6); step 6 must likewise not run inside this batch intake. The handoff to v-update-all explicitly lists the changed paths, their dependencies, and the pending checks. The existing duplicate alarm behavior is unchanged; when intake is ambiguous, no files are written. Verification and hooks are never bypassed in either mode.

1. Apply «Порядок обновления вакансии» in the project `AGENTS.md` for contact records, the owner's index, affected preparation and reference materials, and analytics based on §13. Record a new contact on the day it happened. Update existing entries when the contact or vacancy is already recorded.
2. On creation and after each update of the master, create or refresh its dated full HTML snapshot under `site/public/` as specified in the project `AGENTS.md`. Before updating a same-day snapshot, verify that it belongs to the same vacancy. Preserve prior dated snapshots and rebuild the vacancy overview as the project requires.
3. Verify with commands that `00_master.md` has the template header and all 13 numbered sections, `raw/` holds the source material, and cited paths exist.
   - Verify each send in §8.4 against evidence of the actual send, including its date, channel and exact outbox paths. Keep existing §8.4 rows explicitly marked `черновик` or the project's equivalent when the linked files' status headers independently confirm draft status. Preserve those rows verbatim. Hold verification if the status or supporting evidence is ambiguous or conflicts.
   - Use the [vacancy verifier](../../../scripts/vacancy_workflow.py) `validate-outbox VACANCY_ROOT EVIDENCE` command with a private JSON file. Include only verified sends in `sent_paths`. Include all files independently confirmed as drafts in `marked_drafts`, including drafts linked in existing §8.4 rows. Both arrays contain actual vacancy-relative paths under `outbox/`. Every file must appear in exactly one of these arrays. An absent `outbox/` passes when both arrays are empty.
   - Verify each legend heading cited in §7. Check the 300-character limit on quotes in Markdown analysis outside `raw/` and `outbox/`, counting consecutive quote lines, bare `>` and intervening blank lines as one block. The header notes `> Источник` and `> Составлено` are exempt.
4. Verify the dated snapshot's SHA-256 against its master and check the rebuilt overview's links for the affected vacancy, including the snapshot, source references and time marks. Follow the project's checks for affected Markdown and HTML pairs.
5. **Verify the result before committing.** Run the checks in steps 3–4 and compare the changed files with the original inputs, the profile owner's legends, and the project instructions. Confirm that the duplicate search covered both owners and completed successfully, the originals in `raw/` are verbatim, technical claims and analytics fields have supporting sources, and the required registers were updated. Check that block 2 distinguishes confirmed working time from forecasts, agrees with §§2.4.1 and 5.3.3 and preserves seasonal shifts and day changes. Use the project's convention for an unknown format when the input leaves it unspecified. Correct failed checks and rerun them before committing.
   - Verify that each vacancy in the input has exactly one destination and one master. Confirm that distinct vacancies from the same recruiter have separate folders and all channels for the same vacancy are represented in its master.
   - **Delegated run.** The delegated executor hands off the proposed changes and check results before committing. The calling session independently checks the files and original sources with commands and authorizes the commit only after verification passes. Use the shared execution rules to resume the delegated run.
   - **Direct or fallback run.** The executing session runs the same checks against the actual files and original inputs before committing.
6. Commit only after step 5 passes. Use `docs(budov-inbound): add <Company> <Role> analysis, contact log row and gaps` (the pattern of the last commits of the project). **No `git push`.** Do not skip pre-commit hooks.

## Final token report

End the user-facing result of every invocation with the [shared token savings report](../../../shared/codex-qwen.md#token-savings-report), including duplicate alarms, fallback, and other stops.

## Extensions — only on request

Pitch (30 seconds and 2 minutes), questions for the recruiter's call, outreach draft, negotiation advice, company research, hidden client hypothesis, technology-to-project hypotheses, test task → [Inline procedure: requested intake extensions](reference.md).

## Rules

1. Evidence: every statement about the owner cites a legend file and section; about the vacancy — a quote; about a company — a source and the date of the search.
2. A result from a subagent or another model pool is checked with a command before it is reported.
3. Terminology: a role is always named with the entity («рекрутёр Shaik Ahmed, площадка TechTree»); one phenomenon — one designation.
4. Write only to paths authorized by the vacancy workflow in the project `AGENTS.md`, including required local site artifacts.
