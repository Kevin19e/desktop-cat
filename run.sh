#!/bin/sh
# Starts Desktop Cat on macOS or Linux. On the first run it creates a private
# Python environment in .venv and installs PySide6 into it (needs internet once).
# Usage: ./run.sh [--debug] [--reset] [--choose]
cd "$(dirname "$0")" || exit 1

if [ ! -x .venv/bin/python ]; then
    if ! command -v python3 >/dev/null 2>&1; then
        echo "Python 3.10 or newer was not found. Install it from https://www.python.org/downloads/"
        exit 1
    fi
    echo "First run: creating a Python environment in .venv ..."
    python3 -m venv .venv || exit 1
fi

if ! .venv/bin/python -c "import PySide6" >/dev/null 2>&1; then
    echo "Installing requirements (one time only) ..."
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -r requirements.txt || {
        echo "Installing the requirements failed. Check your internet connection and try again."
        exit 1
    }
fi

# Run in the background so the terminal can be closed.
nohup .venv/bin/python main.py "$@" >/dev/null 2>&1 &
echo "Desktop Cat is running. Use the cat icon in the menu bar to hide it or quit."
