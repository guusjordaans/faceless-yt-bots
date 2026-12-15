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


def main():
    queue = sorted((ROOT / "scripts" / "queue").glob("*.json"))
    if not queue:
        print("Queue empty.")
        return
    for f in queue:
        s = json.loads(f.read_text())
        vid = s["id"]
        out = ROOT / "out" / vid
        print(f"=== Rendering {vid}")
        try:
            meta = make(s, out)
            files = [out / "video.mp4", out / "thumbnail.jpg", out / "metadata.json"]
            if s.get("short"):  # the 30-second vertical Short that goes with this video
                short = {"id": vid, "format": "short", **s["short"]}
                make(short, out)
                files += [out / "short.mp4", out / "short_metadata.json"]
            tag = f"video-{vid}"
            sh("gh", "release", "delete", tag, "-y", "--cleanup-tag", check=False)
            sh("gh", "release", "create", tag, *map(str, files), "--title", meta["title"][:120],
               "--notes", f"Rendered {dt.datetime.utcnow():%Y-%m-%d %H:%M} UTC, "
                          f"{meta['duration_seconds'] / 60:.1f} min. Waiting for the uploader bot.")
            (ROOT / "scripts" / "rendered").mkdir(exist_ok=True)
            shutil.move(str(f), ROOT / "scripts" / "rendered" / f.name)
            set_status(vid, title=s["title"], status="rendered", has_short=bool(s.get("short")),
                       rendered_at=dt.datetime.utcnow().isoformat(timespec="minutes") + "Z",
                       release_tag=tag)
        except Exception as e:
            print(f"FAILED {vid}: {e}")
            (ROOT / "scripts" / "failed").mkdir(exist_ok=True)
            shutil.move(str(f), ROOT / "scripts" / "failed" / f.name)
            set_status(vid, title=s.get("title", ""), status="failed", notes=str(e)[:500])
    sh("git", "config", "user.name", "maker-bot")
    sh("git", "config", "user.email", "maker-bot@users.noreply.github.com")
    sh("git", "add", "-A", "scripts", "state")
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode != 0:
        sh("git", "commit", "-m", "maker-bot: rendered videos")
        for _ in range(3):
            if sh("git", "pull", "--rebase", check=False).returncode == 0 and \
               sh("git", "push", check=False).returncode == 0:
                break


if __name__ == "__main__":
    main()
