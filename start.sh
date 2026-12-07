#!/usr/bin/env bash
set -euo pipefail
export ASSET_SOURCE_MANIFEST=/usr/local/share/runpod/assets.source.json
export ASSET_LOCK_OUTPUT=/usr/local/share/runpod/assets.lock.json
/opt/venv/bin/python /usr/local/bin/lock-assets.py
exec /opt/venv/bin/python /usr/local/bin/setup-models.py
