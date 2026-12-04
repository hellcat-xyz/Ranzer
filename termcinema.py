"""Compatibility entry point for Ranzer (formerly TermCinema)."""
from ranzer import *  # noqa: F401,F403
from ranzer import __version__

if __name__ == "__main__":
    raise SystemExit(main())
