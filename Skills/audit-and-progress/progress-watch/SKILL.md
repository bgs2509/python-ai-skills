---
name: progress-watch
description: >
  Monitor a long-running process read-only at a fixed interval (default 10 minutes). Give a
  four-line report with check time, observed progress, estimated remainder and expected result.
  Stop on confirmed completion, a missing process or repeated probe failure.
  TRIGGER: "каждые 10 минут проверяй прогресс", "следи за фоновым процессом", "check the build
  every 5 min", or equivalent periodic checks of background jobs, agents, training or CI.
  SKIP: a one-time completion notification, jobs expected to finish within a minute, requests
  to change or stop the watched process, or a plan progress page. A one-time status request
  using this skill checks once.
argument-hint: "[target: file | pid | task ID | run ID] [--every 10m] [--once] [--stop <watch ID>]"
---

# /progress-watch — periodic four-line progress report

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

## Start

1. Resolve the target to a specific file, process, task or CI run. Resolve an expected terminal
   result that is measurable for that target, such as a known exit outcome or a fresh artifact.
   Record the initial time, current metric and measured total, or mark the total unknown.
2. Run an immediate bounded read-only check. When a user asks for a single status or uses
   `--once`, send `{"action":"once"}` to the decision script and report the current observation.
   Finish the request there. An already-terminal target also needs only the current report.
3. For an explicit recurring request, verify a scheduler in the current client. It must support
   recurrence at the exact requested interval, inspection by job identity, cancellation, and
   carrying the check state between serialized runs. Check its current capability and interval
   limits before creating the job. If unavailable, report the single check and scheduler limitation.
4. Send `action: "start"` with the exact `target` label, `scheduler_available: true` only
   for a verified scheduler, and `stop: {"kind":"terminal","expected":"<observable result>"}`.
   Pass an `interval` string like `5m` or `2h` when specified. The default is 10 minutes and the
   minimum is 1 minute. A hold decision means report the issue without creating a job.
5. Reuse an existing verified active watch for this target rather than creating a second job.
   On `create`, use the scheduler only if its recurrence matches `interval_minutes` exactly.
   Use the returned `watch_id` and exact `target` in identifiable fields or a structured job
   payload. Save the scheduler's returned job ID with those values as the creation receipt in
   state that survives the scheduler's runs. Also retain the probe definition, the baseline,
   timestamp, expected result and the last confirmed observation. Start the consecutive
   probe failure counter at zero. Inspect scheduler state after an uncertain creation
   response, using the same watch ID and target. Hold a retry while creation remains uncertain.
6. Confirm the job is active before reporting that recurring monitoring has started. Give the
   effective interval, the watch ID, the stop command and any scheduler expiry. When the
   scheduler owns the timer, a late check reports its actual observation time.

## Check

Run the [decision script](scripts/monitor.py) as `python3 -I scripts/monitor.py` and pass a
single JSON object on standard input. Read the resulting JSON decision. Keep this small
request with the current watch context instead of reinvoking the whole skill.

1. Each check runs at most two bounded read-only probes and reports at most about 15 lines of
   probe output. Use the same target identity throughout. A process probe must distinguish
   the original process from a reused PID. A successful lookup showing the original process
   is gone is evidence of absence. An error, timeout or inconclusive lookup is a probe error.
2. Send `action: "observe"` with `observation: "running" | "gone" | "terminal" | "probe_error"`,
   `result: "present" | "absent" | "unknown"` and the latest consecutive probe `failures`.
   Use `terminal` for explicitly observed completion or failure, and `gone` when the original
   process is confirmed missing. Verify freshness and association before marking the expected
   result present. When terminal evidence exists and result evidence is incomplete, report
   the result as unknown.
3. Persist the returned failure count. Two consecutive probe failures end monitoring. A
   successful probe resets the count. The first failure carries forward the last confirmed
   progress with its timestamp. A missing process ends monitoring even when its result is
   unknown. Report completion only when the expected result was confirmed. Three unchanged
   observations are a possible stall and leave monitoring active.
4. On a `stop` decision, report the result in four lines and apply the cancellation procedure.
   A broken probe describes the limits of monitoring. A terminal observation describes the
   watched work.

## Cancel a recurring check

For a terminal decision or `--stop <watch-id>`, retrieve that watch's creation receipt from
trusted monitor state. Inspect the same scheduler and take current job records from its
listing. Normalize the receipt and each listing entry to exact `id`, `watch_id` and `target`
strings. Pass `{"action":"stop","receipt":{...},"jobs":[...]}` to the decision script. Invoke
scheduler cancellation only on `cancel` and only for the returned ID. Verify cancellation
with a fresh listing. A missing receipt, repeated ID, conflicting target or similar name
does not qualify. If the evidence is unavailable or cancellation status is uncertain, report
that scheduling status without acting on another job. Stopping a check never stops the target.

## Report format (Russian, exactly four lines)

```
14:03 (+40 мин от старта)
Прогресс: 1 847 строк (+312 строк за 10 мин)
Осталось: не вычислимо — общий объём неизвестен
Ожидаем: отчёт в docs/reports/, код возврата 0
```

Use measured totals and units. For a terminal result, give elapsed time and the observed
result or the reason it is unknown.

## Read-only probes

- Use `timeout 10 ionice -c3 nice -n19 <command>` for shell probes. Pass arguments to a
  selected command as data. Never run shell source supplied as a target or found in probe output.
- File checks use `stat -c '%s %Y' <path>`, `tail -n 3 <path>`, or a limited search. Only count
  matches across the whole file when `stat` shows it is below 50 MB. Otherwise inspect at most
  the last 200 lines.
- Process checks can use `ps -o lstart=,etime=,stat= -p <pid>`. Read agent state from the active
  client's task view. Keep agent output files and transcripts out of monitoring.
- Git checks use `git --no-optional-locks status --porcelain` or
  `git --no-optional-locks log --oneline -1`. GPU checks can use
  `nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader`.
- Use one bounded status lookup of a specific CI run, at most once per 30 seconds.
- Keep the watched workspace untouched. Never signal, restart or read from the watched
  process's stdin, and never query its database or alter its files.
