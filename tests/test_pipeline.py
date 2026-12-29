"""Run the whole pipeline and check its outputs."""

from pathlib import Path
import subprocess
import sys

import pandas as pd

import ownership_metrics as om


ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "data/mock_data/financial.csv",
    "data/mock_data/ownership.csv",
    "outputs/firm_panel_financial.csv",
    "outputs/firm_panel_with_ownership_parent_fin.csv",
    "outputs/ownership_links.csv",
    "outputs/qa_report.csv",
]


def read(path):
    """File content with Windows line endings normalized."""
    return (ROOT / path).read_bytes().replace(b"\r\n", b"\n")


def test_pipeline_reproduces_the_committed_files():
    before = {path: read(path) for path in FILES}
    subprocess.run([sys.executable, str(ROOT / "src" / "00_run_all.py")], check=True, capture_output=True)
    for path in FILES:
        assert read(path) == before[path], f"{path} changed when the pipeline was re-run"


def test_row_counts_add_up():
    qa = pd.read_csv(ROOT / "outputs" / "qa_report.csv").set_index("check")["value"]
    dropped = qa["rows dropped: reporting scope not valid"] + qa["rows dropped: profit or assets missing"]
    assert qa["rows in input"] - dropped == qa["rows in panel (firm-years)"]
    assert qa["duplicate firm-years"] == 0


def test_panel_has_one_row_per_firm_year():
    panel, links, _ = om.load_outputs(ROOT)
    assert not panel.duplicated(subset=["master_firm_id", "year"]).any()
    assert not panel[["profit", "assets"]].isna().any().any()


def test_ownership_shares_are_valid():
    _, links, _ = om.load_outputs(ROOT)
    assert links["ownership_share"].between(0, 1).all()
    assert (om.concentration(links)["recorded_share"] <= 1 + 1e-9).all()


def test_mock_network_has_no_circular_ownership():
    _, links, _ = om.load_outputs(ROOT)
    assert not om.network_summary(links)["circular_ownership"].any()
    om.ultimate_owners(links)    # raises if a chain never ends
