"""Start, resume or check the search crew containing this launcher."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "resume", "check"))
    action = parser.parse_args().action

    import campaign_host

    crew = Path(__file__).resolve().parents[1]
    blockers = campaign_host.verify_binding(crew)
    if not isinstance(blockers, list) or not all(isinstance(reason, str) and reason for reason in blockers):
        raise SystemExit("Host verification must return a list of launch blockers.")
    if action == "check":
        print(json.dumps({"ready": not blockers, "blockers": blockers}))
        return 1 if blockers else 0
    if blockers:
        raise SystemExit("Campaign activation blocked: " + ", ".join(blockers))
    # Match the objective the native host stores for reattachment.
    goal = (crew / "main-start.md").read_text(encoding="utf-8").strip()
    return campaign_host.open_primary(crew, action, goal)


if __name__ == "__main__":
    raise SystemExit(main())
