#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Активируем venv бота, если есть
if [ -d ".venv" ]; then
  source .venv/bin/activate || true
fi

export PYTHONPATH=.
exec python -m apps.bot.src.platform.telegram.app
