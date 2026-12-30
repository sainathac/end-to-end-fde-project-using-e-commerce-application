# Contributing

Thanks for your interest in improving this project.

## Getting started

1. Fork and clone the repository.
2. Copy `backend/.env.example` to `backend/.env` and fill in your LLM credentials.
3. Bring the stack up: `docker compose up -d --build`
4. Run the product ingest: `docker compose exec backend python ingest.py`

## Before you open a PR

- Tests pass: `cd backend && .venv/bin/python -m pytest tests/ -q`
- Lint is clean: `cd backend && .venv/bin/ruff check .`
- No secrets in your diff — `.env` files are (and must stay) gitignored
- Keep changes focused: one concern per pull request

## Reporting issues

Open an issue with:

- What you expected vs. what happened
- Steps to reproduce (including whether you ran via Docker Compose or standalone)
- Relevant container logs: `docker compose logs backend`
