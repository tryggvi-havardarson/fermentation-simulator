#!/bin/sh
cd "$(dirname "$0")" || exit 1
if [ -x .venv/bin/python ]; then
    exec .venv/bin/python -m fermentation_simulator.desktop
fi
exec python3 -m fermentation_simulator.desktop
