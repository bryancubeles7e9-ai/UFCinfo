#!/usr/bin/env python3
"""Restore drill: proves a saved backup really brings the site back.

Given a decrypted copy of accounts.sqlite3, it checks the database, starts server.py on it (on this machine
only, never the real site) and asks the server's full health check, which reads and writes the database.
Prints counts only: no account data leaves the machine.

Usage: python3 scripts/backup_drill.py accounts.sqlite3
"""
from __future__ import annotations

import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = {'users', 'sessions', 'pickem_entries'}


def check_database(path):
    db = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise SystemExit('La copia está dañada (integrity_check).')
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not REQUIRED <= tables:
            raise SystemExit(f'Faltan tablas en la copia: {sorted(REQUIRED - tables)}')
        return {
            'users': db.execute('SELECT COUNT(*) FROM users').fetchone()[0],
            'picks': db.execute('SELECT COUNT(*) FROM pickem_entries').fetchone()[0],
        }
    finally:
        db.close()


def free_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def start_site(path):
    """Starts server.py on a working copy of the backup and returns the full health answer."""
    port = free_port()
    env = dict(os.environ, UFCINFO_NO_SUMMARIES='1', UFCINFO_NO_ROBOT_WATCH='1', UFCINFO_NO_CARD_FOLLOWUP='1',
               UFCINFO_NO_LOCAL_BACKUP='1', SMTP_USER='', SMTP_PASSWORD='')
    server = subprocess.Popen([sys.executable, str(ROOT / 'server.py'), '--host', '127.0.0.1', '--port', str(port),
                               '--database', str(path)], cwd=ROOT, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(60):
            if server.poll() is not None:
                raise SystemExit('La web no arranca con esta copia:\n' + (server.stdout.read() or '')[-2000:])
            try:
                status, body = get(f'http://127.0.0.1:{port}/api/health/full')
                return status, body
            except (urllib.error.URLError, ConnectionError, OSError):
                time.sleep(0.5)
        raise SystemExit('La web no respondió en 30 segundos con esta copia.')
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


def main(argv):
    if len(argv) != 1:
        raise SystemExit(__doc__)
    source = Path(argv[0])
    counts = check_database(source)
    with tempfile.TemporaryDirectory() as folder:
        # Work on a copy: the drill must not change the backup itself.
        working = Path(folder) / 'accounts.sqlite3'
        shutil.copyfile(source, working)
        status, body = start_site(working)
        if status != 200:
            raise SystemExit(f'La web arranca, pero su comprobación completa falla ({status}): {body[:300]!r}')
        after = check_database(working)
    if after != counts:
        raise SystemExit(f'La web cambió los datos al arrancar: {counts} → {after}')
    print(f"Restauración probada: la web arranca con la copia y funciona ({counts['users']} cuentas, "
          f"{counts['picks']} pronósticos).")
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
