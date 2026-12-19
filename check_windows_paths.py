"""Report Win32-incompatible names in a Git tree without checking it out."""
import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict

INVALID = re.compile(r'[<>:"\\|?*\x00-\x1f]')
DEVICES = re.compile(r"^(?:CON|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³])$", re.IGNORECASE)

ASCII_CASE = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")

def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, check=True).stdout

def audit(repo, ref):
    tree = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{tree}").strip().decode("ascii")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", tree):
        raise ValueError("Git did not return a tree ID")
    data = git(repo, "ls-tree", "-r", "-t", "-z", "--full-tree", "--name-only", tree)
    issues = []
    siblings = defaultdict(list)
    for raw in filter(None, data.split(b"\x00")):
        path = raw.decode("utf-8", "surrogateescape")
        # Including tree entries reports an invalid directory once, not for each child.
        parent, _, name = path.rpartition("/")
        siblings[(parent, name.translate(ASCII_CASE))].append(path)
        if INVALID.search(name):
            reason = "invalid-character"
        elif name.endswith((" ", ".")):
            reason = "trailing-space-or-period"
        elif DEVICES.fullmatch(name.split(".", 1)[0]):
            reason = "reserved-device-name"
        else:
            continue
        issues.append({"path": path, "reason": reason})
    already_reported = {entry["path"] for entry in issues}
    collisions = sorted(path for paths in siblings.values() if len(paths) > 1 for path in paths)
    issues.extend({"path": path, "reason": "case-collision"}
                  for path in collisions if path not in already_reported)
    return tree, issues

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repo", default=".", help="Git worktree or bare repository")
    cli.add_argument("--ref", default="HEAD", help="ref or tree to check")
    args = cli.parse_args()
    try:
        tree, issues = audit(args.repo, args.ref)
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        detail = (exc.stderr.decode(errors="replace").strip()
                  if isinstance(exc, subprocess.CalledProcessError) else str(exc))
        print(f"Could not read Git tree: {detail}", file=sys.stderr)
        return 2
    print(json.dumps({"tree": tree, "issues": issues}, indent=2, ensure_ascii=True))
    return int(bool(issues))

if __name__ == "__main__":
    raise SystemExit(main())
