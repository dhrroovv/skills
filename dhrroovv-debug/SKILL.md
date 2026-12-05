---
name: dhrroovv-debug
description: "Dhruv's evidence-first debugging loop (Cursor Debug mode for Claude): form hypotheses, add tagged log probes, reproduce, read the logs, fix only the confirmed root cause, verify, then strip every probe. Use when a bug is reproducible but its cause is not obvious from reading the code, after a fix attempt failed, for regressions, race conditions, async ordering, performance or memory problems, or when the user says debug, why is this failing, or it still doesn't work. Skip for bugs with a clear stack trace pointing at the cause."
---

# Debug loop

Goal: find the root cause from runtime evidence, not from guessing. Never edit behavior until logs confirm a cause.

Helpers live in `scripts/` next to this file. Run them with `uv run --script <skill dir>/scripts/debugctl.py <cmd>` (called `debugctl` below). Probe snippets per language are in `references/probes.md`.

## 1. Frame

- Get the symptom, expected vs actual behavior, error text, and how it is triggered. Ask only for what you cannot find yourself.
- Read the relevant code and recent changes (`git log`, `git diff`) first.
- Run `debugctl start`. It prints a session id and a log file under `.debug/` (git-ignored).

## 2. Hypotheses

Write 3 to 5 numbered hypotheses (H1, H2, ...), including at least one you doubt. For each, say what log output would confirm it and what would reject it. Show the list to the user in a few lines, then continue without waiting.

## 3. Instrument

Add probes that test the hypotheses. Rules:

- Wrap every probe in comments with the markers `DEBUG-PROBE[<id>] BEGIN` / `DEBUG-PROBE[<id>] END`, or a trailing `DEBUG-PROBE[<id>] LINE` on a one-line probe. Untagged probes can't be cleaned up, so never add one.
- A probe must not change behavior: no new control flow, no swallowed exceptions, no mutation, no extra I/O on the hot path beyond the log write. Guard it so a logging failure can't break the code.
- Each record is one JSON object with `hypothesis` (H1), `label` (what point in the code), and `data` (the values that decide the hypothesis). Add a timestamp when ordering or timing matters. The collector also adds `ts`.
- Log values, shapes, and decisions, not whole objects. Never log secrets, tokens, or personal data; log lengths, types, or hashes instead.
- Sink: append NDJSON to the session log file. If the code can't write files (browser, sandbox, container), start the collector in the background (`debugctl start` prints the command) and POST to `http://127.0.0.1:7777/log`. A containerised app reaches the host at `host.docker.internal`.
- Keep it small: the fewest probes that separate the hypotheses.

## 4. Reproduce

- Run `debugctl clear <id>` before each attempt so logs from different runs don't mix.
- Reproduce it yourself whenever you can: a failing test, a script, `curl`, the app's CLI, or the browser tools (console and network). Prefer the smallest repro that shows the bug.
- Only when you cannot (needs the user's device, account, or UI), give the user numbered steps and wait for them to say it's done.
- For races and intermittent bugs, reproduce several times.

## 5. Analyze

- Run `debugctl logs <id>` and read the evidence. Give each hypothesis a verdict: CONFIRMED, REJECTED, or INCONCLUSIVE, citing the log records that decide it.
- If none is confirmed, form new hypotheses from what the logs showed, add or move probes, and loop to step 3. Do not fix on a hunch. After 3 rounds without a confirmed cause, stop, clean up, and report what was ruled out and what you need.

## 6. Fix and verify

- Make the smallest change that fixes the confirmed cause. Leave the probes in while verifying.
- Reproduce again. The logs must show the old failing path is no longer taken, not just that the symptom is gone.
- Run the project's tests. Add a regression test when the bug is testable.
- If the repro is manual, ask the user to confirm before cleanup.

## 7. Clean up (always)

Do this on success, on giving up, and when the user abandons the task.

1. `debugctl cleanup --all --purge` removes every probe and the log files.
2. `debugctl check` must report clean.
3. `git diff` must show only the real fix (and the test).
4. Stop the collector if you started it.

Report: the root cause, the evidence that proved it, the fix, and how it was verified.

## Stop hook

A Stop hook (`debugctl install-hook`, user-level, installed once) blocks finishing while any marker remains. If it fires, run cleanup. To deliberately keep probes for now, tell the user and create `.debug/ALLOW`.
