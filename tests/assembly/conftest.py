"""Pytest fixtures for assembly tests: hermetic home/Git isolation and reference worlds."""
import pytest

from . import _world
from ._world import build_world, copy_world, isolated_env


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    path = tmp_path / 'home'
    path.mkdir()
    monkeypatch.setattr(_world, 'GIT_ENV', isolated_env(path), raising=False)
    return path


@pytest.fixture(scope='session')
def world_template(tmp_path_factory):
    """One reference world per session (per xdist worker), copied into each test."""
    base = tmp_path_factory.mktemp('world-template')
    home_dir = base / 'home'
    home_dir.mkdir()
    return build_world(base, home_dir)


@pytest.fixture
def world(tmp_path, home, world_template):
    return copy_world(world_template, tmp_path, home)
