"""Operator command line for temporary demo testers.

Run inside the service image through ``ops/demo-testers.sh``. Output never
contains a stored hash and the generated secret is printed once by ``add``.
"""

import argparse
import sys
from collections.abc import Sequence

from sqlalchemy.exc import SQLAlchemyError

from app.core.database import get_session_factory
from app.models.demo_tester import DemoTester
from app.repositories.demo_testers import DemoTesterRepository
from app.services.demo_testers import (
    DemoTesterError,
    DemoTesterService,
    tester_status,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli.demo_testers",
        description="Manage temporary demo testers.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="create a tester and print its one-time secret")
    add.add_argument("username")
    add.add_argument("--days", type=int, default=None, help="optional lifetime in days")

    for name, help_text in (
        ("suspend", "pause a tester's protected demo routes"),
        ("activate", "clear a tester's suspension"),
        ("revoke", "revoke a tester permanently"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("username")

    commands.add_parser("list", help="list testers and their status")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run one operator command and return the process exit code."""
    arguments = build_parser().parse_args(argv)
    try:
        session_factory = get_session_factory()
        with session_factory() as session:
            service = DemoTesterService(DemoTesterRepository(session))
            return _run(arguments, service)
    except DemoTesterError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except SQLAlchemyError:
        print("error: the demo tester store is unavailable", file=sys.stderr)
        return 1


def _run(arguments: argparse.Namespace, service: DemoTesterService) -> int:
    if arguments.command == "add":
        tester, secret = service.add(arguments.username, arguments.days)
        expires = tester.expires_at.isoformat() if tester.expires_at else "never"
        print(f"username: {tester.username}")
        print(f"secret: {secret}")
        print(f"expires_at: {expires}")
        return 0
    if arguments.command == "suspend":
        tester = service.suspend(arguments.username)
        _print_state(tester)
        return 0
    if arguments.command == "activate":
        tester = service.activate(arguments.username)
        _print_state(tester)
        return 0
    if arguments.command == "revoke":
        tester = service.revoke(arguments.username)
        _print_state(tester)
        return 0

    testers = service.list()
    print("username\tstatus\texpires_at")
    for tester in testers:
        expires = tester.expires_at.isoformat() if tester.expires_at else "-"
        print(f"{tester.username}\t{tester_status(tester)}\t{expires}")
    return 0


def _print_state(tester: DemoTester) -> None:
    print(f"username: {tester.username}")
    print(f"status: {tester_status(tester)}")


if __name__ == "__main__":
    raise SystemExit(main())
