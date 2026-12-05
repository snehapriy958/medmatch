"""Compare the live FastAPI route table to the two-hospital test manifest."""

from __future__ import annotations

import sys
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))
sys.path.insert(0, str(SERVICE_ROOT / "tests"))

from app.main import app
from route_coverage_manifest import OPTIONAL_TWO_HOSPITAL_ROUTES, TWO_HOSPITAL_ROUTES


EXEMPT_ROUTES = {
    ("GET", "/health"): "Process health only; no tenant records or claims.",
    ("GET", "/api/"): "Service root message only; no tenant records or claims.",
    ("GET", "/api/health"): "Health status only; no tenant records or claims.",
    ("GET", "/api/health/live"): "Liveness status only; no tenant records or claims.",
    ("GET", "/api/health/ready"): "Dependency readiness only; no tenant records or claims.",
    ("GET", "/api/db-check"): "Database connectivity status only; no tenant records or claims.",
    ("GET", "/metrics"): "Aggregate Prometheus metrics; no patient or hospital identifiers are labels.",
    ("GET", "/openapi.json"): "Public API schema, not tenant data.",
    ("HEAD", "/openapi.json"): "Public API schema metadata, not tenant data.",
    ("GET", "/docs"): "Interactive API documentation, not tenant data.",
    ("HEAD", "/docs"): "Documentation response metadata, not tenant data.",
    ("GET", "/docs/oauth2-redirect"): "OAuth documentation helper, not tenant data.",
    ("HEAD", "/docs/oauth2-redirect"): "Documentation helper response metadata, not tenant data.",
    ("GET", "/redoc"): "API documentation, not tenant data.",
    ("HEAD", "/redoc"): "Documentation response metadata, not tenant data.",
}


def registered_routes() -> set[tuple[str, str]]:
    routes: set[tuple[str, str]] = set()
    for path, operations in app.openapi()["paths"].items():
        for method in operations:
            routes.add((method.upper(), path))

    # Include routes intentionally hidden from OpenAPI (for example /health).
    for route in app.routes:
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None) or set()
        if path:
            routes.update((method.upper(), path) for method in methods)
    return routes


def main() -> int:
    routes = registered_routes()
    covered = (TWO_HOSPITAL_ROUTES | OPTIONAL_TWO_HOSPITAL_ROUTES) & routes
    uncovered = routes - covered
    unclassified = uncovered - EXEMPT_ROUTES.keys()
    unavailable_optional = OPTIONAL_TWO_HOSPITAL_ROUTES - routes

    print("Uncovered registered routes:")
    if not uncovered:
        print("  none")
    for method, path in sorted(uncovered):
        reason = EXEMPT_ROUTES.get((method, path))
        label = f"EXEMPT: {reason}" if reason else "NEEDS TWO-HOSPITAL TEST"
        print(f"  {method} {path} — {label}")

    if unavailable_optional:
        print("Optional manifest routes not registered in this checkout:")
        for method, path in sorted(unavailable_optional):
            print(f"  {method} {path}")

    return 1 if unclassified else 0


if __name__ == "__main__":
    raise SystemExit(main())
