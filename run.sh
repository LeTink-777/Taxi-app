#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$SCRIPT_DIR/.venv/bin/python"

if [ ! -f "$PYTHON" ]; then
    echo "Ошибка: .venv не найден. Запусти: python3 -m venv .venv"
    exit 1
fi

echo "Запуск TaxiBot..."
cd "$SCRIPT_DIR"
"$PYTHON" main.py
