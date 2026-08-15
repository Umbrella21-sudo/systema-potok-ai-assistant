"""Server-only reset for fictional demo data; never exposed as an HTTP route."""
from datetime import datetime, timezone
from pathlib import Path
import shutil

from app.config import get_settings
from app.seed import seed_database


def reset_demo() -> Path | None:
    path=get_settings().database_path
    backup=None
    if path.exists():
        backup_dir=path.parent / "backups"; backup_dir.mkdir(mode=0o700, exist_ok=True)
        backup=backup_dir / f"crm-before-reset-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.db"
        shutil.copy2(path,backup)
        path.unlink()
    seed_database()
    return backup


if __name__ == "__main__":
    backup=reset_demo()
    print("Demo database reset. Backup created." if backup else "Demo database seeded.")
