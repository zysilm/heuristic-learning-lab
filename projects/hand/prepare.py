from pathlib import Path
from assets import prepare

if __name__ == "__main__":
    from assets import REF, RAW, UPSTREAM, EVALUATOR, fetch

    prepare(Path(__file__).parent / "workspace")
    fetch(REF / "eval.py", f"{RAW}{UPSTREAM}/eval.py", EVALUATOR)
