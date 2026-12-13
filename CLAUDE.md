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

## Regulated-design rules

- A **monitor version is immutable**. Editing a monitor creates a new `MonitorVersion` that goes through draft → approved, and only approved versions run. Each `MonitorRun` records the exact version and the data window it used.
- Monitor versions, signals and catalog data get an audit history (planned: `django-simple-history`). Closing a signal requires a justification and an e-signature.
- Only increases in complaint rates should signal (the p-chart uses only the UCL, and Mann-Kendall defaults to `alternative='increasing'`).

## Commands

The project uses **uv** with Python 3.13 and keeps its virtualenv in `.venv`.

```sh
uv sync                                   # install deps from uv.lock
uv run python manage.py runserver
uv run python manage.py makemigrations && uv run python manage.py migrate
uv run python manage.py startapp <name> apps/<name>   # mkdir first; then set name='apps.<name>' and add to INSTALLED_APPS
uv run python manage.py test                                       # all tests (Django runner)
uv run python manage.py test trending.tests.test_methods.PChartTests.test_spike_signals   # single test
uv run python -m unittest discover -s trending/tests -t .          # trending only, no Django
```

pytest and ruff are configured in `pyproject.toml` but **not installed yet**. Once you've installed them, use `uv run pytest` (single test: `uv run pytest trending/tests/test_methods.py::PChartTests::test_spike_signals`) and `uv run ruff check .`.

These planned dependencies haven't been added yet: numpy, pandas, scipy, plotly, django-htmx, django-simple-history, django-tasks (for scheduling through Django's `django.tasks` API, with a DB backend and worker) and django-environ. The dev dependencies pytest, pytest-django and ruff are also missing.
