---
name: autoresearch-colab
description: Run autonomous Karpathy-style ML fine-tuning and evaluation loops on Google Colab via `google-colab-cli` without burning idle credits or requiring human babysitting. Use when iterating on model training, fine-tuning, hyperparameter sweeps, or GPU evaluations on Colab.
---

# Autoresearch on Colab

Run fast, self-healing ML experiment loops on Google Colab using `google-colab-cli` (`colab`). Combines Karpathy's `autoresearch` discipline (short fixed clock, single mutable config/script, frozen harness, scalar score, keep-or-discard `results.tsv`) with strict Colab runtime hygiene and event-driven wakeups so zero compute units burn idle.

## Non-Negotiable Rules (Credit Hygiene)

1. **Pre-flight locally before `colab new`.** Never rent a GPU before running local syntax checks, config validation, and a tokenizer round-trip check (verify chat template, thinking tags, and native tool-call format on sample rows). If pre-flight fails, fix locally before touching Colab.
2. **Always run long work inside an active foreground Jupyter kernel cell.** `google-colab-cli` has no keep-alive daemon; Colab's backend keeps a VM alive only while a kernel cell is `BUSY`. Launching `nohup ... &` and letting the cell return leaves the kernel `IDLE`, and Colab's idle reaper will recycle the VM mid-run (typically within 15 to 20 minutes).
3. **Emit a 60-second heartbeat from the foreground cell.** When wrapping a subprocess (`train.py` or `eval.py`) that writes to a log file, have the foreground Python cell print a one-line heartbeat every 60 seconds and update `/content/work/status.json`. This keeps both the Colab kernel `BUSY` and the CLI websocket active.
4. **Verify launch within 60 seconds.** Never walk away from a freshly launched run until you confirm the remote PID is alive and the log file or `status.json` is actively growing. If the initial `colab exec` handshake drops, catch it immediately rather than letting the VM sit idle.
5. **Reuse one warm VM across consecutive experiments.** Keep model weights, compiled inference binaries (such as `llama-server`), and pinned packages cached on disk across `exp-01..N` instead of rebuilding and re-downloading on every experiment. Use `colab restart-kernel -s <name>` to clear GPU VRAM without losing disk cache.
6. **Pin exact package versions.** Package resolvers (including `uv`) can silently install mismatched library versions (for example an older training framework against a newer `transformers`). Pin known-good versions and run a 5-second import verification before downloading multi-gigabyte checkpoints.
7. **Never run interactive `colab` commands from an agent.** `colab repl`, `colab auth`, `colab drivemount`, and bare `colab ssh` expect a TTY and will hang or fail. Use `colab exec -s <name> -f script.py`, `colab upload`, `colab download`, `colab install`, `colab status`, `colab usage`, `colab sessions`, and `colab stop`.
8. **Stop the VM the instant work ends or hits an unrecoverable error.** Always run `colab stop -s <name>` (or `colab run` without `--keep` for one-shot scripts, which guarantees teardown even on exception) and verify `colab sessions` shows zero unintended active runtimes.

## Karpathy Autoresearch Loop

Structure the experiment repo cleanly:

- **Immutable harness:** data validation, training runner, evaluation script, and watcher stay frozen across experiments unless fixing a verified bug.
- **Single mutable target:** change one clear hypothesis per iteration in a single config or training file (`configs/current.yaml` or `train.py`).
- **One scalar decision metric:** combine sub-benchmarks into a single objective score (plus any secondary efficiency metric such as output tokens per task).
- **Two-stage eval gate:**
  1. **Fast gate (5 to 15 min):** run a deterministic small slice first. If the candidate loses to the current best score, **discard immediately** and skip the full eval.
  2. **Full eval (promotion gate):** only run the full benchmark suite when a candidate beats the fast gate.
- **Append-only ledger (`results.tsv`):** record every run (`exp_id`, key metrics, `keep` or `discard`, concise root-cause note) and revert losing config changes before starting the next hypothesis.

## Standard Iteration Workflow

### 1. Check account balance and active sessions
```bash
colab usage
colab sessions
```
Always check for orphaned sessions before provisioning a new VM.

