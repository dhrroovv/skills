# Changelog

- 2026-11-22: Initial version (Python 3.12, uv flat layout, ruff, pyright, Pydantic rules, Docker scaffold).
- 2026-11-22: Underscores allowed to join words in names; leading underscore reserved for internal methods/functions only; dropped UPPER_SNAKE constants rule.
- 2026-11-24: Added Directory boundaries (application package holds only runtime code; tests, migrations, scripts, docs sit beside it at the root).
- 2026-11-24: On scaffold, pick a GitHub account already logged in on this machine (ask when there are several) and store that identity only in the new repo.
- 2026-11-30: Folded modern-python in (PEP 723 scripts, uv dependency commands, migration when asked). Kept flat layout and Python 3.12. Dropped default src layout, cookiecutter, Makefile, and the coverage gate.
- 2026-11-30: Type checking moved from pyright to ty, including the scaffold dev dependency and the finish checks.
