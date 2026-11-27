"""Start, resume or check the search crew containing this launcher."""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "resume", "check"))
    action = parser.parse_args().action

    import campaign_host

    crew = Path(__file__).resolve().parents[1]
    campaign_host.verify_binding(crew)
    if action == "check":
        return 0
    goal = (crew / "main-start.md").read_text(encoding="utf-8")
    return campaign_host.open_primary(crew, action, goal)


if __name__ == "__main__":
    raise SystemExit(main())
