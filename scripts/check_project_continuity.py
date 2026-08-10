#!/usr/bin/env python3
"""Backward-compatible wrapper for ``continuity.py check``."""

from __future__ import annotations

import sys

from continuity import main


if __name__ == "__main__":
    sys.exit(main(["check", *sys.argv[1:]]))
