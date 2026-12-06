from pathlib import Path

from pipeline.seed.from_surveys import SurveyPaths, extract_raw

FIX = Path(__file__).parent / "fixtures" / "seed"


def test_extract_raw_finds_names():
    raw = extract_raw(SurveyPaths(quant_review=FIX, neuro_data=FIX))
    assert "MAX78000" in raw["platform"]
    assert "STM32H7" in raw["platform"]
    assert "Loihi 2" in raw["platform"]
    assert "ai8x-tools" in raw["toolchain"]
    assert "Lava" in raw["toolchain"]
    assert "BrainChip" in raw["vendor"]


def test_extract_raw_skips_none_hardware():
    raw = extract_raw(SurveyPaths(quant_review=FIX, neuro_data=FIX))
    assert not any(n.lower().startswith("none") for n in raw["platform"])


def test_extract_raw_sorted_unique():
    raw = extract_raw(SurveyPaths(quant_review=FIX, neuro_data=FIX))
    for names in raw.values():
        assert names == sorted(set(names), key=str.casefold)
