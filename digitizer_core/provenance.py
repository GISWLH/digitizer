"""Which engine produced a dataset: version, checkout commit and route.

A CSV row must say which code measured it. `extraction_method` carries
`digitizer_core/<version>[+<short sha>[.dirty]]`; the route that was used is
recorded next to it (axis.json, report.json), never guessed from the version.
"""
import functools
import subprocess
from pathlib import Path
from . import __version__

ENGINE = "digitizer_core"


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=5, check=True).stdout.strip()


@functools.lru_cache(maxsize=1)
def git_revision():
    """Short commit of the checkout this package runs from, `.dirty` when the
    package has uncommitted edits; None for an installed copy outside git."""
    package = Path(__file__).resolve().parent
    try:
        # A wheel inside some other repository must not borrow that commit.
        if Path(_git(package, "rev-parse", "--show-toplevel")).resolve() != package.parent:
            return None
        sha = _git(package, "rev-parse", "--short", "HEAD")
        dirty = _git(package, "status", "--porcelain", "--untracked-files=no", "--", ".")
    except (OSError, subprocess.SubprocessError):
        return None
    return sha + (".dirty" if dirty else "") if sha else None


def engine_tag():
    """`digitizer_core/1.1.0+abc1234` for an extraction_method column."""
    revision = git_revision()
    return f"{ENGINE}/{__version__}" + (f"+{revision}" if revision else "")


def provenance(route=None):
    """Fields to embed in every sidecar (axis.json, report.json)."""
    return dict(engine=ENGINE, engine_version=__version__, engine_git_sha=git_revision(),
                extraction_method=engine_tag(), route=route)
