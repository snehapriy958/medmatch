"""Idempotent helper to bootstrap an initial synthetic hospital and SYSTEM_ADMIN user.

Intended for fresh local or isolated verification PostgreSQL databases where Flyway has
seeded roles (V10) but zero hospitals or users exist yet. Never stores or defaults
passwords in source code; callers must pass --password or MEDMATCH_INIT_ADMIN_PASSWORD.
"""

from __future__ import annotations

import argparse
import os
import sys
import uuid

import psycopg2


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bootstrap initial synthetic hospital and SYSTEM_ADMIN account.",
    )
    parser.add_argument(
        "--database-url",
        default=os.getenv(
            "DATABASE_URL",
            "postgresql://postgres:postgres@localhost:5434/medmatch",
        ),
    )
    parser.add_argument("--hospital-code", default="SYN_INIT_HOSP")
    parser.add_argument("--hospital-name", default="MedMatch Initial Synthetic Hospital")
    parser.add_argument("--email", default="sysadmin@medmatch-local.example")
    parser.add_argument(
        "--password",
        default=os.getenv("MEDMATCH_INIT_ADMIN_PASSWORD"),
        help="Password for the initial admin account (or set MEDMATCH_INIT_ADMIN_PASSWORD).",
    )
    parser.add_argument("--first-name", default="System")
    parser.add_argument("--last-name", default="Administrator")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.password or len(args.password) < 8:
        print(
            "ERROR: supply --password (min 8 chars) or MEDMATCH_INIT_ADMIN_PASSWORD.",
            file=sys.stderr,
        )
        return 2

    conn = psycopg2.connect(args.database_url)
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto;")
            cur.execute(
                "SELECT id FROM roles WHERE name = 'SYSTEM_ADMIN' LIMIT 1;"
            )
            role_row = cur.fetchone()
            if role_row is None:
                raise RuntimeError("SYSTEM_ADMIN role missing; run Flyway migrations first.")
            role_id = role_row[0]

            cur.execute(
                "SELECT id FROM hospitals WHERE code = %s LIMIT 1;",
                (args.hospital_code,),
            )
            hosp_row = cur.fetchone()
            if hosp_row is None:
                hospital_id = str(uuid.uuid4())
                cur.execute(
                    """
                    INSERT INTO hospitals (id, code, name, address, active)
                    VALUES (%s, %s, %s, %s, true);
                    """,
                    (hospital_id, args.hospital_code, args.hospital_name, "Local Synthetic Setup"),
                )
            else:
                hospital_id = str(hosp_row[0])

            cur.execute(
                "SELECT id FROM users WHERE email = %s LIMIT 1;",
                (args.email,),
            )
            user_row = cur.fetchone()
            if user_row is None:
                user_id = str(uuid.uuid4())
                cur.execute(
                    """
                    INSERT INTO users (
                        id, email, password, first_name, last_name, phone,
                        hospital_id, role_id, enabled, status
                    )
                    VALUES (
                        %s, %s, crypt(%s, gen_salt('bf', 10)), %s, %s, %s,
                        %s, %s, true, 'ACTIVE'
                    );
                    """,
                    (
                        user_id,
                        args.email,
                        args.password,
                        args.first_name,
                        args.last_name,
                        "555-0100",
                        hospital_id,
                        role_id,
                    ),
                )
                print(f"CREATED_ADMIN email={args.email} hospital_id={hospital_id}")
            else:
                print(f"ADMIN_EXISTS email={args.email} hospital_id={hospital_id}")
        conn.commit()
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
