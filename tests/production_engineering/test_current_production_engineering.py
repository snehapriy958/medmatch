"""
Current Production Engineering Invariants Test Suite.

Replaces obsolete pre-Phase-13 snapshot assumptions in
tests/historical/test_production_engineering_baseline.py with current invariants
that must remain true on every release candidate.
"""

import re
import subprocess
from pathlib import Path
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestCurrentDockerAndComposeInvariants:
    """Validate hardened Docker and Compose configurations."""

    def test_docker_compose_parses_with_required_services_and_healthchecks(self):
        compose_path = REPO_ROOT / "docker-compose.yml"
        assert compose_path.exists()
        data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
        services = data.get("services", {})
        for svc in ("postgres", "redis", "auth-migrate", "ai-migrate", "auth-service", "ai-service", "celery-worker", "frontend"):
            assert svc in services, f"Missing service {svc} in docker-compose.yml"
        for svc in ("postgres", "redis", "auth-service", "ai-service"):
            assert "healthcheck" in services[svc], f"{svc} must define a healthcheck"

    def test_docker_compose_parameterizes_container_names_and_host_ports(self):
        compose_path = REPO_ROOT / "docker-compose.yml"
        data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
        services = data["services"]
        assert "COMPOSE_PROJECT_NAME" in services["ai-service"]["container_name"]
        assert "AI_PORT" in services["ai-service"]["ports"][0]
        assert "AUTH_PORT" in services["auth-service"]["ports"][0]
        assert "POSTGRES_VOLUME_NAME" in data["volumes"]["postgres_data"]["name"]

    def test_dockerfiles_and_dockerignore_hardened(self):
        docker_dir = REPO_ROOT / "infra" / "docker"
        for df in ("ai-service.Dockerfile", "auth-service.Dockerfile", "frontend.Dockerfile"):
            p = docker_dir / df
            assert p.exists() and p.stat().st_size > 0

        dockerignore = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8")
        for pattern in (".git", ".env*", "**/*.pem", "**/secrets.yaml"):
            assert pattern in dockerignore


class TestCurrentKubernetesAndMigrationInvariants:
    """Validate Kustomize, Flyway, and Alembic single-head invariants."""

    def test_kustomization_and_flyway_migrations_consistent(self):
        kust_data = yaml.safe_load((REPO_ROOT / "kustomization.yaml").read_text(encoding="utf-8"))
        assert kust_data.get("kind") == "Kustomization"

        migration_dir = REPO_ROOT / "services" / "auth-service" / "src" / "main" / "resources" / "db" / "migration"
        sql_files = [f.name for f in migration_dir.glob("*.sql")]
        assert len(sql_files) >= 16

        prefixes = {}
        for fname in sql_files:
            match = re.match(r"^(V\d+)__", fname)
            assert match is not None, f"Unexpected Flyway filename: {fname}"
            prefixes.setdefault(match.group(1), []).append(fname)

        collisions = {k: v for k, v in prefixes.items() if len(v) > 1}
        assert not collisions, f"Duplicate Flyway version prefixes: {collisions}"

        flyway_generator = next(
            g for g in kust_data["configMapGenerator"] if g["name"] == "auth-migration-sql"
        )
        assert len(flyway_generator["files"]) == len(sql_files)

    def test_no_disconnected_root_alembic_and_single_ai_head(self):
        assert not (REPO_ROOT / "alembic").exists()
        assert (REPO_ROOT / "services" / "ai-service" / "alembic.ini").exists()
        assert (REPO_ROOT / "services" / "ai-service" / "alembic" / "versions" / "0010_add_hnsw_trial_embeddings.py").exists()

    def test_init_containers_do_not_hardcode_stale_alembic_revisions(self):
        for rel in (
            "infra/kubernetes/ai-service/deployment.yaml",
            "infra/kubernetes/worker/deployment.yaml",
        ):
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            assert "6f0604b23df6" not in text
            assert "ScriptDirectory" in text


class TestCurrentObservabilityAndScriptsInvariants:
    """Ensure monitoring configs and scripts are populated with no empty .sh placeholders."""

    def test_monitoring_configs_non_empty(self):
        for rel in (
            "infra/monitoring/prometheus/prometheus.yaml",
            "infra/monitoring/prometheus/alerts.yaml",
            "infra/monitoring/alertmanager/alertmanager.yaml",
        ):
            p = REPO_ROOT / rel
            assert p.exists() and p.stat().st_size > 0, f"{rel} must not be empty"

    def test_scripts_non_empty_and_no_zero_byte_placeholders(self):
        scripts_dir = REPO_ROOT / "infra" / "scripts"
        sh_files = list(scripts_dir.glob("*.sh"))
        assert len(sh_files) >= 2
        for script in sh_files:
            assert script.stat().st_size > 0, f"Empty shell script placeholder found: {script.name}"


class TestCurrentSecurityBaselines:
    """Confirm static security configuration invariants remain intact."""

    def test_tasks_route_requires_auth_and_tenant(self):
        content = (REPO_ROOT / "services" / "ai-service" / "app" / "api" / "routes" / "tasks.py").read_text(encoding="utf-8")
        assert "get_current_user" in content
        assert "get_current_hospital_id" in content

    def test_spring_security_restricts_actuator_and_docs_flag(self):
        content = (
            REPO_ROOT / "services" / "auth-service" / "src" / "main" / "java" / "com" / "medmatch" / "auth" / "security" / "SecurityConfig.java"
        ).read_text(encoding="utf-8")
        assert '"/actuator/health"' in content
        assert '"/actuator/**"' in content
        assert 'hasRole("SYSTEM_ADMIN")' in content
        assert "exposeDocs" in content

    def test_rsa_private_key_pattern_is_gitignored(self):
        result = subprocess.run(
            [
                "git",
                "check-ignore",
                "-q",
                "services/auth-service/src/main/resources/keys/private.pem",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
        )
        assert result.returncode == 0
