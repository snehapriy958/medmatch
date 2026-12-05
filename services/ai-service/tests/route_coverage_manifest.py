"""HTTP routes exercised with two hospital identities in tenant API tests."""

TWO_HOSPITAL_ROUTES = {
    ("GET", "/api/profile"),
    ("GET", "/api/trials"),
    ("POST", "/api/trials"),
    ("GET", "/api/trials/{trial_id}"),
    ("PATCH", "/api/trials/{trial_id}"),
    ("DELETE", "/api/trials/{trial_id}"),
    ("POST", "/api/trials/upload"),
    ("GET", "/api/trials/upload/status/{task_id}"),
    ("GET", "/api/tasks/{task_id}"),
    ("GET", "/api/patients"),
    ("POST", "/api/patients"),
    ("GET", "/api/patients/{patient_id}"),
    ("PUT", "/api/patients/{patient_id}"),
    ("DELETE", "/api/patients/{patient_id}"),
    ("GET", "/api/patients/{patient_id}/notes"),
    ("POST", "/api/patients/{patient_id}/notes"),
    ("POST", "/api/matching/search"),
    ("POST", "/api/matching/evaluate"),
    ("GET", "/api/evaluation/overview"),
    ("GET", "/api/evaluation/performance"),
    ("GET", "/api/evaluation/safety"),
    ("GET", "/api/evaluation/ablations"),
    ("GET", "/api/evaluation/summary"),
}

# These routes are covered when present in a checkout. They may exist only in
# unrelated, unstaged worktree changes and therefore are not required by CI.
OPTIONAL_TWO_HOSPITAL_ROUTES = {
    ("GET", "/api/patients/{patient_id}/matches"),
    ("GET", "/api/matching/summary"),
    ("PUT", "/api/trials/{trial_id}"),
}
