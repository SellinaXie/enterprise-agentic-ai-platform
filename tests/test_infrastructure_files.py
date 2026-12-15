"""Static V8A infrastructure-contract tests that do not require a Docker daemon."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_runtime_container_is_python_312_non_root_and_health_checked() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text()

    assert "FROM python:3.12.12-slim-bookworm AS base" in dockerfile
    assert "USER app" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert "alembic upgrade head" in dockerfile
    assert "exec python -m app.server" in dockerfile
    assert dockerfile.index("alembic upgrade head") < dockerfile.index("exec python -m app.server")
    assert 'os.getenv(\\"PORT\\", \\"8000\\")' in dockerfile
    assert "--reload" not in dockerfile
    assert "COPY .env" not in dockerfile


def test_compose_separates_application_test_database_and_migrations() -> None:
    compose = (ROOT / "compose.yaml").read_text()

    assert "pgvector/pgvector:0.8.6-pg16-bookworm" in compose
    assert "POSTGRES_TEST_DB" in compose
    assert "TEST_DATABASE_URL" in compose
    assert "condition: service_healthy" in compose
    assert 'command: ["alembic", "upgrade", "head"]' in compose
    assert "service_completed_successfully" in compose


def test_docker_context_keeps_runtime_source_and_migrations() -> None:
    ignored = {
        line.strip()
        for line in (ROOT / ".dockerignore").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    }

    assert ".env" in ignored
    assert ".git" in ignored
    assert "outputs" in ignored
    assert "app" not in ignored
    assert "alembic" not in ignored


def test_ci_requires_real_postgres_regressions_and_container_smoke() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()

    assert "push:" in workflow
    assert "pull_request:" in workflow
    assert "pytest -m postgres" in workflow
    assert "python scripts/postgres_probe.py" in workflow
    assert 'pytest -m "not postgres"' in workflow
    assert "python -m app.evaluation.runner --all" in workflow
    assert "python -m app.evaluation.assessment.runner --all" in workflow
    assert "docker build --target runtime" in workflow
    assert "docker compose up --build --detach postgres migrate api" in workflow
    assert "frontend" not in workflow
    assert 'PROVIDER_REQUIRED: "false"' not in workflow.split("jobs:", maxsplit=1)[0]
    assert "continue-on-error" not in workflow


def test_compose_runs_backend_only_after_nextjs_archive() -> None:
    compose = (ROOT / "compose.yaml").read_text()

    assert "  api:" in compose
    assert "frontend:" not in compose
    assert not (ROOT / "frontend").exists()


def test_render_blueprint_connects_api_and_managed_postgres() -> None:
    blueprint = (ROOT / "render.yaml").read_text()

    assert "enterprise-ai-api" in blueprint
    assert "enterprise-ai-postgres" in blueprint
    assert "preDeployCommand: alembic upgrade head" in blueprint
    assert blueprint.count("autoDeployTrigger: checksPass") == 1
    assert "property: connectionString" in blueprint
    assert 'postgresMajorVersion: "16"' in blueprint
    assert "ipAllowList: []" in blueprint
    assert "AUTH_JWKS_URL" in blueprint
    assert "OPENAI_API_KEY" in blueprint
    assert "sync: false" in blueprint
    assert "https://demo.sellinaxie.com,https://app.sellinaxie.com" in blueprint
    assert "*" not in blueprint


def test_vercel_contract_deploys_only_the_backend_service() -> None:
    vercel = json.loads((ROOT / "vercel.json").read_text())

    assert set(vercel["services"]) == {"backend"}
    backend = vercel["services"]["backend"]
    assert backend["framework"] == "fastapi"
    assert backend["entrypoint"] == "app.main:app"
    assert vercel["rewrites"] == [
        {"source": "/backend/:path*", "destination": {"service": "backend"}}
    ]


def test_production_deploy_is_manual_protected_and_secret_backed() -> None:
    workflow = (ROOT / ".github/workflows/deploy.yml").read_text()

    assert "workflow_dispatch:" in workflow
    assert "environment: production" in workflow
    assert "secrets.RENDER_DEPLOY_HOOK_URL" in workflow
    assert "secrets.DEPLOYMENT_HEALTH_URL" in workflow
    assert "pull_request:" not in workflow
    assert "push:" not in workflow


def test_database_recovery_wrappers_require_explicit_environment_inputs() -> None:
    backup = (ROOT / "scripts/backup_postgres.sh").read_text()
    restore = (ROOT / "scripts/restore_postgres.sh").read_text()

    assert "BACKUP_DATABASE_URL" in backup
    assert "pg_restore --list" in backup
    assert 'ALLOW_DATABASE_RESTORE:-}" != "true"' in restore
    assert "RESTORE_DATABASE_URL" in restore
    assert "--exit-on-error" in restore
    assert "--clean" not in restore
