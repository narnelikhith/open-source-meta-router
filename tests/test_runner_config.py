from pathlib import Path

import pytest
import yaml

from src import run_sweep as runner


def valid_config():
    return {
        "experiment": {"name": "test_experiment"},
        "defaults": {"temperature": 0},
        "models": [{"name": "test_model"}],
    }


def write_config(tmp_path, config):
    path = tmp_path / "custom.yaml"
    path.write_text(
        yaml.safe_dump(config),
        encoding="utf-8",
    )
    return path


def test_default_config_loading():
    config = runner.load_config()

    assert "experiment" in config
    assert "defaults" in config
    assert "models" in config


def test_custom_config_loading(tmp_path):
    expected = valid_config()
    path = write_config(tmp_path, expected)

    assert runner.load_config(path) == expected


def test_custom_config_string_path(tmp_path):
    expected = valid_config()
    path = write_config(tmp_path, expected)

    assert runner.load_config(str(path)) == expected


def test_missing_config_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        runner.load_config(tmp_path / "missing.yaml")


def test_invalid_yaml_config(tmp_path):
    path = tmp_path / "invalid.yaml"
    path.write_text("models: [invalid", encoding="utf-8")

    with pytest.raises(yaml.YAMLError):
        runner.load_config(path)


def test_empty_config_file(tmp_path):
    path = tmp_path / "empty.yaml"
    path.write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="YAML mapping"):
        runner.load_config(path)


@pytest.mark.parametrize(
    "value",
    [["model1", "model2"], "invalid configuration", 123, True],
)
def test_invalid_top_level(tmp_path, value):
    path = write_config(tmp_path, value)

    with pytest.raises(ValueError, match="YAML mapping"):
        runner.load_config(path)


@pytest.mark.parametrize(
    "section",
    ["experiment", "defaults", "models"],
)
def test_missing_required_section(tmp_path, section):
    config = valid_config()
    del config[section]

    path = write_config(tmp_path, config)

    with pytest.raises(ValueError, match=section):
        runner.load_config(path)


@pytest.mark.parametrize(
    "section",
    ["experiment", "defaults"],
)
def test_invalid_mapping_section(tmp_path, section):
    config = valid_config()
    config[section] = "invalid"

    path = write_config(tmp_path, config)

    with pytest.raises(ValueError, match=section):
        runner.load_config(path)


@pytest.mark.parametrize(
    "models",
    [[], None, "invalid", {}],
)
def test_invalid_models_section(tmp_path, models):
    config = valid_config()
    config["models"] = models

    path = write_config(tmp_path, config)

    with pytest.raises(ValueError, match="non-empty list"):
        runner.load_config(path)


def test_invalid_model_entry(tmp_path):
    config = valid_config()
    config["models"] = ["invalid_model"]

    path = write_config(tmp_path, config)

    with pytest.raises(ValueError, match="mapping"):
        runner.load_config(path)


def test_gemma_pilot_configuration():
    root = Path(__file__).resolve().parents[1]

    config = runner.load_config(
        root / "configs" / "gemma_pilot.yaml"
    )

    assert len(config["models"]) == 1

    model = config["models"][0]

    assert model["name"] == "gemma3_4b"
    assert model["provider"] == "ollama"
    assert model["model_id"] == "gemma3:4b"
    assert model["enabled"] is True
    assert model["billing_mode"] == "local"
    assert model["think"] is False
    assert model["context_window"] == 4096
    assert model["base_url"] == (
        "http" + chr(58) + "//localhost:11434"
    )