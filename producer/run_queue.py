#!/usr/bin/env python3
"""Runs in GitHub Actions: renders every script in scripts/queue/, publishes it as a
GitHub Release (tag video-<id>), moves the script to scripts/rendered/ and updates state."""
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from make_video import make  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HIST = ROOT / "state" / "history.json"


def sh(*cmd, check=True):
    print("$", " ".join(cmd))
    return subprocess.run(cmd, check=check, cwd=ROOT)


def set_status(vid, **fields):
    h = json.loads(HIST.read_text())
    entry = next((v for v in h["videos"] if v.get("id") == vid), None)
    if entry is None:
        entry = {"id": vid, "created": dt.date.today().isoformat()}
        h["videos"].append(entry)
    entry.update(fields)
    HIST.write_text(json.dumps(h, indent=2, ensure_ascii=False) + "\n")


def apply(results):
    """Apply render results (file moves + statuses) to the current checkout."""
    for vid, fname, status, fields in results:
        src = ROOT / "scripts" / "queue" / fname
        dst_dir = ROOT / "scripts" / ("rendered" if status == "rendered" else "failed")
        dst_dir.mkdir(exist_ok=True)
        if src.exists():
            shutil.move(str(src), dst_dir / fname)
        set_status(vid, status=status, **fields)


def main():
    queue = sorted((ROOT / "scripts" / "queue").glob("*.json"))
    if not queue:
        print("Queue empty.")
        return
    results = []
    for f in queue:
        s = json.loads(f.read_text())
        vid = s["id"]
        out = ROOT / "out" / vid
        print(f"=== Rendering {vid}")
        try:
            meta = make(s, out)
            files = [out / "video.mp4", out / "thumbnail.jpg", out / "metadata.json"]
            if s.get("short"):  # the 30-second vertical Short that goes with this video
                short = {"id": vid, "format": "short", "topic_queries": s.get("topic_queries"),
                         "thumbnail_query": s.get("thumbnail_query", ""), "style": s.get("style"), **s["short"]}
                make(short, out)
                files += [out / "short.mp4", out / "short_metadata.json"]
            tag = f"video-{vid}"
            sh("gh", "release", "delete", tag, "-y", "--cleanup-tag", check=False)
            sh("gh", "release", "create", tag, *map(str, files), "--title", meta["title"][:120],
               "--notes", f"Rendered {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC, "
                          f"{meta['duration_seconds'] / 60:.1f} min. Waiting for the video check.")
            results.append((vid, f.name, "rendered", dict(
                title=s["title"], has_short=bool(s.get("short")), release_tag=tag,
                rendered_at=dt.datetime.utcnow().isoformat(timespec="minutes") + "Z")))
        except Exception as e:
            print(f"FAILED {vid}: {e}")
            results.append((vid, f.name, "failed", dict(title=s.get("title", ""), notes=str(e)[:500])))
    sh("git", "config", "user.name", "maker-bot")
    sh("git", "config", "user.email", "maker-bot@users.noreply.github.com")
    # Others (Claude sessions) may push while we render. Never merge by hand: re-apply our
    # results on top of the newest main and retry, so concurrent edits can't break the run.
    for attempt in range(5):
        sh("git", "fetch", "origin", "main")
        sh("git", "reset", "--hard", "origin/main")
        apply(results)
        sh("git", "add", "-A", "scripts", "state")
        if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode == 0:
            return
        sh("git", "commit", "-m", "maker-bot: rendered videos")
        if sh("git", "push", "origin", "HEAD:main", check=False).returncode == 0:
            return
    raise SystemExit("Could not push render results after 5 attempts")


if __name__ == "__main__":
    main()
