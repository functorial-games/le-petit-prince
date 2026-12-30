"""Execute the compatibility source and compare all 102 native activations."""
from pathlib import Path
import ast
import math
import os
import subprocess
import sys
import tempfile

from check_intervals import IDRIS, ROOT, observations, generate, HEADER


def compare(output, reference):
    values = ast.literal_eval(output.strip())
    if type(values) is not list or len(values) != 102:
        raise ValueError("expected one full activation vector")
    for index, (got, expected) in enumerate(zip(values, reference, strict=True)):
        if type(got) not in (int, float) or not math.isclose(
                got, expected, rel_tol=0, abs_tol=1e-12):
            raise ValueError(f"activation {index}: computed {got!r}, native {expected}")


def evaluate(directory, source, compiler):
    directory.mkdir()
    (directory / "Main.idr").write_text(source)
    subprocess.run([compiler, "--cg", "chez", "-o", "snapshot", "Main.idr"],
                   check=True, cwd=directory)
    return subprocess.check_output([directory / "build/exec/snapshot"],
                                   cwd=directory, text=True)


def main():
    compiler = Path(sys.argv[1]).resolve(strict=True)
    source = IDRIS.read_text()
    if HEADER.read_text() != generate(observations()):
        raise ValueError("regenerate the native projection first")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        native = root / "native"
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Werror",
                        "-I", ROOT / "android/native", ROOT / "android/native/face_ui.c",
                        ROOT / "android/tests/preview_table.c", "-lm", "-o", native],
                       check=True)
        reference = list(map(float, subprocess.check_output([native], text=True).split()))
        if len(reference) != 102 or max(reference) <= 0:
            raise ValueError("incomplete or inactive native projection")
        compare(evaluate(root / "original", source, compiler), reference)
        if source.count("/ 200.0") != 1:
            raise ValueError("update the midpoint mutation for the current source")
        changed = evaluate(root / "double", source.replace("/ 200.0", "/ 100.0"), compiler)
        try:
            compare(changed, reference)
        except ValueError as error:
            if not str(error).startswith("activation 0:"):
                raise
            print("Rejected doubled activation", error)
        else:
            raise ValueError("wrong midpoint passed")
        print("All 102 evaluated activations match the native brow preset")


if __name__ == "__main__":
    main()
