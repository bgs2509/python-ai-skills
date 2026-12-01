---
name: vacancy-intake
description: >
  Analyse one incoming job offer for the ML_CAREER_2026 project: split the pasted recruiter
  message from the vacancy text, compare the vacancy with every vacancy already in the project
  (duplicate alarm, stops on a match), check the stop-list, then write the four-file analysis
  folder with a technical-fit verdict against the owner's legends; source material is kept
  only in the folder's raw/ and cited from the analysis; everything the owner sends (letters,
  replies, CV, cover letter) is kept only in the folder's outbox/.
  TRIGGER when: the session is in ML_CAREER_2026 and the user pastes a recruiter message or a
  vacancy text, gives a path to a vacancy .pdf/.docx or a vacancy URL, or says "new vacancy" /
  "новая вакансия" / "новое предложение".
  SKIP when: the work is about legends, résumé or LinkedIn profile text, outgoing search for
  companies, or a vacancy that is already analysed and only needs a pitch (use the extension
  list in reference.md directly).
---

# /vacancy-intake — incoming job offer analysis (ML_CAREER_2026)

> Executes the procedure that used to live in the project `AGENTS.md`, section «Порядок разбора входящего предложения». The project `AGENTS.md` keeps a pointer to this skill and the cross-cutting rules (stop-list, «условия работы — предмет переговоров», reconnaissance rules); read them there, do not copy them here.
> Output documents are in Russian (project language); this file is in English (repository rule).

## Required runner

Start each `vacancy-intake` invocation with `codex-qwen` at reasoning effort `medium`. This requirement takes precedence over general role-based routing. Select the Qwen model variant for `medium` from the `spark-qwen` profile's model catalog with `--model` and explicitly set `-c model_reasoning_effort=medium`. In a non-interactive shell, use `codex --profile spark-qwen` to launch the same profile.

A session already using the required Qwen model and effort runs the skill directly. For a delegated run, pass the active project worktree, the original inputs, and the applicable project instructions. If Qwen fails to start, the required model or effort is unavailable, or Qwen is too slow, continue with the current model. Switch early enough to meet any user deadline. Treat repeated connection failures or two consecutive normal progress checks without substantive progress as too slow.

Confirm that the delegated Qwen process has stopped before the current model writes. Inspect the worktree and any existing local commits, then continue from verified progress. The duplicate alarm and all pre-commit checks still apply.

## Preconditions

1. `docs/owners/` exists in the working directory. If not, stop: this is not ML_CAREER_2026.
2. **Owner of the profile:** default `docs/owners/2026-10-budov/`. The archive owner (`2026-08-gennady-archive`) only when the user says so. Facts of one owner's legends never confirm the other's (`AGENTS.md`, «Несколько владельцев профилей»).

## Procedure

### 1. Split the pasted text

Separate: recruiter message / vacancy text / the owner's own reply / **restatement of the owner's profile**. A whole conversation pasted as one piece (both sides) goes to `raw/` as it came; a letter or document the owner sends on its own goes to `outbox/` (step 4). A letter that lists the owner's own projects and numbers back to them (gateway failover, token cost, retrieval metrics) is the recruiter's flattery, often machine-generated from the profile: mark it «пересказ профиля, не требования вакансии» and never extract requirements from it.

If only the letter exists, get the full text: the vacancy URL, a `.pdf` (`pdftotext -layout`), a `.docx`. Do not log in to LinkedIn and do not construct profile addresses (`docs/shared/linkedin_guide/07_people_search_safety.md`). Text unavailable → say so and ask.

### 2. Duplicate alarm — before anything is written

1. Take keys from the new vacancy: client or company, recruiter name, platform, vacancy URL or ID, 3–5 distinctive requirement phrases.
2. Search **all** owners, not only the current one:
   `grep -r -i -l --include='*.txt' --include='*.md' -e "<key1>" -e "<key2>" docs/owners/*/job_search/inbound_offers/*/01_vacancy.md docs/owners/*/job_search/inbound_offers/*/03_recruiter_contact.md docs/owners/*/job_search/inbound_offers/*/raw`
   — vacancy texts and recruiter messages live verbatim only in `raw/`, so without `raw/` the alarm goes blind;
   and the same keys over `docs/shared/contacts_log.md docs/shared/analytics/recruiter_keywords.md` (`grep` exit 1 means no match, not an error; plain `grep` because `rg` exists only as a Claude Code shell function). Read only the files `grep` returned. A hit that only mentions the key in passing (another vacancy naming the same company) is still reported: the user decides.
3. **Any match on client, recruiter, URL or ID, or on at least half of the requirement phrases is an alarm**, including a match in another owner's folder (the same vacancy or the same recruiter reaching two similar profiles — the very case `contacts_log.md` exists for).
4. On an alarm, print this block first and **stop**:
   - `ТРЕВОГА: возможный дубликат`;
   - for each match: the file path, the keys that matched, same owner or other owner;
   - what is identical and what differs (vacancy text, recruiter, client, date).
   Create no folder, add no row to `contacts_log.md`, draft no reply. Continue only after the user says to.
