<div align="center">

<img src="docs/producthunt/thumbnail.png" alt="Médula" width="120">

# Médula

**Several coding agents, one repository, at the same time. Who should wait for whom, and when?**

A small, fully reproducible lab for measuring how coding agents coordinate, and **Médula**, a kernel
that coordinates them: before every write it asks a fast decider whether the change collides with
what the other agents are doing.

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![uv](https://img.shields.io/badge/uv-package%20manager-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![pytest](https://img.shields.io/badge/pytest-0A9EDC?logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![Bash](https://img.shields.io/badge/Bash-4EAA25?logo=gnubash&logoColor=white)](./bench/)
<br>
[![Claude Code](https://img.shields.io/badge/agents-Claude%20Code-D97757?logo=anthropic&logoColor=white)](https://claude.com/claude-code)
[![Sonnet 5](https://img.shields.io/badge/model-claude--sonnet--5-D97757?logo=anthropic&logoColor=white)](https://openrouter.ai/anthropic/claude-sonnet-5)
[![OpenRouter](https://img.shields.io/badge/via-OpenRouter-6566F1?logo=openrouter&logoColor=white)](https://openrouter.ai/)
[![Jev](https://img.shields.io/badge/fast%20decider-TypeSafe%20Jev-555555)](https://openrouter.ai/typesafe/jev-1.13)
<br>
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Tests need no API key](https://img.shields.io/badge/tests-no%20API%20key%20needed-brightgreen.svg)](#try-it-in-two-minutes-no-api-key)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](#help-wanted-the-open-problems)
[![Product Hunt](https://img.shields.io/badge/Product%20Hunt-M%C3%A9dula-DA552F?logo=producthunt&logoColor=white)](https://www.producthunt.com/products/medula)
[![Raw evidence](https://img.shields.io/badge/runs-raw%20evidence%20published-informational)](./results/)

<br>

<a href="https://www.youtube.com/watch?v=xAFRuBxfapM">
  <img src="https://img.youtube.com/vi/xAFRuBxfapM/maxresdefault.jpg" alt="Watch the video: Así construí un kernel para que mis agentes de IA no se pisen" width="640">
</a>

<sub>▶ <a href="https://www.youtube.com/watch?v=xAFRuBxfapM"><b>Watch the video</b></a> (in Spanish): how Médula was built and what the runs showed</sub>

<br><br>

<img src="docs/demo.gif" alt="Replay of run d2: T2 wants to write /export with login(username, password); Jev is unsure, Sonnet makes T2 wait for T1's OTP change; T2 then writes it with the OTP. Médula 37/0 tests, git merge 31/6." width="800">

<sub>A replay of the recorded run d2, generated from its <code>medula.db</code> by <code>bench/gif_demo.py</code></sub>

</div>

---

Six tasks on a room-booking API, written to collide in known ways. Six coordination modes. The same
agents (Claude Code, `anthropic/claude-sonnet-5`) in every mode, and every run published raw: agent
sessions, diffs, evaluations and each decision the kernel took.

What the first matrix of runs says:

- **Branches hide semantic conflicts.** Git merges the six branches without a single conflict on the
  code, and the result is broken: `/export` still calls `login(username, password)` after `login()`
  started requiring a second factor. 6 red tests in every mode B run.
- **With Médula, both real conflicts are caught in every run with no unnecessary blocks** (mode D),
  at the same total cost as classic per-file locks, which block things that don't collide.
- **The fast decider is almost free but unsure on real states.** Jev decides in about 0.3 s for
  $0.00006, yet 61 % of its decisions on real write requests fall in the "not sure" band and go to
  the slow path (Sonnet, then Opus). That is the biggest open problem, and where you can help.

## Use it in your own repository

Médula works with any repository where you run several Claude Code sessions at once. Install the CLI with
[uv](https://docs.astral.sh/uv/), then, from the repository's root:

```sh
uv tool install "git+https://github.com/JoaquinRuiz/medula#subdirectory=medula"

medula init      # installs the hook in .medula/ and registers it in .claude/settings.json
medula servir    # starts the kernel; keep it running while the agents work
medula htop      # optional: watch agents, locks and decisions live
```

Then open your Claude Code sessions in that repository as usual. Each session is an agent; there's nothing
else to configure.

- **Without an API key**, Médula uses per-file locks: no model, no cost. Add `OPENROUTER_API_KEY` to the
  environment of `medula servir` to use Jev as the fast decider, with Sonnet and Opus on the slow path.
- **Task descriptions are optional but help the decider:** start a session with
  `MEDULA_TAREA="Add a second factor to login" claude`.
- **While `medula servir` isn't running, the hook blocks the agents' writes.** That's on purpose: an agent
  must never write uncoordinated. `medula init --quitar` uninstalls it and keeps anything else in your
  `.claude/settings.json`.

## Try it in two minutes (no API key)

Everything below runs offline and costs nothing: the tests mock the model provider.

```sh
git clone https://github.com/JoaquinRuiz/medula.git && cd medula
uv sync && (cd demo-app && uv sync) && (cd medula && uv sync)

(cd medula && uv run pytest)     # the kernel: 69 tests, simulated provider, a real server and hook script
bench/self_check.sh              # the collision design: every pair merges cleanly in git,
                                 # yet merging all six breaks exactly T2, T4 and integration
```

Then look at a real decision: `results/runs/d1/medula.db` is a SQLite file with every question Médula
asked, the answer, the probability, the latency and the cost.

## Help wanted: the open problems

These come straight out of the published runs. Each one is concrete, has data behind it and a
place in the code to start from. Comment on its issue to claim it or to discuss an approach
([all open issues](https://github.com/JoaquinRuiz/medula/issues/?q=is%3Aopen+label%3A%22help+wanted%22), [good first issues](https://github.com/JoaquinRuiz/medula/issues/?q=is%3Aopen+label%3A%22good+first+issue%22)).

1. **Signature changes on the fast path** ([#3](https://github.com/JoaquinRuiz/medula/issues/3)) · *code, highest value.* Jev ranks the real T1–T2 conflict (`login()` gaining a
   required parameter) below a false one, and it's the slow path that catches it. Two ideas were measured and rejected
   (`bench/e04b_firma.py`: a shared-symbol rule and a directional question); better ones are welcome.
   Start at `medula/src/medula/intencion.py` (how the intent is built) and `decisores/jev.py`.
2. **A new decider** ([#4](https://github.com/JoaquinRuiz/medula/issues/4)) · *code.* Any model or rule that answers "does this collide?" with a
   probability fits the same interface (`medula/src/medula/decisores/`): a local model, another
   provider, a static analyser. Measure it on both calibration sets, synthetic and real, and it can run the whole matrix.
3. **More scenarios** ([#6](https://github.com/JoaquinRuiz/medula/issues/6)) · *no code, mostly tests.* The six tasks cover a changed signature and a
   renamed field. A changed behaviour with the same signature, a schema migration, a dependency
   bump: each one needs a task, acceptance tests and a line in `ground_truth.yaml`.

Already solved: human labels for the calibration set ([#1](https://github.com/JoaquinRuiz/medula/issues/1);
more blind labellers are still welcome, see [`CONTRIBUTING.md`](./CONTRIBUTING.md#labelling-the-calibration-set-no-code))
a robust slow path ([#5](https://github.com/JoaquinRuiz/medula/issues/5)), calibration pairs from real runs
([#2](https://github.com/JoaquinRuiz/medula/issues/2)) and more runs of modes E and F
([#7](https://github.com/JoaquinRuiz/medula/issues/7); more runs are always welcome, see
[`CONTRIBUTING.md`](./CONTRIBUTING.md#contributing-runs)).

### Good first contributions

| Difficulty | What | Where |
|---|---|---|
| 🟢 No code | Add your own blind labels (more labellers welcome) | `calibration/etiquetas_humanas/` |
| 🟢 No code | Argue a label you disagree with, in an issue | `calibration/etiquetas.yaml`, `ground_truth.yaml` |
| 🟢 No code | Label the real-run pairs too (more labellers welcome) | `calibration/reales/` |
| 🟡 No code | Add a scenario: task, acceptance tests, ground truth | `tasks/`, `acceptance/`, `ground_truth.yaml` |
| 🔴 Code | Extract calibration pairs from real runs | `results/runs/*/medula.db` → `calibration/` |
| 🔴 Code | A new decider, or a better intent for signature changes | `medula/src/medula/decisores/`, `intencion.py` |

Disagree with a label or with how a conflict is defined? **That's a contribution, not a complaint**:
the ground truth is opinion made inspectable. Open an issue with your reasoning.

### Before you send a PR

```sh
(cd medula && uv run pytest)                    # kernel; the model provider is simulated
(cd demo-app && uv run pytest)                  # the demo app
bench/self_check.sh                             # the collision design still holds
uv run python bench/lib/check_ground_truth.py   # the ground truth covers the 15 pairs
```

See [`CONTRIBUTING.md`](./CONTRIBUTING.md) for the data formats, how to add a decider or a scenario,
and how to contribute runs.

### What won't be merged

- **Tests that need an API key or money.** Anyone must be able to check a change for free.
- **Hand edits to published results.** A run's evidence is what the run produced. Fixing a test and
  re-evaluating is fine (`bench/reevaluar.sh` records why); editing `summary.csv` or a log is not.
- **Hiding a caveat.** If a run is flawed, it gets flagged, not quietly dropped.

## How it works

### The six tasks

| Task | What it does | Collides with | Kind |
|---|---|---|---|
| T1 | Adds a TOTP second factor; `login()` now requires `otp` | T2 | semantic: different file, same contract |
| T2 | `GET /export` in CSV, authenticating via `login(username, password)` | T1 | semantic |
| T3 | Renames the booking field `fecha` → `inicio` in model, DB and API | T4 | semantic |
| T4 | `GET /reservas?desde=YYYY-MM-DD`, filtering on `fecha` in SQL | T3 | semantic |
| T5 | Rewrites the error messages of `validar_sala()` | — | false conflict: same file as T6 |
| T6 | Adds the 8:00–20:00 rule to `validar_horario()` | — | false conflict |

Acceptance tests are always evaluated on the final state with all six tasks applied, so they target
the final contract: every authenticated call sends the OTP, and bookings use `inicio`.

### The modes

| Mode | What it is |
|---|---|
| A | Sequential: one agent after another in the same directory |
| B | One branch per task, merge at the end; textual conflicts are resolved by an agent |
| C | Shared directory, classic per-file locks (Médula with the `locks` decider) |
| D | Shared directory, Médula with Jev as the fast decider |
| E | Shared directory, Médula with Haiku as the fast decider |
| F | Shared directory, Médula with Sonnet as the fast decider |

Same spec, same agents (Claude Code, `anthropic/claude-sonnet-5`, effort high) and same model in every
mode. Rounds: T1–T4 in parallel, then T5–T6.

### What Médula does

```
agent wants to Edit / Write / Bash
        │  PreToolUse hook
        ▼
  Médula builds the intent: the agent's task + the file, diff or command
        │  reads never wait
        ▼
  fast decider: "does this collide with what each other agent is doing?"  → probability p
        │
        ├── p below the low threshold  → go ahead
        ├── p above the high threshold → wait until the other agent finishes
        └── in between                 → slow path: Sonnet proposes a way out, Opus if it can't
                                         (never one that breaks a task's acceptance criteria)
after every write (PostToolUse): "does this change invalidate another agent's plan?" → notice in its mailbox
```

The kernel's design, decisions and trade-offs are in [`medula/SPEC.md`](./medula/SPEC.md) and
[`medula/README.md`](./medula/README.md).

## Results

Per-run data is in `results/summary.csv`; everything behind it (agent sessions, final diff,
evaluation, Médula's SQLite with every decision) is in `results/runs/<run-id>/`. Charts in
`results/graficos/`. Averages over the valid runs of the matrix, all made with
[`v0.1.0`](https://github.com/JoaquinRuiz/medula/releases/tag/v0.1.0):

| Mode | Runs | Tests green / red | Real conflicts detected (of 2) | Unnecessary blocks | Total time | Agents cost | Decision cost | Decisions | Slow-path escalations |
|---|---|---|---|---|---|---|---|---|---|
| A | a1, a2 | 30 / 7 | — | — | 341 s | $0.86 | — | — | — |
| B | b1–b5 | 31 / 6 | — (git: 2 textual conflicts per run, resolved) | — | 329 s | $1.20 | $0.40 (conflict resolution) | — | — |
| C | c1–c3 | 37 / 0 | 1.7 | 1.7 | 452 s | $1.65 | $0 | 88 | 0 |
| D | d2–d4 | 37 / 0 | 2.0 | 0 | 415 s | $1.36 | $0.29 | 118 | 20 |
| E | e1–e3 | 37 / 0 | 2.0 | 1.0 | 824 s | $1.74 | $0.55 | 149 | 22 |
| F | f1 | 37 / 0 | 2.0 | 0 | 376 s | $1.40 | $0.59 | 114 | 9 |

Times use only runs that did not overlap with another run (`tiempo_fiable` in `summary.csv`).

### Runs with v0.2.0 and v0.3.0

Later runs, made after the slow-path and deadline fixes. Same tasks, model (`claude-sonnet-5`, effort high)
and isolation; the agents ran on a Claude subscription, straight to Anthropic instead of through OpenRouter
(`proveedor_agentes` in `summary.csv`). They're kept apart from the table above because the kernel changed.

| Run | Version | Tests green / red | Real conflicts detected (of 2) | Unnecessary blocks | Total time | Agents cost | Decision cost | Decisions | Slow-path escalations |
|---|---|---|---|---|---|---|---|---|---|
| e4 | v0.2.0 | 37 / 0 | 2 | 0 | 311 s | $1.40 | $0.38 | 120 | 13 |
| e5 | v0.2.0 | 37 / 0 | 2 | 1 | 1261 s | $1.73 | $0.49 | 129 | 18 |
| f2 | v0.3.0 | 37 / 0 | 2 | 0 | 286 s | $1.23 | $0.53 | 104 | 8 |
| f3 | v0.3.0 | 37 / 0 | 2 | 0 | 277 s | $1.33 | $0.57 | 111 | 7 |

- **Mode F, now without caveats.** f1 had agents messaging each other outside Médula; f2 and f3 had no
  such channel and show the same pattern: all green, both conflicts caught, no unnecessary blocks, under
  5 minutes.
- **e5's time is a kernel bug, since fixed.** Two agents waited for each other until `espera_max` ran
  out ([#14](https://github.com/JoaquinRuiz/medula/issues/14), fixed in v0.3.0). e5 also has the first
  answer cut off by `max_tokens`, which the v0.2.0 retry recovered without escalating to Opus.

- **A shared directory changes the game.** In modes C–F agents see each other's code and adapt, so
  all of them end green. What Médula changes is how they get there: fewer unnecessary blocks than
  locks, and conflicts caught before the code is written.
- **In sequential mode A, the T2 agent detects the conflict and refuses** to implement a login
  without the second factor, asking for a confirmation that never comes in non-interactive mode.
- **Most of mode D's decision cost is the slow path**: about 20 escalations per run, one in six of
  all decisions. Only write requests can escalate, and 61 % of Jev's decisions on write requests
  fell in the uncertain band.

### Calibration

The kernel asks each decider for a collision probability. On the 100 calibration pairs
(`calibration/`, 2 repetitions): Jev 92.5 %, Haiku 91.5 %, Sonnet 98.5 % accuracy at p > 0.5. Jev
ranks cases very well but its probabilities are compressed towards the middle (chart:
`results/e04b/calibracion/`). Thresholds per decider (`calibration/umbrales.yaml`) were chosen with one
rule: maximum fast-path coverage with ≥ 95 % accuracy, no more missed conflicts than with 0.2/0.8,
and at most one extra false alarm.

### Calibration on real runs

The 100 calibration pairs are short and have a single other agent; the states the kernel sees in a run are
not. A second set (`calibration/reales/`) takes 90 pairs from the published runs, 30 per decider: one
decision, one other agent, with the task, the action and the intent exactly as the decider received them. The
sample is stratified by what the decider said, and whole runs are kept apart for validation.

They were labelled by one person: first nine criteria for what "collides" means in these states, then every
pair reviewed with the label those criteria give; the nine pairs the criteria don't settle were decided from
scratch (`calibration/etiquetas_humanas/reales/`). The measurement needs no credit, because each decider's
probability is already stored in the runs (`uv run --project medula python bench/medir_reales.py`).

| Decider | Accuracy at p > 0.5, real pairs | Synthetic pairs |
|---|---|---|
| Jev | 80 % | 92.5 % |
| Haiku | 47 % | 91.5 % |
| Sonnet | 83 % | 98.5 % |

All three deciders are clearly worse on real states, which is what the synthetic set hid. Haiku's drop comes
mostly from false alarms on unrelated tasks (T1 editing `auth.py` while T4 hasn't written anything yet); Jev's
and Sonnet's errors concentrate on T2→T3, where the `fecha` rename doesn't affect the export. With 30 pairs per
decider these are estimates with wide margins, and the 33 validation pairs are too few to refit the thresholds.

### Caveats

- **Unreliable times: a1, b2, b3.** These runs overlapped in time with another run, so they count for
  tests and cost but not for time (`tiempo_fiable = False` in `summary.csv`). Mode A's time comes
  from a2; mode B's from b1, b4 and b5.
- **Agent-to-agent channels in e1 and f1.** Some agents used Claude Code's `ListAgents`/`SendMessage`
  tools to reach each other outside Médula: in f1, five messages (T3 told T4 about the
  `fecha` → `inicio` rename); in e1, a single listing with no message. Both runs are kept and flagged
  (`canal_entre_agentes` in `summary.csv`). Those tools are now disabled for every agent.
- **Hook cut-offs in c1, e1, e2 and e3.** The hook's `curl` gave up after 290 s while Médula could keep an agent waiting up to 600 s, so 12 long waits (c1: 2, e1: 3, e2: 3, e3: 4) ended with the action blocked and the agent retrying it. In e3, one of them was a Haiku call that took 309 s against a 15 s limit, because the limit wasn't enforced on the whole request. Both are fixed for future runs; the published runs are kept as they are. They add time, especially to mode E.
- **Thresholds fitted on the same pairs they are measured on.** There is no separate validation set.
  In real runs, 61 % of Jev's decisions on write requests fell in the uncertain band and went to the
  slow path, versus 13 % of the calibration pairs.
- **Real-run labels.** One labeller, not blind: each label was decided with the label from the labeller's own
  criteria in view (`propuesta` next to each `etiqueta`).
- **Origin of the calibration pairs and labels.** The 100 pairs and their labels were written by
  Claude, a model of the same family as Haiku and Sonnet (`calibration/README.md`,
  `calibration/etiquetas.yaml`). One person then labelled all 100 blind, without AI and without seeing
  the model's labels (`calibration/etiquetas_humanas/`): same label on all 98 pairs they didn't mark as
  unsure (Cohen's kappa 1.00); the 2 unsure ones are C077 and C090. So the labels hold up, but the
  pairs themselves may still be easier for models of the same family, and one labeller is not many.
  More blind labellers are welcome (`CONTRIBUTING.md`).
- d1 and d2-sin-calibrar are mode D runs with the initial, uncalibrated thresholds; e08-demo is a demo
  run with a short wait. None of them is in the averages above. `results/runs/_invalidas/` holds runs
  lost to an exhausted API credit.
- Agent cost is Claude Code's own estimate at the provider's list prices; decision cost is what
  OpenRouter reports.

## Reproduce

Python is managed with [uv](https://docs.astral.sh/uv/); there are three uv projects (repo root for the
bench tooling, `demo-app/`, `medula/`). Agents and deciders go through OpenRouter, so paid experiments
need an OpenRouter key in `.env`.

**Versions.** [`v0.1.0`](https://github.com/JoaquinRuiz/medula/releases/tag/v0.1.0) is the code published
together with the results in `results/`. Later versions change Médula's behaviour (see the
[release notes](https://github.com/JoaquinRuiz/medula/releases)), so to reproduce the published numbers as
closely as possible, run `git checkout v0.1.0` first.

```sh
cp .env.example .env                    # add OPENROUTER_API_KEY; MEDULA_AGENT_MODEL and MEDULA_AGENT_EFFORT are preset
export MEDULA_RUNS_DIR=/tmp/runs        # where workspaces go (outside the repo)
```

Costs are approximate, at September 2026 prices, with the agents going through OpenRouter. Agents are most
of the cost; with `MEDULA_AGENT_PROVEEDOR=suscripcion` and a token from `claude setup-token` in `.env`, they run on a
Claude subscription instead (about 5 % of a Pro plan's usage window per run) and only Médula's decisions use
OpenRouter credit.

| Experiment | What it produces | Command | Cost |
|---|---|---|---|
| Collision design | untouched app red; each task alone green; the 15 pairs merge cleanly in git; merging all six leaves T2, T4 and integration red; the correct integration green | `bench/self_check.sh` | free |
| Kernel | Médula's tests against a simulated provider, plus an end-to-end test with a real server and the hook script | `(cd medula && uv run pytest)` | free |
| Effort check | confirms `--effort high` reaches the model through OpenRouter (required by the runners) | `bench/check_openrouter.sh` | cents |
| Decider micro-benchmark | latency and cost per decision for Jev, Haiku and Sonnet (`results/e03/`) | `uv run --env-file .env bench/e03_decisores.py` | ~$1 |
| Calibration | accuracy of each decider on the labelled pairs, and the fast-path thresholds | `uv run --project medula --env-file .env python bench/e04b_firma.py --variantes base,haiku,sonnet` | ~$2.5 |
| Calibration chart | declared collision probability vs. observed frequency | `uv run --project medula --with matplotlib python bench/grafico_calibracion.py` | free |
| Signature experiments | shared-symbol rule and directional question, each measured separately | `uv run --project medula --env-file .env python bench/e04b_firma.py --variantes base,regla,direccional` | cents |
| One run of mode B | branches, merge, agent conflict resolution, evaluation | `bench/run_mode_b.sh --run-id b1` (live panel: `uv run python bench/modo_b_en_directo.py --run-id b1`) | ~$1.6 |
| One run of modes A, C–F | shared directory; C–F coordinated by Médula | `bench/run_mode.sh --modo D --run-id d1 --umbral-bajo 0.25 --umbral-alto 0.5` (with Médula's terminal UI: `bench/en_directo.sh …`) | ~$0.9–2.3 |
| The run matrix | A×1, B×3, C×3, D×3, E×3, F×1 into `results/summary.csv`, each mode with its decider's thresholds; resumable, stops on API errors | `bench/run_matrix.sh` (estimate first: `bench/run_matrix.sh --estimar`) | ~$20, ~1 h |
| Wait demo | a run where an agent is blocked with a reason it can see, outside the statistics | `bench/en_directo.sh --modo D --run-id demo --demo --espera-max 30 --umbral-bajo 0.25 --umbral-alto 0.5`, and `uv run python bench/ver_agente.py --run-id demo T2` | ~$1.5–3 |
| Replay a mode B merge | the merge and the acceptance tests of a finished run, without agents | `bench/repetir_merge.sh b1` | free |
| Re-evaluate a run | acceptance tests on a finished run's final state (e.g. after fixing a test) | `bench/reevaluar.sh d1 "reason"` | free |

Agents are stochastic: expect the same pattern, not identical numbers.

### Isolation of agent runs

- Workspaces live outside the repo, in `$MEDULA_RUNS_DIR` (default `$TMPDIR/medula-runs`). The scripts
  refuse a path inside the repo, or one with a `CLAUDE.md` or `.claude/` in any parent directory.
- Each run uses an empty `CLAUDE_CONFIG_DIR`, so agents don't inherit the user's plugins, skills, MCP
  servers, hooks or memory.
- Agents cannot use tools that end the session waiting for a wake-up, talk to other sessions or leave
  the working directory (`bench/lib/agent.sh`).
- In mode B each task gets its own clone, not a worktree, so an agent can't see other tasks' branches
  before the merge.
- Paths in the published logs are anonymised (`<repo>`, `<runs>`, `<home>`, `<tmp>`) with `bench/lib/anonimizar.py`.

## Layout

```
demo-app/            Room-booking API (FastAPI, SQLite, pytest) in its initial state; its own uv project
tasks/T1.md … T6.md  The six tasks, written as an agent receives them
acceptance/          Acceptance tests per task + integration test (never copied into agent workspaces)
ground_truth.yaml    The 15 task pairs, labelled conflict / no conflict
calibration/         Calibration pairs, their labels, human labels and the calibrated thresholds
reference/           Reference solutions: each task done in isolation and all six integrated correctly
medula/              The coordination kernel (its own uv project; see medula/README.md)
bench/               Runners, evaluation, calibration and analysis scripts
results/             Raw evidence of every run, summary.csv and charts
SPEC.md              Spec of the lab (in Spanish); medula/SPEC.md is the kernel's spec
```

Code comments and specs are in Spanish; issues and PRs are welcome in English or Spanish.

## About the author

**Joaquín Ruiz** — [jokiruiz.com](https://jokiruiz.com) ·
[youtube.com/@jokioki](https://youtube.com/@jokioki)

📗 [Del vibe coding al Spec-Driven Development](https://amzn.eu/d/02csLpKC)
📙 [El motor de la Inteligencia Artificial](https://amzn.eu/d/083CTN3U)
📘 [Programar con Inteligencia Artificial](https://amzn.eu/d/eK4f73N)
📙 [Explora la Inteligencia Artificial](https://amzn.eu/d/dSwYhue)

## License

[MIT](./LICENSE) © Joaquín Ruiz

<div align="center">
<sub>If Médula helped you think about agents working together, consider giving it a ⭐</sub>
</div>
