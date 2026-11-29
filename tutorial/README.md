# Search for a better Max-Cut solver

Use an AI crew to improve a greedy solver on real Internet topologies. Aim for a 5% mean gain on four reserved networks and a 15-minute goal from launch through reporting. Compilation takes place before the 15-minute clock starts.

Follow the [Search Loop quick start](../README.md#quick-start) with `tutorial/` as the workspace root. Run every command from that directory on Linux with Python 3.11+ and a signed-in host that supports the compiler and runtime roles.

```sh
python3 -B problem/dataset.py
```

The dataset command prepares the 12 graphs in `problem/cache/`. Campaign files and logs also stay under `tutorial/`. [Dataset, cache and evaluator guide](problem/README.md)

## 1. Generate a draft

The [Max-Cut draft](plan.md) is supplied. Copy it to the tutorial campaign directory, `auto_explore/<identifier>/plan.md`. The examples use `maxcut-demo` as the identifier.

```sh
mkdir -p auto_explore/maxcut-demo
cp -n plan.md auto_explore/maxcut-demo/plan.md
```

## 2. Review and approve the plan

Verify that it ranks complete batches on eight matched development graphs by mean paired gain over greedy and evaluates the four confirmation graphs after the finalist freeze. Check that the Scheduler can change solver code and parameters in response to measured results. Confirm the ten-minute build cutoff, 15-minute reporting target, and 20-minute outer limit.

```sh
cat auto_explore/maxcut-demo/plan.md
```

Record your approval of the reviewed revision.

## 3. Compile from the approved plan path

Prepare the tutorial settings. The example points `SEARCH_LOOP_ROOT` at `..` and supplies the benchmark and model bindings. If you already have `settings.toml`, check its roots against the example and select models available on your host.

```sh
cp -n settings.example.toml settings.toml
```

Pass both paths from `tutorial/` using the quick start’s compile request.

```sh
codex 'Follow ../artifacts/compile/compile_plan.md with search_plan_path="auto_explore/maxcut-demo/plan.md" and settings_path="settings.toml".'
```

The setup session pins the selected settings and returns the crew version, readiness, README, and exact Python start and resume commands.

## 4. Start Main

Once the crew is ready, run the start command from its README in an interactive terminal in `tutorial/`. For the first crew version, run:

```sh
python3 -B auto_explore/maxcut-demo/agents/v_01/host/launch.py start
```

Use the same launcher with `check` to verify the binding or `resume` to reconnect:

```sh
python3 -B auto_explore/maxcut-demo/agents/v_01/host/launch.py resume
```

Follow `auto_explore/maxcut-demo/dash.md` during the search. In the same directory, `decisions.md` traces a measured parent to the child the Scheduler proposed. At closeout, `measurements.md` links released scores to attempt records and `summary.md` reports the gain, coverage and elapsed time.

The authoritative attempt records and search profile live in `raw_logs/auto_explore/maxcut-demo/`. Git ignores both the campaign and raw log directories. [Profile viewer](../profiling/README.md)
