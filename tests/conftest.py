from pathlib import Path

import pytest
import yaml

from pipeline.entities import Registry

PLATFORMS = [
    {"id": "max78000", "name": "MAX78000", "type": "platform", "aliases": ["MAX78000"], "parent": None,
     "vendor": "analog-devices", "class": "mcu-npu"},
    {"id": "stm32", "name": "STM32", "type": "platform", "aliases": ["STM32"], "parent": None,
     "vendor": "st", "class": "mcu"},
    {"id": "stm32n6", "name": "STM32N6", "type": "platform", "aliases": ["STM32N6", "STM32N657"], "parent": "stm32",
     "vendor": "st", "class": "mcu-npu"},
    {"id": "gap9", "name": "GAP9", "type": "platform", "aliases": ["GAP9"], "parent": None,
     "vendor": "greenwaves", "class": "mcu-npu"},
    {"id": "loihi-2", "name": "Loihi 2", "type": "platform", "aliases": ["Loihi 2", "Loihi2"], "parent": None,
     "vendor": "intel", "class": "neuromorphic"},
]
TOOLCHAINS = [
    {"id": "ai8x", "name": "ai8x", "type": "toolchain", "aliases": ["ai8x-training", "ai8x-synthesis"],
     "parent": None, "vendor": "analog-devices"},
]


def write_registry(directory: Path, platforms=PLATFORMS, toolchains=TOOLCHAINS) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "platforms.yaml").write_text(yaml.safe_dump(platforms, sort_keys=False))
    (directory / "toolchains.yaml").write_text(yaml.safe_dump(toolchains, sort_keys=False))
    (directory / "vendors.yaml").write_text("[]\n")
    (directory / "applications.yaml").write_text("[]\n")
    (directory / "_candidates.yaml").write_text("[]\n")
    return directory


@pytest.fixture
def reg(tmp_path) -> Registry:
    return Registry.load(write_registry(tmp_path / "entities"))
