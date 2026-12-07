"""Browser-level Playwright smoke test against a running isolated MedMatch frontend.

Exercises critical UI workflows with synthetic accounts and captures screenshots to
BROWSER_SCREENSHOT_DIR (never modifying production source or using real patient data):
1. Login as synthetic SYSTEM_ADMIN
2. System Overview dashboard & service health status rendering
3. Navigation to Patients, Clinical Trials, Matching (live semantic search), Evaluation Dashboard
4. Logout and session invalidation (token cleared, redirected to /login)
"""

from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def run_browser_smoke() -> int:
    base_url = os.getenv("E2E_BROWSER_URL", "http://host.docker.internal:25173").rstrip("/")
    email = os.getenv("E2E_SYSADMIN_EMAIL", "sysadmin@medmatch-local.example")
    password = os.getenv("E2E_SYSADMIN_PASSWORD", "SynthE2E!Pass99")
    out_dir = Path(os.getenv("BROWSER_SCREENSHOT_DIR", "/screenshots"))
    out_dir.mkdir(parents=True, exist_ok=True)

    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error"
            else None,
        )

        # 1. Open /login (unauthenticated redirect from /)
        page.goto(f"{base_url}/", wait_until="networkidle")
        page.wait_for_selector("#login-email", timeout=15000)
        page.screenshot(path=str(out_dir / "01_login.png"))

        # 2. Authenticate as synthetic SYSTEM_ADMIN
        page.fill("#login-email", email)
        page.fill("#login-password", password)
        page.click('button[type="submit"]')
        page.wait_for_selector("text=System Overview", timeout=20000)
        page.wait_for_timeout(800)
        page.screenshot(path=str(out_dir / "02_system_dashboard.png"))

        # 3. Navigate to Patients & Clinical Trials
        page.click('a[href="/patients"]')
        page.wait_for_selector("h1:has-text('Patients')", timeout=15000)
        page.wait_for_timeout(600)
        page.screenshot(path=str(out_dir / "03_patients.png"))

        page.click('a[href="/trials"]')
        page.wait_for_selector("h1:has-text('Clinical Trials')", timeout=15000)
        page.wait_for_timeout(600)
        page.screenshot(path=str(out_dir / "04_trials.png"))

        # 4. Navigate to Matching and run live semantic search
        page.click('a[href="/matching"]')
        page.wait_for_selector("h1:has-text('AI Matching')", timeout=15000)
        page.click('button:has-text("Search")')
        page.fill(
            "#matching-patient-note",
            "61-year-old female with Stage IV NSCLC harboring EGFR exon 19 deletion and ECOG 1.",
        )
        page.click('button:has-text("Search trials")')
        page.wait_for_timeout(2000)
        page.screenshot(path=str(out_dir / "05_matching_search.png"))

        # 5. Navigate to Evaluation Dashboard
        page.click('a[href="/evaluation"]')
        page.wait_for_selector("h1:has-text('Evaluation & Benchmarks')", timeout=15000)
        page.wait_for_timeout(1200)
        page.screenshot(path=str(out_dir / "06_evaluation_dashboard.png"))

        # 6. Log out and verify token cleared + redirect to /login
        page.click('button[aria-label="Log out"]')
        page.wait_for_selector("#login-email", timeout=15000)
        token_after_logout = page.evaluate(
            "() => window.localStorage.getItem('medmatch_access_token')"
        )
        assert token_after_logout is None, f"Token remained after logout: {token_after_logout}"
        page.screenshot(path=str(out_dir / "07_logged_out.png"))

        browser.close()

    assert not page_errors, f"Uncaught JS page errors: {page_errors}"
    print("BROWSER_SMOKE_PASS screenshots=", sorted(f.name for f in out_dir.glob("*.png")))
    print("CONSOLE_ERRORS_COUNT=", len(console_errors))
    return 0


if __name__ == "__main__":
    raise SystemExit(run_browser_smoke())
