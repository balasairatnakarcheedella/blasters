import argparse
import sys

from app.database import get_connection, initialize_database


def main() -> int:
    parser = argparse.ArgumentParser(description="CareerMate operator commands")
    commands = parser.add_subparsers(dest="command", required=True)
    promote = commands.add_parser("promote-admin", help="Grant admin access to an existing account")
    promote.add_argument("email")
    args = parser.parse_args()

    initialize_database()
    with get_connection() as connection:
        result = connection.execute(
            "UPDATE users SET role = 'admin' WHERE LOWER(email) = LOWER(?)",
            (args.email.strip(),),
        )
    if result.rowcount != 1:
        print("No matching account was found; create the account before promoting it.", file=sys.stderr)
        return 1
    print("Administrator access granted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
