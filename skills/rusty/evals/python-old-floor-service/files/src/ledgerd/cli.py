"""Command line entry point."""

import argparse
import sys
from distutils.util import strtobool


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ledgerd")
    parser.add_argument("command", choices=["serve", "reconcile", "version"])
    parser.add_argument("--config", default="ledgerd.toml")
    parser.add_argument("--dry-run", default="false")
    args = parser.parse_args(argv)

    if args.command == "version":
        from ledgerd import __version__
        print(__version__)
        return 0

    # These imports are slow (aiohttp, pytz). They sit here so that
    # `ledgerd version` and `ledgerd --help` stay fast.
    from ledgerd import config, fetch, timeutil

    settings = config.load(args.config)
    dry_run = bool(strtobool(args.dry_run))
    if args.command == "serve":
        print("serving on", settings["port"], "since", timeutil.now_utc())
        return 0
    feeds = fetch.fetch_blocking(settings.get("feeds", []))
    print("fetched", len(feeds), "feeds", "(dry run)" if dry_run else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