5. No match → write «Совпадений нет (проверено <дата>, <N> файлов)» in `00_report.md`.

### 3. Stop-list and contact log

The stop-list is the only filter that can close a vacancy at once (`AGENTS.md`, «Стоп-лист»). Check the client, the recruiter's employer and `docs/shared/contacts_log.md`. Client not named → write «заказчик не назван, проверить нельзя».

### 4. Folder

`docs/owners/<owner>/job_search/inbound_offers/ГГГГММДД_Компания-Площадка_Роль/`, date = today. Use the names that appear in the text; never invent a client. Files and skeletons — `template.md`.

**Source material lives only in `raw/`** (project `AGENTS.md`, the `inbound_offers/` paragraph). Create `raw/` first and save everything as it came:

- pasted text (recruiter message, vacancy, the owner's reply, a client's answer) — verbatim, `raw/ГГГГММДД_<откуда>.txt`;
- `.pdf` / `.docx` — the file itself plus its text (`pdftotext -layout` → `.txt` of the same name);
- a file the user points to outside the project (`~/Downloads/…`) — copied into `raw/`; a call recording `.mp3` too (it stays out of git, `.gitignore`: `**/raw/*.mp3`); a video `.mp4` is not copied, its path is cited;
- call transcripts and **translations of any of these** — a translation is the Russian version of the source, not analysis; it goes next to the original.

**Everything the owner sends lives only in `outbox/`** (project `AGENTS.md`, the same paragraph): letters and messages to the recruiter or the client, answers to their questions, cover letters, the CV exactly as sent (a copy of the PDF; the `.tex` source of truth stays in `docs/owners/<owner>/resume/`), presentations, test task solutions — drafts and sent versions alike. Create `outbox/` when the first outgoing document appears, not before.

- file name `outbox/ГГГГММДД_<кому>_<что>.<ext>` (date = written or sent; e.g. `outbox/20261102_james_cover_letter.md`, `outbox/20261102_storyful_cv.pdf`); a new version of a sent document is a new file, the sent one is never edited;
- the header of a text file: date, status (`черновик` / `отправлено <дата>, <канал>`), addressee, language, attachments;
- the sent CV: copy the very PDF that went out at the moment of sending, never regenerate it later;
- the log «what went out and when» is the section «Исходящие» of `03_recruiter_contact.md` (`template.md`);
- facts in an outgoing document follow the owner's legends (`AGENTS.md`, «Правила согласования слоёв»).

Outside `raw/` and `outbox/` there is only analysis: a quote is at most one sentence (≈ 300 characters) and always cites `` `raw/<файл>`, строки N–M `` (a call — its time mark); a call is retold with time marks, never copied.

1. `00_report.md` — summary and the **verdict on technical fit**;
2. `01_vacancy.md` — numbered duties and requirements, each a quote of at most one sentence or a short restatement with its line range in `raw/`; then the conditions section «справочно, на вердикт не влияет», whose original values also cite `raw/` lines. `02_tech_fit.md` cites this numbering — once written, never renumber;
3. `02_tech_fit.md` — line-by-line check of the vacancy requirements against the owner's legends; **the ground of the verdict**;
4. `03_recruiter_contact.md` — recruiter, notes, the path of the message in `raw/` and the log of `outbox/`, no message text;
5. `profile_company.md` — only when the client is known;
6. `outbox/ГГГГММДД_<кому>_outreach.md` — only on request: it sells skills and contains no questions about conditions. (Folders made before 2026-11-02 keep the old name `outbox/04_outreach_draft.md`.)

Folder already exists for this vacancy (the user confirmed after an alarm) → update the files, do not create a second folder.

#### Conversions inside the vacancy description

The vacancy text stays verbatim in `raw/`. Every time zone and every pay figure in it gets its conversion **in the conditions section of the same file, next to the original value** (the original is kept), and the answer to the user repeats it in block 2.

1. **Time zones → Turkish time** (`Europe/Istanbul`, the owner's zone, fixed UTC+3 all year). Convert with the tool, not from memory: `TZ=Europe/Istanbul date -d 'TZ="<IANA zone>" <YYYY-MM-DD> <HH:MM>' '+%H:%M'`. Vague phrases («US business hours», «EST overlap») → the hours of the stated zone, converted. A zone with daylight saving time (the employer's side changes, Istanbul does not) → give two values, for the date of the analysis and for the other season, and say which is which. Zone not named → «часовой пояс не назван».
2. **Pay → euro per month at 40 hours a week, 4 weeks a month (160 hours a month).** Hourly × 160; daily × 20 (8 hours a day); weekly × 4; annual ÷ 12; monthly as stated. Pay stated for another load (part-time, hours a week named) → convert through the hourly rate, then × 160, and say so. Show the original, the arithmetic and the result, e.g. «400 GBP в день × 20 = 8 000 GBP в мес → ≈ N EUR в мес (курс …)».
3. **Rate:** take the reference rate (ECB) for the day of the analysis from a source you can open, and write the rate, the source and the date next to the result. Rate unavailable → write the pay in its own currency per month and «курс не получен»; never guess a rate. Pay already in euro → only the monthly conversion.
4. **Gross or net, with or without taxes, employer contributions** — as stated; not stated → «не названо». The conversion is arithmetic on the posted figure, not an estimate of take-home pay.
5. A range stays a range (both ends converted). A bonus, share of sales or other variable pay is not folded into the monthly figure; it is listed beside it.

