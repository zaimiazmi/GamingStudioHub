#!/bin/bash
# Double-click: starts the Production Hub and opens it in your browser.
cd "$(dirname "$0")" || exit 1
URL="http://127.0.0.1:5050"
if curl -s -o /dev/null "$URL/api/presets"; then open "$URL"; exit 0; fi
if [ ! -x .venv/bin/python ]; then
  echo "Missing .venv. Setup: uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r app/requirements.txt"
  read -r -p "Press Enter to close…"; exit 1
fi
source .venv/bin/activate
echo "Production Hub → $URL  (close this window to stop)"
( sleep 1.5; open "$URL" ) &
exec python -m app
