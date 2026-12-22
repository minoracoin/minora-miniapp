#!/bin/sh
# Usage: DB_PATH=/data/minora.db ./backup.sh
set -e
mkdir -p backups
python3 - <<'PY'
import os,sqlite3,time
src=sqlite3.connect(os.environ.get('DB_PATH','minora.db'))
dst=sqlite3.connect(f"backups/minora-{int(time.time())}.db")
src.backup(dst); dst.close(); src.close(); print('backup done')
PY
