"""Allows running PEGASUS with ``python -m pegasus``."""

from pegasus.cli.app import main

if __name__ == "__main__":
    raise SystemExit(main())
