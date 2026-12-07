# Historical Snapshot Tests (`tests/historical/`)

These test files preserve historical point-in-time assertions from earlier development phases so their original audit trail remains intact:

- `test_production_engineering_baseline.py` — Pre-Phase-13 baseline audit that intentionally asserted unresolved defects (e.g., missing Compose healthcheck, `postgres_data.external: true`, Flyway V1–V4 collisions, 0-byte monitoring/placeholder scripts). Superseded by `tests/production_engineering/test_current_production_engineering.py`.
- `test_phase8_isolation_snapshot.py` — Pre-Phase-15 string-matching snapshot test checking `services/ai-service/app` for Phase 8 metric terms now referenced as schema field names by the Phase 15 Evidence Dashboard. Superseded by AST boundary verification in `tests/grounding_evaluation/test_grounding_isolation_and_guardrails.py`.
- `test_phase9_isolation.py` — Pre-Phase-15 string-matching snapshot test for Phase 9 uncertainty metric names. Superseded by `tests/human_review/test_phase9_dependency_boundary.py`.
- `test_phase10_isolation.py` — Pre-Phase-15 string-matching snapshot test for Phase 10 explainability metric names. Superseded by `tests/explainability/test_phase10_dependency_boundary.py`.

Active CI gates run active suites and exclude `tests/historical/`. To inspect historical baseline snapshots explicitly:

```bash
PYTHONPATH=services/ai-service pytest tests/historical/ -v
```