### 5. `02_tech_fit.md`

1. Check every requirement and duty against `docs/owners/<owner>/legends/` only. Each confirmation names the file and the section number. Labels: **прямое / частично / пробел / превышение уровня**.
2. A requirement without proof is a gap, never counted as a match.
3. Add the list «заявлять нельзя»: skills the legends exclude or confirm only partly (read the legend's own notes; example: a framework the owner used only through its adapters).
4. Gaps are recorded where found: a new subsection of section 7 of `docs/owners/<owner>/derived/gaps_to_close.md`; a repeated gap is a reference to the earlier subsection.
5. Never edit a legend. A new fact enters a legend only from the owner's own words.

### 6. Verdict

By technical fit only. Format, location, contract type and pay go to the reference section and **never** change the verdict. Forbidden wording: «отброс по формату», «релокация не рассматривается». The reply to the recruiter has no questions about conditions.

### 7. Answer to the user (Russian, in this order)

1. Duplicate check result.
2. Conditions: location, pay, contract type, visa, time zone — with the conversions from step 4 (Turkish time, euro per month at 160 hours), original values beside them.
3. Client and recruiting company: size, place, main services.
4. The work itself.
5. Unusual requirements and non-standard terms.
6. Verdict and questions to the owner (before any reply to the recruiter).

What the text does not state is «не названо». Every inference is marked «вывод, не факт из текста».

### 8. Records and commit

1. Row in `docs/shared/contacts_log.md`, the same day.
2. Row in the owner's index `docs/owners/<owner>/job_search/inbound_offers/README.md` when it exists (folder, date, recruiter, role, verdict).
3. Keywords: append the vacancy to `docs/shared/analytics/recruiter_keywords.md` by the rule written in that file.
4. Check by command, not by reading: the four files exist; `raw/` exists and holds the source; the files in `outbox/` and the `outbox/<файл>` paths in the section «Исходящие» of `03_recruiter_contact.md` are the same set (`ls outbox/` against `grep -o 'outbox/[^`]*'`; a name-based search for letters at the folder top level is not a check — preparation files such as `10_cover_letter_requirements.md` match it); every `raw/<файл>` cited in the folder's files exists (`grep -o` the paths, `test -e` each); no quote block outside `raw/` is longer than 300 characters (consecutive `>` lines, bare `>` and blank lines between them count as one block; header notes `> Источник`, `> Составлено` excepted); every legend section cited in `02_tech_fit.md` exists (`grep` for the heading).
5. **Verify the result before committing.** Run the checks in step 4 and compare the changed files with the original inputs, the profile owner's legends, and the project instructions. Confirm that the duplicate search covered both owners and completed successfully, the originals in `raw/` are verbatim, technical claims and analytics fields have supporting sources, and the required registers were updated. Use the project's convention for an unknown format when the input leaves it unspecified. Correct failed checks and rerun them before committing.
   - **Delegated run.** Qwen hands off the proposed changes and check results before committing. The calling agent independently checks the files and original sources with commands and authorizes Qwen to commit only after verification passes. Resume a delegated non-interactive run with `codex exec resume` using the same profile, model, and effort.
   - **Direct or fallback run.** The executing session runs the same checks against the actual files and original inputs before committing.
6. Commit only after step 5 passes. Use `docs(budov-inbound): add <Company> <Role> analysis, contact log row and gaps` (the pattern of the last commits of the project). **No `git push`.** Do not skip pre-commit hooks.

## Final token report

End every invocation with a short line in Russian labeled «Экономия токенов текущей модели», including duplicate alarms, fallback, and other stops. Report Qwen's measured input plus output tokens when available, including resumed attempts. Count cached input only once.

Estimate savings as the current model's input plus output tokens for a comparable run without delegation, minus its measured input plus output tokens for this run, including delegation, verification, and fallback overhead. Name the comparison basis and mark estimates. Report a negative result as extra tokens spent. If Qwen did no useful work, report `0` tokens saved through delegation. If Qwen contributed but the usage or comparison basis is missing, report «экономию не удалось оценить» and give any measured usage you have.

## Extensions — only on request

Pitch (30 seconds and 2 minutes), questions for the recruiter's call, outreach draft, salary range, company research, hidden client hypothesis, technology-to-project hypotheses, test task → `reference.md`.

## Rules

1. Evidence: every statement about the owner cites a legend file and section; about the vacancy — a quote; about a company — a source and the date of the search.
2. A result from a subagent or another model pool is checked with a command before it is reported.
3. Terminology: a role is always named with the entity («рекрутёр Shaik Ahmed, площадка TechTree»); one phenomenon — one designation.
4. Writes stay inside `ML_CAREER_2026/docs/`.
