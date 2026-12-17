import json
import sys
from pathlib import Path

import setup as forge_setup


def test_bridges():
    assert forge_setup.BRIDGES["gemini"] == "gemini_bridge.py"
    assert len(forge_setup.BRIDGES) == 10  # fase das pontes: 6 novas registradas


def test_bridge_command():
    cmd = forge_setup.bridge_command("gemini", ["--dry-run"])
    assert cmd[-1] == "--dry-run"
    assert cmd[1].endswith("gemini_bridge.py")


def test_bridge_provider_invalido():
    import pytest
    with pytest.raises(KeyError):
        forge_setup.bridge_command("nada", [])


def test_save_e_load_config(tmp_path, monkeypatch):
    monkeypatch.setattr(forge_setup, "CONFIG", tmp_path / "config.json")
    saved = forge_setup.save_config("deepseek", str(tmp_path), 300)
    assert saved["provider"] == "deepseek"
    loaded = forge_setup.load_config()
    assert loaded == saved


def test_config_inexistente(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(forge_setup, "CONFIG", tmp_path / "nao.json")
    with pytest.raises(FileNotFoundError):
        forge_setup.load_config()


def test_provider_invalido_na_config(tmp_path, monkeypatch):
    import pytest
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"provider": "nada", "vault": "."}), encoding="utf-8")
    monkeypatch.setattr(forge_setup, "CONFIG", cfg)
    with pytest.raises(ValueError):
        forge_setup.load_config()


def test_main_sem_vault(tmp_path, monkeypatch):
    monkeypatch.setattr(forge_setup, "CONFIG", tmp_path / "config.json")
    monkeypatch.delenv("OBSIDIAN_VAULT", raising=False)
    code = forge_setup.main(["--provider", "gemini"])
    assert code == 2


def test_main_grava_config(tmp_path, monkeypatch):
    monkeypatch.setattr(forge_setup, "CONFIG", tmp_path / "config.json")
    code = forge_setup.main(["--provider", "gemini", "--vault", str(tmp_path)])
    assert code == 0
    assert json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))["provider"] == "gemini"
