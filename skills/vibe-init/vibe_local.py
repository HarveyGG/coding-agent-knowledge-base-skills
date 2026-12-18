"""Initialize the primary Vibe workspace and its repository-local Git exclude."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], text=True, capture_output=True)


def initialize(cwd):
    cwd = Path(cwd).resolve()
    listing = git(cwd, "worktree", "list", "--porcelain", "-z")
    primary = cwd
    if listing.returncode == 0:
        primary = Path(listing.stdout.split("\0", 1)[0].removeprefix("worktree ")).resolve()
        if git(primary, "ls-files", "-z", "--", ".vibe-kb").stdout:
            raise ValueError(".vibe-kb already contains Git-tracked paths")
        result = git(primary, "rev-parse", "--path-format=absolute", "--git-path", "info/exclude")
        if result.returncode:
            raise ValueError("Cannot resolve the repository-local Git exclude")
        exclude = Path(result.stdout.rstrip("\n"))
        exclude.parent.mkdir(parents=True, exist_ok=True)
        old = exclude.read_bytes() if exclude.exists() else b""
        if b"/.vibe-kb/" not in old.splitlines():
            with exclude.open("ab") as stream:
                if old and not old.endswith(b"\n"):
                    stream.write(b"\n")
                stream.write(b"/.vibe-kb/\n")
        if git(primary, "check-ignore", "--no-index", "-q", "--", ".vibe-kb/vibe-kb-config.json").returncode:
            raise ValueError("A higher-priority Git rule prevents excluding .vibe-kb")
    elif git(cwd, "rev-parse", "--git-dir").returncode == 0:
        raise ValueError("Cannot resolve primary Git worktree")
    root = primary / ".vibe-kb"
    config = root / "vibe-kb-config.json"
    if root.is_symlink() or config.is_symlink():
        raise ValueError("Vibe directory and config must be real local paths")
    if config.exists():
        data = json.loads(config.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("project"), str):
            raise ValueError("Existing Vibe config must declare a project")
    else:
        prior = [path for path in (root / "vibe-skills.json", primary / "vibe-skills.json") if path.exists()]
        if any(path.is_symlink() for path in prior):
            raise ValueError("Legacy config must be a regular file")
        old_configs = [json.loads(path.read_text(encoding="utf-8")) for path in prior]
        if len(old_configs) > 1 and old_configs[0] != old_configs[1]:
            raise ValueError("Legacy registries disagree. Reconcile them before initialization.")
        data = old_configs[0] if old_configs else {
            "project": primary.name, "skills": {"workflow": {}, "domain": {}}
        }
        if not isinstance(data, dict) or not isinstance(data.get("project"), str):
            raise ValueError("Legacy Vibe config must declare a project")
        data.pop("specGlobalRoot", None)
        data["version"] = "2.0.0"
        root.mkdir(exist_ok=True)
        fd = os.open(config, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    return {
        "primary": str(primary), "config": str(config),
        "git_exclude": "configured" if listing.returncode == 0 else "pending",
        "legacy_directory": str(primary / ".vibe") if (primary / ".vibe").exists() else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, default=Path.cwd())
    try:
        print(json.dumps(initialize(parser.parse_args().checkout), ensure_ascii=False))
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
