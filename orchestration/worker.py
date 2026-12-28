"""Standalone CAIF persistent background worker entrypoint.

Usage (PowerShell):
  backend\\.venv\\Scripts\\python.exe orchestration\\worker.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.session import init_db
from app.logging_config import configure_logging
from app.services.scheduler import BackgroundScheduler


async def main() -> None:
    configure_logging()
    init_db()
    scheduler = BackgroundScheduler()
    print("CAIF standalone worker started. Press Ctrl+C to stop.")
    await scheduler.start()
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        print("Stopping CAIF worker...")
        await scheduler.stop()


if __name__ == "__main__":
    asyncio.run(main())
