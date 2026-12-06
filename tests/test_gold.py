from pathlib import Path

import pytest

from pipeline.eval.gold import draft_neuro, draft_quant, neuro_papers, quant_papers

FIX = Path(__file__).parent / "fixtures" / "seed"


@pytest.fixture
def real_reg():
    from pipeline.config import REPO_ROOT
    from pipeline.entities import Registry
    return Registry.load(REPO_ROOT / "data" / "entities")


def test_quant_papers_merge_rows_by_bibkey(tmp_path):
    (tmp_path / "extraction_D.csv").write_text(
        "bibkey,family,devices,category,quant_method,bit_width,framework,task_metric,power_mw,energy_mj,"
        "measurement_level,latency_ms,model_size_kb,ram_kb,estimates,source_loc,verified\n"
        "k1,ARM,STM32H7,HAR,PTQ,INT8,TFLite Micro,,,,board,12,,,,Table 2,yes\n"
        "k1,ARM,STM32F4,HAR,PTQ,INT8,TFLite Micro,,,,board,30,,,,Table 2,yes\n")
    refs = {"k1": {"title": "HAR on two MCUs", "doi": "", "arxiv": "", "year": "2024"}}
    papers = quant_papers(tmp_path, refs)
    assert len(papers) == 1 and papers[0]["devices"] == ["STM32H7", "STM32F4"]


def test_draft_quant_record(real_reg):
    paper = {"bibkey": "k1", "devices": ["MAX78000"], "categories": ["Keyword Spotting"], "bit_widths": ["INT8"],
             "frameworks": ["PyTorch", "ai8x-tools"], "measured": True}
    exp = draft_quant(paper, real_reg)
    assert exp["in_scope"] is True and exp["execution_level"] == "measured-on-device"
    assert exp["platforms"] == [{"name": "MAX78000", "entity_id": "max78000", "role": "deployed-on"}]
    assert [a["entity_id"] for a in exp["applications"]] == ["kws"]
    assert exp["precision"] == ["int8"]
    assert [t["entity_id"] for t in exp["toolchains"]] == ["ai8x"]


def test_draft_quant_domain_category_is_unlabeled(real_reg):
    paper = {"bibkey": "k2", "devices": ["ESP32-S3"], "categories": ["Agriculture"], "bit_widths": ["INT8"],
             "frameworks": [], "measured": False}
    exp = draft_quant(paper, real_reg)
    assert exp["applications"] is None and exp["execution_level"] == "ran-on-device-unmeasured"


def test_draft_neuro_comparator_and_kind(real_reg):
    paper = {"population": "deployment", "target_kind": "NPU",
             "target_hardware": "STM32N657X0 MCU: ST Neural-ART NPU and Cortex-M55 CPU (same chip); comparator: Intel Loihi 2",
             "what_was_measured": "energy per inference measured on-board", "datasets": ["Speech Commands"],
             "toolchain": "ST Edge AI Core"}
    exp = draft_neuro(paper, real_reg)
    roles = {(p["entity_id"], p["role"]) for p in exp["platforms"]}
    assert ("stm32n6", "deployed-on") in roles and ("loihi-2", "compared-against") in roles
    assert exp["execution_level"] == "measured-on-device" and exp["in_scope"]


def test_draft_neuro_algorithm_is_out_of_scope(real_reg):
    paper = {"population": "algorithm", "target_kind": "none", "target_hardware": "none", "what_was_measured": "",
             "datasets": ["ImageNet"], "toolchain": "PyTorch + SpikingJelly"}
    exp = draft_neuro(paper, real_reg)
    assert exp["in_scope"] is False and exp["platforms"] == [] and exp["execution_level"] == "none"


def test_draft_neuro_gpu_target_is_out_of_scope(real_reg):
    paper = {"population": "deployment", "target_kind": "GPU", "target_hardware": "NVIDIA A100 GPU",
             "what_was_measured": "training time", "datasets": [], "toolchain": ""}
    assert draft_neuro(paper, real_reg)["in_scope"] is False


def test_neuro_papers_reads_fixture():
    assert [p["id"] for p in neuro_papers(FIX)] == ["a", "b", "c"]
