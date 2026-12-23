#!/bin/zsh
set -e
cd "${0:A:h}"
if [[ ! -x .venv/bin/python ]]; then
  if command -v uv >/dev/null; then
    uv venv --python 3.14 .venv
  else
    python3 -m venv .venv
  fi
fi
if command -v uv >/dev/null; then
  uv pip install --python .venv/bin/python -r requirements.txt
else
  .venv/bin/python -m pip install -r requirements.txt
fi
echo "Open http://127.0.0.1:8000 in your browser. Press Control-C to stop."
exec .venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000
