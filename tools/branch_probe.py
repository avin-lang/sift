"""Run the SIFT tests against a disposable copy with simple if probes.

Only counts outcomes of single-line statement conditions without pattern
bindings. This is a way to locate gaps, not whole-program branch coverage.
Requires Python 3 and the Avin CLI. Run from anywhere in the checkout.
"""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def instrument(source, probes):
    lines = source.read_text().splitlines()
    for i, line in enumerate(lines):
        match = re.fullmatch(r"(\s*)if (.+?)( then .*)?", line)
        if not match:
            continue
        indent, condition, tail = match.groups()
        if " is " in condition or condition.endswith(("[", "(", "&&", "||")):
            continue
        index = len(probes)
        probes.append(f"{source.name}:{i + 1}  {condition}")
        lines[i] = f"{indent}if recordBranch({index}, {condition}){tail or ''}"
    return "\n".join(lines) + "\n"


def run(work):
    shutil.copy(ROOT / "avin.hocon", work)
    library = work / "dev" / "avinlang" / "sift"
    library.mkdir(parents=True)
    probes = []
    for path in sorted((ROOT / "dev" / "avinlang" / "sift").glob("*.avin")):
        (library / path.name).write_text(instrument(path, probes))
    (library / "probe.avin").write_text(f"""module dev.avinlang.sift

private val hits = Array.fill({len(probes) * 2}, false)
private recordBranch(id: int, condition: bool) -> bool
  val offset = if condition then 1 else 0
  hits(id * 2 + offset) = true
  condition

reportBranches()
  var i = 0
  while i < hits.length
    if hits(i) then println(s"hit $i")
    i += 1
""")
    checks = work / "checks"
    checks.mkdir()
    calls = []
    for path in sorted((ROOT / "tests").glob("*.avin")):
        text = path.read_text().replace("module tests", "module checks", 1)
        names = re.findall(r"^@test[^\n]*\n(\w+)\(\)", text, flags=re.M)
        if len(names) != text.count("@test("):
            raise ValueError(f"Unsupported test declaration in {path}")
        calls.extend(f"  checks.{name}()\n" for name in names)
        (checks / path.name).write_text(re.sub(r"^@test[^\n]*\n", "", text, flags=re.M))
    (work / "main.avin").write_text(
        "import checks\nimport dev.avinlang.sift\n\nmain()\n" + "".join(calls) + "  sift.reportBranches()\n"
    )
    env = dict(os.environ)
    env.setdefault("AVIN_CACHE", str(ROOT / ".avin" / "cache"))
    output = subprocess.check_output(["avin", "run", ".", "-O0"], cwd=work, env=env, text=True)
    hits = {int(n) for n in re.findall(r"^hit (\d+)$", output, flags=re.M)}
    print(f"{len(calls)} tests, {len(hits)}/{2 * len(probes)} sampled if outcomes reached")
    for i, description in enumerate(probes):
        for outcome in (False, True):
            if 2 * i + outcome not in hits:
                print(f"missing {str(outcome):5}  {description}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="sift-probe-") as tmp:
        run(Path(tmp))
