#!/usr/bin/env bash
set -o errexit

pip install -r requirements.lock
python manage.py collectstatic --no-input
python manage.py migrate --no-input

# Seed/public media for hosts without persistent disks (Render free).
# Override with MEDIA_BUNDLE_URL, or skip when unset.
MEDIA_BUNDLE_URL="${MEDIA_BUNDLE_URL:-https://github.com/benq06073/benq/releases/download/media-v1/benq-media-v1.zip}"
if [ -n "$MEDIA_BUNDLE_URL" ]; then
  echo "Downloading media bundle..."
  mkdir -p media
  curl -fsSL "$MEDIA_BUNDLE_URL" -o /tmp/benq-media.zip
  python - <<'PY'
import zipfile
from pathlib import Path
root = Path("media")
with zipfile.ZipFile("/tmp/benq-media.zip") as zf:
    zf.extractall(root)
print("media_files", sum(1 for p in root.rglob("*") if p.is_file()))
PY
  rm -f /tmp/benq-media.zip
fi
