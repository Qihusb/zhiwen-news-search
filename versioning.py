"""Identify the backend code loaded by a running news service."""
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parent
FILES=('app.py','qa.py','search.py','indexer.py','crawler.py','versioning.py')

def backend_version():
    digest=hashlib.sha256()
    for name in FILES:
        digest.update(name.encode('utf-8')+b'\0')
        digest.update((ROOT/name).read_bytes())
    return digest.hexdigest()
