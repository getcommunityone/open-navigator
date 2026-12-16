---
title: Python Packaging Map
description: Which dependency manifest to use — the canonical uv workspace vs the runtime requirements.txt vs the optional environment-specific requirements-*.txt extras.
---

# Python Packaging Map

The repo carries several dependency manifests for historical and
environment-specific reasons. They are **not interchangeable** — this page is the
authoritative map of what each one is for. If you are onboarding, read the
[**Canonical path**](#canonical-path) first; everything else is an opt-in extra.

## Canonical path

- **`pyproject.toml` + `uv.lock` — the source of truth for the `packages/*` workspace.**
  This is a [uv](https://docs.astral.sh/uv/) workspace (`[tool.uv.workspace] members =
  ["packages/*"]`). The root `pyproject.toml` is *virtual* (not itself buildable). Install
  the workspace with:

  ```bash
  uv sync
  ```

  New Python belongs in `packages/` as a proper library — see `CLAUDE.md` and the
  [Cleanup Roadmap](./cleanup-roadmap.md).

- **`requirements.txt` — the application runtime dependency set.** This is what the
  Docker images, CI (`ci-build-test.yml`), and the `install.sh` / `install.ps1`
  bootstrap scripts install for the FastAPI app + ingestion/scraping runtime. It predates
  the uv workspace and still backs the deploy/runtime paths, so **it is load-bearing —
  do not delete or rename it** without rewiring those consumers (Dockerfile,
  Dockerfile.huggingface, CI, install scripts, deployment docs).

## Optional / environment-specific extras

Each `requirements-*.txt` is a deliberately-separate, self-documented extra (see the
header comment in each file). Install **on top of** the base only when you need that
workflow:

| File | Purpose | Install |
|---|---|---|
| `requirements-dbt.txt` | dbt-postgres for the dbt project. Pulls protobuf 6.x / pathspec that **conflict** with the main `.venv`, so it lives in a **separate** `.venv-dbt`. | `./packages/scrapers/scripts/openstates_setup_dbt_venv.sh` |
| `requirements-gemini-api.txt` | `google-genai` for transcript policy analysis (`meeting_transcript_policy.py`). | `pip install -r requirements-gemini-api.txt` |
| `requirements-transcript-diarize.txt` | Optional WhisperX speaker diarization (`--diarize`, `enrich_transcript_diarization --whisperx`); NumPy 2; needs `HF_TOKEN`. | **Its own `.venv-diarize`**, never the main `.venv` (see [WhisperX venv](#whisperx-venv-venv-diarize)). GPU diarization runs on Colab ([Colab GPU diarize](../deployment/colab-gpu-diarize.md)). |
| `requirements-spark.txt` | Spark / Delta Lake (~300 MB, needs a JDK). Only the discovery batch workflows use it. | `pip install -r requirements-spark.txt` |
| `requirements-ollama-scraping.txt` | Local Ollama + LangChain structured scraping. | `.venv/bin/pip install -r requirements.txt -r requirements-ollama-scraping.txt` |
| `requirements-cpu.txt` | CPU-only variant of the runtime (no CUDA), used by `Dockerfile.app` + the databricks/local install scripts. | `pip install -r requirements-cpu.txt` |
| `requirements-intel.txt` | Intel Arc / NPU-optimized ML stack (`intel-extension-for-pytorch`). | `pip install -r requirements-intel.txt` |

## Virtual environments

There is intentionally **more than one** venv:

- **`.venv`** — the main app/runtime + the uv workspace.
- **`.venv-dbt`** — isolated dbt environment (protobuf/pathspec pins conflict with
  `.venv`; see `requirements-dbt.txt`). The dbt project under `dbt_project/` is a
  standalone uv project for the same reason.
- **`.venv-diarize`** — optional, for local WhisperX diarization (see below).

## WhisperX venv (`.venv-diarize`)

WhisperX can't go in the main `.venv` (#1742, checked December 15, 2026). Every WhisperX 3.8 release needs
`huggingface-hub<1`, and the `llm` package's `sentence-transformers>=6.3` needs `huggingface-hub>=1.3`, so one
resolution can't hold both. The diarize path never imports `sentence-transformers`, so `.venv-diarize` installs
`core-lib` and `llm` with `--no-deps` and takes their other runtime dependencies from the requirements file:

```bash
uv venv -p 3.11 .venv-diarize
uv pip install --python .venv-diarize/bin/python -r requirements-transcript-diarize.txt
uv pip install --python .venv-diarize/bin/python --no-deps -e packages/core-lib -e packages/llm
export HF_TOKEN=...   # the pyannote models are gated
.venv-diarize/bin/python -m llm.gemini.enrich_transcript_diarization --video-id <id> --whisperx
```

- `uv pip check` then reports that `communityone-llm` wants `sentence-transformers` and `datasketch`. That's
  expected: neither is on the diarize path.
- The old `numpy<2` pin is gone. WhisperX 3.8 needs `numpy>=2.1`, and the pin only made pip fall back to an older
  `ctranslate2`. The range matches the GPU path (`llm.gpu.diarize_common.WHISPERX_PACKAGES`), and WhisperX pins
  `torch` itself. `packages/llm/tests/test_diarize_requirements_1742.py` keeps the file that way.
- Checked in a cloud session: the install resolves (WhisperX 3.8.6, torch 2.8.0, NumPy 2.4.6, pyarrow 26.0.1), and
  `whisperx`, `whisperx.diarize.DiarizationPipeline`, `llm.gemini.diarize_postprocess`,
  `llm.gemini.meeting_transcript_policy` and `llm.gemini.enrich_transcript_diarization` all import.
- Not checked there: a full CPU run on a recorded audio file. That needs `HF_TOKEN` for the gated pyannote models,
  plus downloads from Hugging Face and `download.pytorch.org` (the alignment model).
- On Linux, PyPI's `torch` comes with the CUDA libraries (about 7 GB in all). For a CPU-only machine, add
  `--extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match` to the first install.

## NumPy 2

The main `.venv` runs NumPy 2, and so does `uv.lock` (#1632).

- `pyarrow` 26 refuses to import beside NumPy 1 (`ImportError: pyarrow requires NumPy 2.0 or newer`), and it does
  not declare that requirement. No resolver, and no `pip check`, reports the mismatch: the first sign is a parquet
  read that fails.
- So the floor is written down where `pyarrow` is: `numpy>=2` in `packages/ingestion`, `packages/hosting` and
  `requirements.txt`. `packages/ingestion/tests/test_lock_numpy_pyarrow.py` fails if the lock ever pins NumPy 1
  again. CI installs from `requirements.txt` and never reads the lock, so that test is the only check on it.
- Never add a `numpy<2` cap to a workspace package, not even in an optional extra. One lock covers every package and
  every extra, so a cap in one of them holds the whole workspace on NumPy 1. That is how #1632 happened: a cap in the
  scrapers `ocr` extra.
- A tool that still needs NumPy 1 gets its own venv, as dbt does.

## After a dependency change: bring `.venv` up to date

Nothing updates a developer's `.venv` when a pull request changes `requirements.txt`, a `pyproject.toml` or
`uv.lock`. CI builds a new environment every run, so it stays green while a local venv falls behind. The usual
signs are an `ImportError` or `ModuleNotFoundError` in tests that pass in CI, or an API that won't start.

```bash
# 1. See what differs. Nothing is installed.
uv pip install --dry-run --python .venv/bin/python -r requirements.txt

# 2. Install the packages the change touched (here: the fix for #1632).
uv pip install --python .venv/bin/python 'numpy>=2.0' 'pyarrow==26.0.1'

# 3. Check declared requirements, then the pair that no resolver checks.
uv pip check --python .venv/bin/python
.venv/bin/python -c "import numpy, pyarrow; print(numpy.__version__, pyarrow.__version__)"
```

Then restart the API, which does not reload itself (`./start-all.sh`, or restart its tmux window).

Install the packages the change touched, not the whole file, unless you mean to. A venv that has been upgraded by
hand can be ahead of the exact pins in `requirements.txt`, and step 1 then lists downgrades too. Dropping
`--dry-run` from step 1 applies all of them and makes the venv match CI.

## Known cleanup follow-ups

These are **deferred** (each needs its own change + verification), tracked here so the
state is explicit rather than surprising:

- **`setup.py`** is legacy `setuptools` metadata, still referenced by the HuggingFace
  deploy script (`packages/hosting/scripts/huggingface/deploy-huggingface.sh`) and a
  rename-repo doc. It is a removal candidate **once that script is migrated** to the uv
  workspace — not before.
- **Consolidating the runtime onto uv** (so `requirements.txt` / `requirements-cpu.txt`
  are generated via `uv export` rather than hand-maintained) requires rewiring the
  Dockerfiles, CI, and install scripts together. It is a deliberate, scoped effort
  (Theme 4 of the repo-wide refactor & tech-debt plan).
