#!/usr/bin/env python3
"""Run check_run.py on every finished run of an iteration and save mechanical.json beside its outputs.

    check_all.py <iteration-dir> <runs-dir> <skill-evals-dir>
"""

import json
import subprocess
import sys
from pathlib import Path


class CheckAll:
    COPIES = {
        ("rust-pkcore-near-latest", "with_skill"): "pkcore-with/pkcore",
        ("rust-pkcore-near-latest", "without_skill"): "pkcore-without/pkcore",
        ("python-old-floor-service", "with_skill"): "py-with/ledgerd",
        ("python-old-floor-service", "without_skill"): "py-without/ledgerd",
        ("java-polyglot-monolith", "with_skill"): "java-with/orders-service",
        ("java-polyglot-monolith", "without_skill"): "java-without/orders-service",
    }

    @staticmethod
    def main(argv):
        iteration, runs, evals = Path(argv[1]), Path(argv[2]), Path(argv[3])
        tool = Path(__file__).with_name("check_run.py")
        for (case, config), copy in CheckAll.COPIES.items():
            outputs = iteration / case / config / "outputs"
            if not (outputs / "final_message.md").is_file():
                print(f"== {case} {config}: not finished")
                continue
            done = subprocess.run([sys.executable, str(tool), str(outputs), str(runs / copy), str(evals / case / "files")],
                                  capture_output=True, text=True)
            (iteration / case / config / "mechanical.json").write_text(done.stdout)
            data = json.loads(done.stdout)
            print(f"== {case} {config}")
            print("  ", {k: data[k] for k in ("reports", "report_lines", "changed_in_repo", "references", "resolved")})
            print("   unresolved:", data["unresolved"][:10])


if __name__ == "__main__":
    CheckAll.main(sys.argv)
