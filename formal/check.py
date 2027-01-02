"""Run the protocol proofs and check the axiom reports of exported theorems."""

from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
EXPORTS = {
    "Deliberation": {"cut_iff", "entire_slice", "no_extension", "first_fit"},
    "Hypothesis": {"supported_iff", "retained", "conditional"},
    "Control": {"pending_only_running", "proposal_origin", "ordered_writes",
                "no_return", "entire_tick"},
    "Evidence": {"failure_sticks", "success_origin", "need_new_effect",
                 "bounded_deferral", "feedback_equivalence", "consensus_exact", "refinement",
                 "completion_pass", "completion_failure", "indistinguishable"},
}
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}


def lean(*args):
    proc = subprocess.run(["lean", *args], cwd=HERE, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)
    print(proc.stdout, end="")
    if proc.returncode:
        sys.exit(proc.returncode)
    return proc.stdout


def main():
    version = (HERE / "lean-toolchain").read_text().strip().split(":v")[-1]
    if f"version {version}," not in lean("--version"):
        sys.exit(f"Expected Lean {version} in formal/")
    for module, required in EXPORTS.items():
        output = lean("-DwarningAsError=true", f"{module}.lean")
        found = set()
        for name, axioms in re.findall(
            rf"'Weftlark\.{module}\.(\w+)' (?:depends on axioms: \[([^]]*)\]|does not depend on any axioms)",
            output,
        ):
            extra = set(axioms.split(", ")) - ALLOWED - {""}
            if extra:
                sys.exit(f"Unexpected axioms for {name}: {sorted(extra)}")
            found.add(name)
        if required != found:
            sys.exit(f"Check #print axioms for {module}: {sorted(required ^ found)}")


if __name__ == "__main__":
    main()
