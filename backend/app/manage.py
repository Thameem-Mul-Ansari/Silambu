"""Small jobs for the person who runs the server.

  python -m app.manage create-admin you@example.in "Your Name"
  python -m app.manage sample-file ncrp_today.xlsx
"""
import argparse
import getpass
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.manage", description="SILAMBU server jobs")
    sub = p.add_subparsers(dest="job", required=True)
    a = sub.add_parser("create-admin", help="add an administrator (asks for the password)")
    a.add_argument("email")
    a.add_argument("name")
    f = sub.add_parser("sample-file", help="write today's sample NCRP file")
    f.add_argument("path", type=Path)
    x = p.parse_args()
    if x.job == "create-admin":
        password = getpass.getpass("Password (at least 10 characters): ")
        if len(password) < 10 or password != getpass.getpass("Again: "):
            raise SystemExit("The passwords do not match, or the password is too short.")
        from .db import init_db
        from .services.seed import create_admin, defaults
        from .db import SessionLocal

        init_db()
        with SessionLocal() as db:
            defaults(db)
        create_admin(x.email, x.name, password)
        print("Administrator added.")
    else:
        from .services import mock_complaints

        x.path.write_bytes(mock_complaints.to_xlsx(mock_complaints.today_rows()))
        print(f"Saved {x.path}")


if __name__ == "__main__":
    main()
