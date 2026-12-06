from pipeline.filter import load_terms, passes

TERMS = ["microcontroller", "embedded", "on-device", "neuromorphic", "edge device"]


def test_unknown_chip_with_generic_term_passes(reg):
    hit = passes("We deploy a CNN on the Quasar-9 microcontroller.", reg, TERMS)
    assert hit.passed
    assert hit.terms == ["microcontroller"]
    assert hit.entities == []


def test_plural_term_passes(reg):
    assert passes("Inference on low-cost microcontrollers", reg, TERMS).passed


def test_hyphenated_term_passes(reg):
    assert passes("On-device learning for wearables", reg, TERMS).terms == ["on-device"]


def test_registry_alias_passes(reg):
    hit = passes("Results on GAP9 and a MAX 78000 board", reg, TERMS)
    assert hit.passed
    assert hit.entities == ["gap9", "max78000"]


def test_cloud_training_fails(reg):
    assert not passes("We train ResNet-50 on 512 A100 GPUs", reg, TERMS).passed


def test_whole_words_only(reg):
    assert not passes("A disembedded representation", reg, TERMS).passed


def test_application_and_vendor_words_do_not_pass(tmp_path):
    from conftest import PLATFORMS, write_registry
    from pipeline.entities import Registry
    import yaml
    d = write_registry(tmp_path / "e")
    (d / "applications.yaml").write_text(yaml.safe_dump([{"id": "kws", "name": "Keyword spotting", "type": "application",
                                                          "aliases": ["vision"], "parent": None, "vendor": None}]))
    (d / "vendors.yaml").write_text(yaml.safe_dump([{"id": "st", "name": "ST", "type": "vendor", "aliases": [],
                                                     "parent": None, "vendor": None}]))
    reg = Registry.load(d)
    assert not passes("Vision transformers at ST scale", reg, TERMS).passed


def test_comment_lines_ignored(tmp_path):
    p = tmp_path / "terms.txt"
    p.write_text("# deployment terms\nmicrocontroller\n\n  # indented comment\nedge device  # inline\n")
    assert load_terms(p) == ["microcontroller", "edge device"]
