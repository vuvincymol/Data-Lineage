"""Per-column change history from Git.

For each model file we walk the commits that touched it (oldest first), parse the
file as it was in each commit, and compare the SELECT list of consecutive versions:

  column missing before, present now      -> added
  column present before, missing now      -> removed
  same column, formula text differs       -> modified

This compares parsed formulas, not text diffs, so reformatting or reordering lines
does not count as a change.
"""
from datetime import datetime, timezone

from git import Repo

from .parser import select_expressions


def _file_at(commit, path):
    try:
        return (commit.tree / path).data_stream.read().decode("utf-8")
    except KeyError:          # file does not exist in this commit
        return None


def _safe_columns(sql):
    if sql is None:
        return {}
    try:
        return select_expressions(sql)
    except Exception:         # unparsable historical version: treat as unknown
        return None


def column_history(repo_path, model_paths):
    """model_paths: {model_name: path relative to repo root}. Returns rows for column_history."""
    repo = Repo(repo_path)
    rows = []
    for model, path in model_paths.items():
        prev = {}
        for commit in reversed(list(repo.iter_commits(paths=path))):
            cur = _safe_columns(_file_at(commit, path))
            if cur is None:
                continue
            when = datetime.fromtimestamp(commit.committed_date, tz=timezone.utc).replace(tzinfo=None)
            base = (commit.hexsha[:7], commit.author.name, when, commit.message.strip().splitlines()[0])
            for col, expr in cur.items():
                if col not in prev:
                    rows.append((model, col, *base, "added", None, expr))
                elif prev[col] != expr:
                    rows.append((model, col, *base, "modified", prev[col], expr))
            for col, expr in prev.items():
                if col not in cur:
                    rows.append((model, col, *base, "removed", expr, None))
            prev = cur
    return rows