### 2. Local pre-flight (mandatory)
Verify before allocating a GPU:
- Syntax passes (`python3 -m py_compile ...`) on every training and eval file.
- Dataset formatting matches the base model's **actual** `chat_template.jinja`:
  - Check whether thinking belongs in a separate `reasoning_content` field vs inline `<think>` tags (putting `<think>` inside `content` on templates that read `reasoning_content` produces corrupted `<think></think><think>` double tags).
  - Check native tool-call syntax (XML `<function=...><parameter=...>` vs JSON) and native `role: "tool"` handling.
  - Check assistant loss-mask boundaries (`train_on_responses_only` / `{% generation %}`) so prompt tokens are masked and completion tokens match inference exactly.

### 3. Provision or reuse a warm VM
```bash
# Always name sessions explicitly (-s)
colab new -s exp-lab --gpu L4
# Verify GPU, VRAM, and disk immediately
colab exec -s exp-lab -f precheck.py
```
If an A100/H100 request hangs or returns 503/400, cancel promptly and fall back to an available GPU tier (such as `L4`) rather than waiting indefinitely.

### 4. Run foreground cell with status beacon
Run training and evaluation inside a single foreground Python runner executed via `colab exec -s exp-lab --timeout 0 -f runner.py`. Have `runner.py` write `/content/work/status.json` every 30 to 60 seconds:

```json
{
  "state": "RUNNING",
  "phase": "sft",
  "pid": 1234,
  "elapsed_s": 420,
  "log_bytes": 18432,
  "gpu_util_pct": 98,
  "vram_used_gb": 19.4
}
```

Set `"state": "DONE"` on clean completion and `"state": "FAILED"` with the error tail on non-zero exit.

### 5. Event-driven wakeup watcher (no manual babysitting)
Run the bundled `scripts/watch_colab.py` locally as a background task immediately after confirming launch:

```bash
python3 scripts/watch_colab.py \
  -s exp-lab \
  --status-path /content/work/status.json \
  --log-path /content/work/run.log \
  --poll-seconds 90 \
  --stall-minutes 8 \
  --max-minutes 120 \
  --auto-stop-on-cap
```

`watch_colab.py` polls cheaply via `colab download` and exits immediately with structured JSON to wake the agent on any event:

| Event | Exit code | Meaning |
| --- | --- | --- |
| `DONE` | `0` | Remote run finished cleanly (harvest artifacts and evaluate/keep/discard) |
| `FAILED` | `2` | Remote script exited non-zero (includes log tail for immediate diagnosis) |
| `STALLED` | `3` | No log or status growth for `--stall-minutes` (auto-stops VM when `--auto-stop-on-cap` is set) |
| `BUDGET_CAP` | `4` | Wall-clock limit reached (auto-stops VM to enforce credit cap) |
| `LOST` | `5` | Session disappeared or was pruned by Colab |

### 6. Harvest, record, and decide
1. Download trained adapters/checkpoints, `metrics.json`, `config.yaml`, and eval summary locally **before** stopping the VM (and optionally copy to mounted Drive if the user mounted it interactively).
2. Compare against the best row in `results.tsv`:
   - Better score: mark `keep`, commit and push.
   - Worse or flat: mark `discard`, record exact root cause, revert mutable config, form the next single-variable hypothesis.
3. If no further experiment is queued immediately, run `colab stop -s exp-lab` and verify with `colab sessions`.

## Recovery Playbook

- **Wedged kernel or stale GPU VRAM:** `colab restart-kernel -s <name>` keeps cached weights and compiled binaries on disk while resetting Python and VRAM.
- **Inspect recent execution errors:** `colab log -s <name> -n 20` or `colab status -s <name>`.
- **Session pruned (404/401):** Run `colab sessions` to prune stale state, check what was saved locally or in Drive, and re-provision cleanly.
- **Slow native builds (e.g. `llama.cpp` CUDA):** Always pass `-DCMAKE_CUDA_ARCHITECTURES=<native_sm>` (e.g., `89` for L4) and cap parallel compiler jobs (`-j 6`) so Colab RAM never thrashes compiling unused GPU architectures.
