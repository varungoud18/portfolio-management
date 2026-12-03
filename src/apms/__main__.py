import argparse
import json
import time

from .simulation import Config, run, summary


def main():
    parser = argparse.ArgumentParser(prog="apms")
    for name in ("seed", "clients", "days", "cost_bps"):
        parser.add_argument(f"--{name.replace('_', '-')}", type=int, default=getattr(Config, name))
    parser.add_argument("--no-signal", dest="use_signal", action="store_false")
    args = parser.parse_args()
    start = time.perf_counter()
    result = summary(run(Config(**vars(args))))
    result["runtime_seconds"] = round(time.perf_counter() - start, 2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
