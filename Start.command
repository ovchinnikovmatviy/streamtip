#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if [[ ! -x node_modules/.bin/hardhat || ! -x python/.venv/bin/python ]]; then
  echo "Спочатку встановіть залежності за інструкцією README.md"
  exit 1
fi
endpoint=http://127.0.0.1:8545
ready() {
  curl -fsS --max-time 1 -H 'Content-Type: application/json' --data '{"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]}' "$endpoint" 2>/dev/null | grep -q '0x7a69'
}
if ! ready; then
  node_modules/.bin/hardhat node --hostname 127.0.0.1 &
  node_pid=$!
  trap 'kill "$node_pid" 2>/dev/null || true' EXIT
  for attempt in {1..50}; do
    ready && break
    sleep 0.2
  done
  ready || { echo "Перевірте порт 8545"; exit 1; }
fi
npm run deploy
python/.venv/bin/python python/app.py
