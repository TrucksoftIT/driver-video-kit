"""Command line entry point. Later tasks add subcommands with add_command()."""

from __future__ import annotations

import argparse
import sys
from typing import Callable

from .errors import VidkitError

# Each registered subcommand: (name, help text, setup(parser), handler(args) -> int).
_COMMANDS: list[tuple[str, str, Callable[[argparse.ArgumentParser], None], Callable[[argparse.Namespace], int]]] = []


def add_command(name: str, help_text: str, setup: Callable[[argparse.ArgumentParser], None],
                handler: Callable[[argparse.Namespace], int]) -> None:
    """Register a subcommand. setup() adds its arguments; handler(args) returns an exit code."""
    _COMMANDS.append((name, help_text, setup, handler))


def build_parser() -> argparse.ArgumentParser:
    from . import checker  # noqa: F401  (importing registers the check command)
    from . import voice  # noqa: F401  (importing registers the voice command)
    from . import pipeline  # noqa: F401  (importing registers the render command)
    from . import frames  # noqa: F401  (importing registers the frames command)
    from . import measure  # noqa: F401  (importing registers the measure and compare commands)
    from . import golden  # noqa: F401  (importing registers the golden command)

    parser = argparse.ArgumentParser(prog="vidkit", description="Make driver training videos.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text, setup, handler in _COMMANDS:
        p = sub.add_parser(name, help=help_text)
        setup(p)
        p.set_defaults(func=handler)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except VidkitError as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
