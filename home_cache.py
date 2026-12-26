"""Last successful public feed only. No account data, cookies or bookmarks."""
from datetime import datetime
import json
from pathlib import Path

from PySide6.QtCore import QStandardPaths


def cache_path():
    return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)) / "home.json"


def save(rows, banners):
    fields = ("id", "title", "link", "desc", "author", "shareUser", "chapterName",
              "niceDate", "niceShareDate", "_top")
    public = [{key: row[key] for key in fields if key in row} for row in rows]
    feature = [{"title": b.get("title"), "url": b.get("url")} for b in banners]
    payload = {"time": datetime.now().strftime("%m-%d %H:%M"), "rows": public, "banners": feature}
    path = cache_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        temporary.replace(path)
    except OSError:
        pass


def restore():
    try:
        data = json.loads(cache_path().read_text(encoding="utf-8"))
        rows, banners = data["rows"], data["banners"]
        if not isinstance(rows, list) or not rows or not isinstance(banners, list):
            return None
        if not all(isinstance(r, dict) and isinstance(r.get("title"), str) for r in rows + banners):
            return None
        return rows, banners, data["time"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
