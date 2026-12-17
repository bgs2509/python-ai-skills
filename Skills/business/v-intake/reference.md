# Extensions of /v-intake — run only when the user asks

Every extension uses facts that the owner's legends confirm. A fact absent from the legends is a question to the owner, never a claim.

Put outreach, replies, cover letters, CV variant PDFs, presentations and test task solutions in the vacancy folder's `outbox/` and record actual sends and their file paths in `00_master.md` §8.4. Keep unsent versions marked as drafts in their file headers. Store preparation such as pitch notes, call questions and research at the folder's top level. Before writing to an existing offer, check that it has a master and follow the project update procedure for affected records and snapshots. [Intake procedure](SKILL.md#4-folder)

For an extension with new source material, follow the storage rules for `raw/` and `raw/media/`, then cite the source from the master by line range or time mark. [Intake procedure](SKILL.md#4-folder)

## 1. Pitch

1. Language: English. Two lengths: 30 seconds (about 75 words at 150 words per minute — the speed assumed in the project's voice texts, not measured) and 2 minutes.
2. Short sentences that are easy to say aloud.
3. Keywords: as many exact words from the vacancy as the legends confirm.
4. Metrics: **business** metrics (cost, availability, quality of answers), not engineering metrics. Numbers only from the owner's legends.
5. Training or fine-tuning of models: before writing, ask where and when it happened; the legend section that holds the answer is the only source.

## 2. Questions for the recruiter's call

Questions the recruiter will ask the owner, built from the gaps in `00_master.md` §7.2, with a short legend-based answer for each. Questions about conditions are kept for after interest is confirmed.

## 3. Outreach draft (`outbox/ГГГГММДД_<кому>_outreach.md`)

Sells technical skills. No questions about format, location, contract type or pay (`AGENTS.md`, «Условия работы — предмет переговоров»). Before sending, `contacts_log.md` is checked again.

## 4. Negotiation advice

Use the independent forecast in SKILL.md as the market baseline. Only on request, suggest a negotiation range separately, accounting for the owner’s confirmed expectations and contract risks. Explain both bounds and convert them using the intake rules.

## 5. Company research

Patents, scientific results, technologies, conference talks, key people, products. Each item: a source and the date of the search. Quotes verbatim with the article they came from. Without logging in to LinkedIn. Follow the [public lookup procedure](../../../shared/codex-qwen.md#public-web-lookup) within the authorized evidence scope. Confirm claims against opened sources.

## 6. Hidden client hypothesis

When the client is not named: list the clues (offices, stack, wording, recruiter's other posts) and a candidate. Mark it «гипотеза, не опознание»; a hypothesis is never used in the stop-list check, the answer or the report as a fact.

## 7. Technology-to-project hypotheses

When the owner confirms a technology but not the project: list the legend projects where it most plausibly fits, with the reasoning. Mark it as a hypothesis; the result goes into the legend only after the owner's confirmation.

## 8. Test task

First state the assumption about what the client does, what services it has and what problems it may have; then a task that matches the vacancy and shows the owner's confirmed experience. Mark every assumption.

### Forecast checks

Assume comparable remote contracts support EUR 350–500/day, most likely EUR 400/day at eight hours. At 160 hours the forecast is EUR 7,000–10,000/month, most likely EUR 8,000.
- A request for a day rate leaves confirmed pay unknown. Keep the forecast in §5.1 only and exclude it from reported pay data.
- If the recruiter offers EUR 320/day (EUR 6,400/month), retain that same forecast. The offer is EUR 80/day or EUR 1,600/month below the most likely value and EUR 30/day or EUR 600/month below the lower bound. A regional cap could explain it, but the cause is unknown.
