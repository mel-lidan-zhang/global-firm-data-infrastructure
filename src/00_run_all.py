"""Run the whole demo: create the mock inputs, then build the panels.

Run from any directory:  python src/00_run_all.py
"""

from pathlib import Path
import runpy


SRC = Path(__file__).resolve().parent

for script in ["01_create_mock_data.py", "02_build_panel.py"]:
    print(f"\n===== {script} =====")
    runpy.run_path(str(SRC / script), run_name="__main__")
