"""Optional negative controls for the published Lean theorems and examples."""

from pathlib import Path
import re
import subprocess
import sys
import tempfile

from check import HERE, main as check_baseline

# Keep each edit local to a model definition. Never change the claim to match.
CHANGES = {
    "Deliberation": [
        ("skip handback protection", "w.fallback - w.toFallback", "w.fallback"),
        ("skip actuation delay", "w.effect - w.toEffect", "w.effect"),
        ("skip remaining task", "w.completion - w.toCompletion", "w.completion"),
        ("admit zero duration", "0 < slice ∧", "0 ≤ slice ∧"),
        ("discard an exact fit", "slice ≤ cut w", "slice < cut w"),
        ("touch ticket expiry", "t < start + slice", "t ≤ start + slice"),
        ("ignore tightening", "t < cut w", "0 ≤ cut w"),
        ("skip the first fit", "if fits w start d", "if !fits w start d"),
    ],
    "Hypothesis": [
        ("uncovered cases", "closed && !live.isEmpty", "(closed || !closed) && !live.isEmpty"),
        ("no live cases", "!live.isEmpty", "true"),
        ("trust fit alone", "m.prediction = .pass", "m.prediction = m.prediction"),
        ("ignore contrary claims", "!(row.any (witness .fail))", "true"),
        ("pick the convenient case", "live.all", "live.any"),
    ],
    "Control": [
        ("same generation", "s.gen < g", "s.gen ≤ g"),
        ("recycle a sequence", "s.seq < n", "s.seq ≤ n"),
        ("reuse a consumed proposal", "pending := none, lastEnd := a.stop",
         "pending := some w, lastEnd := a.stop"),
        ("overlap", "s.lastEnd ≤ a.start", "s.lastEnd ≤ a.start + 1"),
        ("touch observation limit", "w.tick < w.lower", "w.tick ≤ w.lower"),
        ("touch expiry", "w.tick < w.expires", "w.tick ≤ w.expires"),
        ("keep candidate across ask", ".waiting, pending := none", ".waiting, pending := s.pending"),
    ],
    "Evidence": [
        ("relay refresh", "| .peer => (credits, 0)", "| .peer => (limit, 0)"),
        ("free deferral", "else (credits - 1, 1)", "else (credits, 1)"),
        ("vacuous consensus", "| [] => .unknown", "| [] => .pass"),
        ("choose first explanation", "if rest.all (fun h => decide (h = g))", "if rest.length ≥ 0"),
        ("ignore coverage", "else if covered = false", "else if covered ≠ covered"),
        ("empty always passes", "items = [] ∧ allowEmpty = false", "items ≠ items ∧ allowEmpty = false"),
        ("forget a failed subject", "if .fail ∈ items", "if .fail ∈ items ∧ covered = true"),
        ("ignore missing subject", "else if .unknown ∈ items", "else if .fail ∈ items"),
        ("ack means success", "| .ack | .exit => b",
         "| .ack => { b with result := .success }\n  | .exit => b"),
        ("pre-barrier proof", "b.cut < id", "b.cut ≤ id"),
        ("ignore last write", "max b.barrier b.lastEnd ≤ b.lower", "b.barrier ≤ b.lower"),
        ("ignore barrier time", "max b.barrier b.lastEnd ≤ b.lower", "b.lastEnd ≤ b.lower"),
        ("touch proof limit", "now < b.lower + ttl", "now ≤ b.lower + ttl"),
        ("ignore finish", "b.finished = true", "b.finished = b.finished"),
        ("ignore dispatch", "0 < b.lastEnd", "0 ≤ b.lastEnd"),
        ("accept older proof", "id = b.proof", "id ≤ b.proof"),
        ("ignore violation", "| .violation => { b with result := .failure }", "| .violation => b"),
        ("reuse old cut", "cut := b.proof", "cut := b.cut"),
        ("unknown counts as pass", "z = .pass then .success", "z ≠ .fail then .success"),
        ("overwrite failure", "if b.result = .unknown", "if b.result ≠ .success"),
    ],
}


def compile_text(path, code):
    path.write_text(code, encoding="utf-8")
    return subprocess.run(["lean", "-j2", str(path)], cwd=HERE, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def main():
    check_baseline()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Mutant.lean"
        for module, changes in CHANGES.items():
            source = (HERE / f"{module}.lean").read_text(encoding="utf-8")
            first = re.search(r"^(?:private )?theorem ", source, re.MULTILINE).start()
            model, proofs = source[:first], source[first:]
            for label, old, new in changes:
                if model.count(old) != 1:
                    sys.exit(f"Update mutation target for {label!r}")
                changed = model.replace(old, new)
                # A syntax or type error in a mutated definition proves nothing.
                definitions = compile_text(path, changed + f"end Weftlark.{module}\n")
                if definitions.returncode:
                    sys.exit(f"Invalid model for {label!r}\n{definitions.stdout}")
                result = compile_text(path, changed + proofs)
                errors = re.findall(r"Mutant\.lean:(\d+):\d+: error", result.stdout)
                if not result.returncode or not any(int(n) > changed.count("\n") for n in errors):
                    sys.exit(f"Missing proof or example failure for {label!r}\n{result.stdout}")
                print(f"{module} rejected change: {label}")


if __name__ == "__main__":
    main()
