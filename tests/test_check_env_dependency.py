"""An empty namespace can survive uninstalling the actual Gradio package."""

from types import SimpleNamespace

import check_env


def test_gradio_requires_blocks(tmp_path, monkeypatch):
    (tmp_path / "requirements.txt").write_text("gradio>=5.0,<6.0\n")
    monkeypatch.setattr(check_env, "PROJECT_ROOT", tmp_path)
    module = SimpleNamespace()
    monkeypatch.setattr(check_env.importlib, "import_module", lambda name: module)
    broken = check_env.EnvironmentChecker()
    broken._check_dependencies()
    assert broken.errors == ["gradio 未安装"]
    module.Blocks = object
    healthy = check_env.EnvironmentChecker()
    healthy._check_dependencies()
    assert not healthy.errors
