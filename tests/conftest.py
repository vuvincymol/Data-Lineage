import os

import pytest

from src.build import build
from src.db import connect
from src.sample import create_sample_repo


@pytest.fixture(scope="session")
def con(tmp_path_factory):
    repo = create_sample_repo(str(tmp_path_factory.mktemp("sample") / "proj"))
    c = connect(":memory:")
    build(c, repo, os.path.join(repo, "models"), os.path.join(repo, "sources.json"))
    return c
