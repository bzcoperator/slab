"""Print the version, or write its part of the changelog to a file: release_notes.py [file]."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def version() -> str:
    """Return the version in the manifest."""
    found = json.loads(
        (ROOT / "custom_components/slab/manifest.json").read_text("utf-8")
    )["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+(-[0-9a-z.]+)?", found):
        sys.exit(f"{found} is not a semantic version")
    return found


def notes(changelog: str, wanted: str) -> str:
    """Return what the changelog says about a version."""
    match = re.search(
        rf"^## {re.escape(wanted)}\n(.*?)(?=^## |\Z)",
        changelog,
        re.MULTILINE | re.DOTALL,
    )
    if not match or not match[1].strip():
        sys.exit(f"CHANGELOG.md says nothing about {wanted}")
    return match[1].strip().replace("\n### ", "\n## ") + "\n"


if __name__ == "__main__":
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(
            notes((ROOT / "CHANGELOG.md").read_text("utf-8"), version()), "utf-8"
        )
    else:
        print(version())
