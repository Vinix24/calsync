#!/usr/bin/env bash
# Draai calsync via de venv-python (omzeilt de python3-alias in zsh).
# Gebruik:
#   ./run.sh --dry-run
#   ./run.sh
#   ./run.sh --loop 5
#   ./run.sh --pipe outlook->google
cd "$(dirname "$0")"
exec ./.venv/bin/python cli.py "$@"
