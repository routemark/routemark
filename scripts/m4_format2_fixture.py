"""Produce real package format-2 output from explicitly synthetic scratch records.

Run with the working tree's absolute PYTHONPATH and Python interpreter. No
network, provider, real home or key is used. --out names the resulting fixture.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from routemark import organisations, state, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="routemark-m4-format2-") as directory:
        scratch = Path(directory)
        with patch.dict(os.environ, {"HOME": str(scratch / "home"), "ROUTEMARK_HOME": str(scratch / "state"),
                                     "CODEX_HOME": str(scratch / "codex")}):
            project = scratch / "orders"; project.mkdir()
            (project / "routemark.toml").write_text('org = "northwind"\nname = "orders"\ncontainment = "open"\ndata_policy = "unrestricted"\n[checks]\ncommands = []\n')
            checked = {"organisation": "northwind", "person": "Sam",
                       "person_id": "11111111-1111-4111-8111-111111111111",
                       "key_id": "22222222-2222-4222-8222-222222222222"}
            # The known synthetic check result models the service's frozen contract.
            with patch.object(organisations, "trigger", lambda: None):
                organisations.connect("rm_" + "AbCd0123_-" * 4 + "xyz", checked, "Sam's laptop", False)
            run, where = state.new_run(state.home())
            account = {"run": run, "project": str(project), "started": "2026-10-11T12:00:00+00:00",
                       "ended": "2026-10-11T12:01:00+00:00", "abandoned": {"at": "2026-10-11T12:01:00+00:00"},
                       "harness": "opencode", "provider": "synthetic", "model": "synthetic"}
            organisations.record_at_start(account)
            (where / "run.json").write_text(json.dumps(account))
            document = summary.document("northwind")
            args.out.write_text(json.dumps(document, indent=2) + "\n")


if __name__ == "__main__":
    main()
