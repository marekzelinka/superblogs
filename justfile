start:
    uv run uvicorn main:app

dev:
    uv run uvicorn main:app --reload

typecheck:
    uv run pyrefly check

lint:
    uv run ruff check --fix

format:
    uv run ruff format

format-templates:
    uv run djlint templates/* --profile=jinja --reformat --quiet --format-css --format-js
