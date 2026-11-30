"""Pin campaign settings and materialize the seven role definitions before dispatch."""

import argparse
import errno
import hashlib
import json
import os
import re
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory


ARTIFACTS = Path(__file__).resolve().parents[1]
ROLES = {
    "compile/Compile-Planner": "Arch-Analyzer",
    "compile/Compile-Implementer": "Power-Implementer",
    "agents/Main": "Monitor",
    "agents/search-scheduler": "Analyzer",
    "agents/solution-planner": "Analyzer",
    "agents/solution-implementer": "Implementer",
    "agents/solution-executor": "Monitor",
}


def bind(settings_path, crew_dir):
    settings_bytes = settings_path.read_bytes()
    settings = tomllib.loads(settings_bytes.decode())
    roots = settings["roots"]
    for key in ("EXP_ROOT", "RAW_ROOT", "TOOL_ROOT", "PROMPT_ROOT", "SEARCH_LOOP_ROOT"):
        if not roots.get(key):
            raise ValueError(f"Set {key} in the workspace settings")
    if Path(roots["SEARCH_LOOP_ROOT"]).resolve() != ARTIFACTS.parent:
        raise ValueError("SEARCH_LOOP_ROOT must select this checkout from the workspace root")
    agents_dir = crew_dir.resolve().parent
    if agents_dir.name != "agents" or agents_dir.parent.parent != Path(roots["EXP_ROOT"]).resolve():
        raise ValueError("Crew directory must be under EXP_ROOT/<session_id>/agents/<crew_version>")
    destination = crew_dir / "bindings"
    files = {"settings.toml": settings_bytes}
    for role, capability in ROLES.items():
        source = (ARTIFACTS / role).with_suffix(".toml")
        spec = tomllib.loads(source.read_text(encoding="utf-8"))
        model = settings["models"][capability]
        if model["model"].startswith("<") or not model["model"].strip():
            raise ValueError(f"Select an available model for {capability}")
        instructions = spec.pop("developer_instructions")
        # Registration can move the TOML. Keep its source references resolvable.
        def source_link(match):
            target, fragment, anchor = match[1].partition("#")
            path = str((source.parent / target).resolve()) + fragment + anchor
            if any(c.isspace() or c in "()" for c in path):
                path = f"<{path}>"
            return f"]({path})"

        instructions = re.sub(r"\]\((?!https?://)([^()\s]+)\)", source_link, instructions)
        for key, value in roots.items():
            instructions = instructions.replace(f"<{key}>", value)
        spec.update(model=model["model"], model_reasoning_effort=model["effort"])
        lines = [f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in spec.items()]
        # Preserve multiline instructions in the registered files.
        escaped = [json.dumps(line, ensure_ascii=False)[1:-1] for line in instructions.splitlines()]
        lines.extend(['developer_instructions = """', *escaped, '"""'])
        files[source.name] = ("\n".join(lines) + "\n").encode()

    crew_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=crew_dir) as staging:
        bundle = Path(staging) / "bindings"
        bundle.mkdir()
        for name, data in files.items():
            (bundle / name).write_bytes(data)
        try:
            os.rename(bundle, destination)
        except OSError as exc:
            if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                raise
            if any(
                not (destination / name).is_file() or (destination / name).read_bytes() != data
                for name, data in files.items()
            ):
                raise ValueError(f"Bindings differ in {destination}. Use a fresh crew version.") from exc
    return hashlib.sha256(settings_bytes).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings_path", type=Path)
    parser.add_argument("crew_dir", type=Path)
    args = parser.parse_args()
    print(bind(args.settings_path, args.crew_dir))
