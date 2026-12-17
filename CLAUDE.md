# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project purpose

`cmpltrnd` is a Django 6.1 complaint trending tool for a **regulated quality system** (FDA QMSR / ISO 13485, Part 11-style expectations):

- **Monitors** watch complaint codes and products. When a statistical method trips (Mann-Kendall, p-chart, more later), they raise a **signal**.
- **Analysts** use the evaluator to drill into the sub-populations (lot, site, region, variant and so on) that drive a signal.
- **Dashboards** give stakeholders a quick view of product health.

Complaint data lives on Snowflake. The plan is for a scheduled job to **sync it into local tables**, so monitors always run on local data and their runs can be reproduced. Development uses SQLite (`db.sqlite3`).

The frontend will be server-rendered Django templates with **HTMX** for drill-downs and **Plotly** for charts. There won't be a separate front-end app.

## Layout

- `cmpltrnd/settings/`: `base.py`, `dev.py` and `prod.py`.
  - `manage.py` defaults to `dev`. `asgi.py` and `wsgi.py` default to `prod`.
  - `prod` requires the `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS` environment variables.
- `apps/<name>/`: the Django apps. Each `AppConfig.name` is `apps.<name>`, but the app label is the bare name (for example `accounts.User`). The apps are:
  - `accounts`: the custom `User` (`AUTH_USER_MODEL = 'accounts.User'`). Roles are Groups: Admin, Monitor Owner, Analyst, Stakeholder.
  - `catalog`: master data, including product family → product, the complaint code hierarchy, and sites and regions.
  - `complaints`: the complaint fact table, denominators (units shipped), the source interface and Snowflake sync, and time-series builders.
  - `monitors`: Monitor Manager, for monitor definitions, versions and runs.
  - `alerts`: signal records and their lifecycle. It isn't called "signals" because that would clash with `django.dispatch` signals.
  - `evaluator`: sub-population drill-down for a signal.
  - `dashboards`, `notifications`, `audit`: product health views; alerts and digests; and audit history, e-signatures and audit-trail views.
- `trending/`: a pure-Python statistics engine. **It must never import Django.**
  - Methods subclass `trending.base.Method` and are added to the registry with `@register`. A new method module also has to be imported in `trending/__init__.py`, or it won't register.
  - `evaluate(TrendInput, params) -> Result(signal, stats, plot_data, message)`. Unknown parameters raise `ValueError`.
  - `TrendInput.denominators` is optional. Rate methods (the p-chart) require it, and Mann-Kendall uses rates when it's given.
  - It currently uses only the standard library, with normal-approximation p-values via `math.erfc`.
- `templates/` and `static/` hold project-level templates and assets.

Most apps are still empty scaffolds. The roadmap is: catalog and complaint models with seed data → Monitor Manager CRUD and runs → alerts lifecycle → dashboards → evaluator → notifications and Snowflake sync → e-signatures and reports.

## Model design and regulated-design rules

The app dependency direction is `catalog ← complaints ← monitors ← alerts`, and `audit` is used by all of them. Never import against that direction.

- **Immutability is enforced in the models.** It isn't just a convention. Locked records raise `apps.audit.exceptions.ImmutableRecordError` from `save()` and `delete()`. The locked records are:
  - non-draft `MonitorVersion`s, including their criteria and scope
  - finished `MonitorRun`s
  - closed `Signal`s
  - `SignalNote`s
  - `ESignature`s

  Bulk `QuerySet.update()` and `QuerySet.delete()` bypass these guards, so don't use them on these models.
- **Monitor versioning:**
  - `Monitor.create_draft(user, change_reason)` copies the approved version, including its scope and criteria.
  - `MonitorVersion.approve(user, password)` checks that the version is complete. It also requires an approver who isn't the author (`MONITORS_REQUIRE_INDEPENDENT_APPROVAL`) and a valid e-signature. It then supersedes the previous approved version.
  - Database constraints allow at most one draft and one approved version per monitor.
  - Only the approved version can have scheduled or manual runs. Any version can be backtested.
- **Scope:** a version's scope uses explicit through models (`VersionProduct`, `VersionProductFamily`, `VersionComplaintCode`) with `PROTECT` on the catalog side. Automatic many-to-many tables would CASCADE and silently shrink a locked scope. `m2m_changed` receivers block add, remove and clear on locked versions from both sides of the relation.
  - Use `version.product_ids()` (which expands product families) and `version.complaint_code_ids()` (which expands the code tree when `include_code_descendants` is set).
- **Signals:**
  - `Signal.record(run)` attaches a tripped run to the monitor's one non-closed signal (enforced by a DB constraint). It opens a new signal only if none is active.
  - Lifecycle changes go through `start_review`, `escalate(capa_reference)` and `close(user, password, reason, justification)`. Closing requires an e-signature, and closed is a terminal state.
- **E-signatures:** use `ESignature.sign(user, password, obj, meaning)`, which re-authenticates the user and snapshots their printed name.
  - Workflow methods set `instance._history_user` so that `django-simple-history` records who made the change even outside a request.
  - History is kept on catalog models, `Monitor`, `MonitorVersion`, `MonitorCriterion` and `Signal`.
  - Complaint data has no history, because Snowflake is the system of record.
- **Complaint coding:** a complaint can carry several codes through `ComplaintCoding`. When counting complaints for a scope, count each complaint once even if it has several matching codes.
- **Periods:** time bucketing goes through `apps.complaints.periods.period_start(date, granularity)`. Weeks start on Monday. `Denominator.period_start` must line up with its granularity.
- **Signal direction:** only increases in complaint rates should signal. The p-chart uses only the UCL, and Mann-Kendall defaults to `alternative='increasing'`.
- **Admin:** it is read-only for locked records and is not where workflows happen. Approval and closing need an e-signature, so they go through the model methods.

## Commands

The project uses **uv** with Python 3.13 and keeps its virtualenv in `.venv`.

```sh
uv sync                                   # install deps from uv.lock
uv run python manage.py runserver
uv run python manage.py makemigrations && uv run python manage.py migrate
uv run python manage.py startapp <name> apps/<name>   # mkdir first; then set name='apps.<name>' and add to INSTALLED_APPS
uv run pytest                                                      # all tests
uv run pytest apps/monitors/tests.py::test_approve_signs_and_locks # single test
uv run pytest -k signal                                            # by keyword
uv run ruff check .                                                # lint (RUF012 ignored under apps/ for Django Meta/admin)
uv run python manage.py makemigrations --check --dry-run          # detect missing migrations
```

The tests use pytest-django. Shared fixtures live in the root `conftest.py`: `author`, `approver`, `product`, `family`, `codes` (a small code tree), `monitor`, `draft` and `approved`. Signature tests import `PASSWORD` from `conftest`. App tests go in `apps/<app>/tests.py`, and the `trending` tests in `trending/tests/`. Scheduling will use the `django.tasks` API through the `django-tasks` DB backend, which is installed but not yet wired up.
