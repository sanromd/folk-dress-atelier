"""DRESSGEN_PROJECT moves design outputs out of the engine repository (submodule use)."""
import os
import pathlib
import subprocess
import sys

ENGINE = pathlib.Path(__file__).resolve().parents[1]


def _roots(env_value):
    env = {k: v for k, v in os.environ.items() if k != "DRESSGEN_PROJECT"}
    if env_value is not None:
        env["DRESSGEN_PROJECT"] = env_value
    code = "from dressgen import paths; print(paths.ENGINE_ROOT); print(paths.PROJECT_ROOT)"
    out = subprocess.run([sys.executable, "-c", code], cwd=ENGINE, env=env, capture_output=True, text=True, check=True)
    return out.stdout.split()


def test_default_project_is_engine():
    engine, project = _roots(None)
    assert pathlib.Path(engine) == ENGINE and pathlib.Path(project) == ENGINE


def test_project_override(tmp_path):
    engine, project = _roots(str(tmp_path))
    assert pathlib.Path(engine) == ENGINE and pathlib.Path(project) == tmp_path
