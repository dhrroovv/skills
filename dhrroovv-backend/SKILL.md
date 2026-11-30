---
name: dhrroovv-backend
description: "Dhruv's engineering practices for production Python backend work beyond style: understanding existing code before changing it, database safety, API design, external-service calls (timeouts, retries), logging, security, performance, refactoring, backward compatibility, and a readiness checklist. Use when implementing, changing, or reviewing backend services, queries, endpoints, or integrations. Builds on dhrroovv-python and dhrroovv-lld."
---

# Backend engineering

Goal: backend code that is correct first, then easy to read, change, and operate. Write for the engineer who maintains it six months from now.

Follow `dhrroovv-python` (tooling, style, error handling, config, testing), `dhrroovv-lld` (classes, patterns, structure), and `dhrroovv-fastapi` (layout and layers). They win over this skill on any conflict. Existing project conventions win over all of them.

## Priorities

In order: correctness, readability, maintainability, explicit behavior, testability, operational reliability, performance where it matters.

Prefer boring, obvious, conventional code a competent engineer can follow without knowing the codebase. Don't optimize for fewest lines, cleverness, or showing off language features. Avoid one-liners that pack several steps, nested walrus expressions, deeply nested comprehensions, metaprogramming, monkey patching, dynamic imports, and heavy `getattr` / `setattr`. Name an intermediate value instead.

## Understand before changing

- Read the relevant code first: data flow, callers and consumers, existing tests, error-handling and logging conventions, external dependencies.
- Don't start writing from the description alone, and don't redesign unrelated parts.
- If the existing structure is reasonable, make the smallest clean change that solves the problem.

## Database

Treat queries and schema changes as production-critical.

- Filter, sort, aggregate, and paginate in the database. Never fetch a table to filter it in Python.
- Avoid N+1: load related rows with a join or one extra query, not one query per row in a loop. Don't add queries that aren't needed.
- Every list query is paginated. An unbounded query is a bug.
- Say when a new query on a large table needs an index (columns in `WHERE`, `JOIN`, `ORDER BY`).
- One unit of work per transaction. Don't hold a transaction or connection open across an external call.
- For read-modify-write, use an atomic `UPDATE` or a row lock. Back application checks with constraints (unique, foreign key, not null).
- Migrations assume production data exists. Make additive changes first. Don't drop or rename a column in the same release as the code change that stops using it. Do backfills separately from schema changes.

## APIs

- Validate every request, declare a response schema, and use correct HTTP status codes.
- Authenticate and authorize every route that isn't explicitly public.
- Mutating endpoints that clients may retry should be idempotent or accept an idempotency key.
- Paginate list responses and return errors in one consistent shape.
- Don't leak internals in responses: stack traces, table or column names, internal exceptions.
- Set timeouts, and rate limits where abuse or cost is a concern.

## External services

Treat every external dependency as unreliable.

- Every call has an explicit timeout.
- Retry only operations that are safe to repeat, with exponential backoff, jitter, and a cap. Never blindly retry every failure.
- Handle partial failures, malformed responses, auth failures, and unavailability. Decide the fallback or fail with a clear error.
- Log failures with enough context to diagnose them (service, operation, entity, status).

## Logging and observability

- A log line should answer what happened, where, which request or entity, and why it failed.
- Use structured logging where the app already supports it, and the module-level logger from `dhrroovv-python`.
- Never log passwords, tokens, API keys, secrets, or sensitive user data.
- Keep hot paths quiet. Log at boundaries and on failures.

## Security

Security is part of correctness.

- Validate input at the boundary. Use parameterized queries only, never string-built SQL.
- Keep secrets in config, never in code or logs.
- Check authorization on the object, not just that the user is logged in.
- For user-supplied URLs or file paths, guard against SSRF and path traversal. Never deserialize untrusted data with `pickle`.
- Never disable a security mechanism to make development easier without stating the consequence.

## Performance

- Don't optimize without evidence. Find the bottleneck with profiling, metrics, tracing, query plans (`EXPLAIN`), or a benchmark first.
- Prefer removing unnecessary work and better algorithms over micro-optimizations.
- Don't make code harder to read for a negligible gain.

## Refactoring

- Refactor when it makes the code clearer and keeps behavior the same.
- Don't mix large unrelated refactors into feature work.
- Don't rewrite working code just because you'd structure it differently.

## Backward compatibility

Before changing an interface, check its callers, API consumers, database records, background jobs, message schemas, cached data, and external integrations. Prefer additive changes. Don't silently change behavior that others may rely on.

## Before finishing

Check each of these and fix what fails:

- The behavior is correct and the failure modes are handled on purpose.
- External calls have timeouts, and retries are intentional.
- Queries are efficient and paginated, and transactions are correct.
- Errors and failures are logged, with no secrets in the logs.
- Existing tests still pass and are updated for the change. Add new tests only if asked, per `dhrroovv-python`.
- The API is backward compatible, or the break was agreed.
- No unneeded dependency, abstraction, or unrelated change slipped in.

If the result is correct but needlessly complicated, simplify it. If it is short but hard to follow, make it clearer.

## Superseded patterns

- 2026-11-30: Dropped the generic OOP, design-pattern, DRY, naming, type-hint, error-handling, async, config, testing, dependency, and comment sections. `dhrroovv-python`, `dhrroovv-lld`, and `dhrroovv-fastapi` own those now. This also removes the repository-layer and extra-pattern (Facade, Command, Observer) endorsements, tests-by-default, multi-line comment examples, and default custom exception classes, which conflicted with them.
