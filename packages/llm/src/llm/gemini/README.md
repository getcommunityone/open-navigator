# Gemini meeting analysis

## Cheap path: AI Studio + Flash-Lite + transcript

**`meeting_transcript_policy.py`** uses the [Google AI Studio API](https://aistudio.google.com) (not the gemini.google.com browser). It sends **text only** — best fit for free-tier volume on `gemini-2.5-flash-lite`.

| Step | Cost |
|------|------|
| Speaker hints from `contacts.json` | Free (local scrape cache) |
| YouTube captions | Free (`youtube-transcript-api`) |
| Optional WhisperX diarization | Local GPU/CPU + `HF_TOKEN` |
| Policy JSON | API tokens on transcript text |

### Processing status (markdown dashboard)

Per-state counts: jurisdictions, YouTube catalog, bronze transcripts, on-disk
`01_transcripts` / `02_analysis` / `03_reports`:

```bash
.venv/bin/python -m llm.gemini.policy_processing_status_report
# → data/reports/policy_processing_status.md
# Includes last updated, in-progress elapsed time, and ETA (default: 2 reports per jurisdiction)
.venv/bin/python -m llm.gemini.policy_processing_status_report --target-videos 2 --stale-minutes 30
```

### Setup

```bash
pip install -r requirements-gemini-api.txt
# Optional diarization: not in the main .venv (see "WhisperX on this machine" below)
# export HF_TOKEN=...   # Hugging Face — pyannote diarization

export GEMINI_API_KEY=...   # https://aistudio.google.com/apikey
export GEMINI_FLASH_LITE_MODEL=gemini-2.5-flash-lite   # optional override
```

### Tuscaloosa: newest YouTube meetings first

**1. Refresh channel catalog in Postgres** (needs `YOUTUBE_API_KEY` in `.env`):

```bash
.venv/bin/python packages/scrapers/src/scrapers/youtube/load_youtube_for_jurisdiction.py \
  --jurisdiction-id municipality_0177256 \
  --jurisdiction-name Tuscaloosa \
  --state AL \
  --channel-id UC74dczS0B3MhDhUHp2ZGRPA \
  --max-videos 100 --force
```

Or the Tuscaloosa-specific helper (title filter `committee` / `meeting`):

```bash
.venv/bin/python packages/scrapers/src/scrapers/youtube/download_tuscaloosa_city_meeting_audio.py --catalog-only
```

**2. (Optional) Download Opus for WhisperX diarization** — newest `event_date` / `published_at` first:

```bash
.venv/bin/python packages/scrapers/src/scrapers/youtube/download_tuscaloosa_city_meeting_audio.py --download-only --limit 5
```

**3. Transcripts / policy from bronze, newest `last_updated` first:**

```bash
# List what would run (no API)
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --from-bronze --jurisdiction-id municipality_0177256 --limit 10 --dry-run

# Captions only — no GEMINI_API_KEY spend
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --from-bronze --jurisdiction-id municipality_0177256 --state AL \
  --limit 10 --transcript-only

# Captions + speaker hints + Flash-Lite policy JSON
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --from-bronze --jurisdiction-id municipality_0177256 --state AL --limit 3

# Local captions → Part 1 JSON + Part 2 Markdown (fully automated; needs GEMINI_API_KEY)
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --from-bronze --jurisdiction-id municipality_0177256 --state AL \
  --use-local-transcript --run-part-2 --limit 5

# Markdown only (you already have *_analysis.json)
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --part-2-only --jurisdiction-id municipality_0177256 \
  --video-id zpaawfaNsQM

# Same batch + WhisperX when Opus exists on disk
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --from-bronze --jurisdiction-id municipality_0177256 --state AL \
  --limit 3 --diarize
```

### Uncontested items → who presented (re-run policy after prompt update)

Part 1 now asks for `presenter_person_ids`, `motion`, and `media_anchor` on each `uncontested_items[]` row, plus **`places[]`** (addresses/sites) cross-linked via `place_refs` on decisions and uncontested items. Part 1 also fills `meeting.meeting_summary` / `agenda_summary` for the report header. Part 2 opens with **`## At a glance`** (attendees + 1–2 line summary), then contested axioms (**Why it matters** merges the old “one big thing” + stakes — no separate One Big Thing line).

**Geocode places after Part 1:**

```bash
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --video-id zpaawfaNsQM --use-local-transcript --geocode-places

# Or enrich an existing analysis JSON:
.venv/bin/python -m llm.gemini.enrich_analysis_places \
  data/cache/gemini_transcript_policy/municipality_0177256/*8220621518*analysis.json \
  --geocode
```
The pipeline injects `=== AGENDA SEGMENT HINTS ===` from caption cues (`Mike.`, `Agenda item …`).

```bash
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --video-id zpaawfaNsQM --jurisdiction-id municipality_0177256 --state AL \
  --use-local-transcript

.venv/bin/python -m llm.gemini.print_uncontested_speakers \
  data/cache/gemini_transcript_policy/municipality_0177256/*zpaawfaNsQM*analysis.json
```

When YouTube returns **IpBlocked**, use the caption JSON you already backfilled:

```bash
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --video-id zpaawfaNsQM \
  --jurisdiction-id municipality_0177256 \
  --state AL \
  --use-local-transcript
```

Single video:

```bash
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --video-id ajsME66iXbY \
  --jurisdiction-id municipality_0177256 \
  --state AL
```

### Speaker labels from `contacts.json` (after backfill)

**Heuristic** (no audio, uses names in caption text — good for Tuscaloosa committee meetings):

```bash
.venv/bin/python -m llm.gemini.enrich_transcript_diarization \
  --jurisdiction-id municipality_0177256 --state AL
```

**WhisperX on a GPU:** run it on the owner's Colab with
[`notebooks/colab_gpu_diarize.ipynb`](../../../../../notebooks/colab_gpu_diarize.ipynb) (`python -m llm.gpu.colab_diarize`).
It reads audio from the Databricks landing volume and writes `crawl/diarized/<run_date>/`. Steps, secrets and cost:
`web_docs/docs/deployment/colab-gpu-diarize.md` (#297). Each run needs the owner's yes (`AGENTS.md`, "GPU and paid compute").

**WhisperX on this machine** (`HF_TOKEN` + `requirements-transcript-diarize.txt`):

Install it into a venv of its own, `.venv-diarize`, never the main `.venv`: WhisperX 3.8 and the `llm` package's
`sentence-transformers` need incompatible `huggingface-hub` versions (#1742). Don't pin NumPy 1 anywhere: `pyarrow` 26
refuses to import beside it (#1632). The full recipe and what was checked: "WhisperX venv" in
`web_docs/docs/development/python-packaging.md`.

```bash
uv venv -p 3.11 .venv-diarize
uv pip install --python .venv-diarize/bin/python -r requirements-transcript-diarize.txt
uv pip install --python .venv-diarize/bin/python --no-deps -e packages/core-lib -e packages/llm
```

With WhisperX, run the commands below with `.venv-diarize/bin/python` instead of `.venv/bin/python`.

Tuscaloosa meeting Opus is usually already under:

`data/cache/youtube_audio/al/city_of_tuscaloosa_uc74dczs0b3mhdhuhp2zgrpa/`

Files are named `YYYY-MM-DD_<title>.opus` (not `video_id.opus`). The enrich script matches by **title** from the transcript JSON.

```bash
export HF_TOKEN=...

.venv/bin/python -m llm.gemini.enrich_transcript_diarization \
  --video-id zpaawfaNsQM --whisperx

# More meetings (only where a matching Opus exists on disk)
.venv/bin/python -m llm.gemini.enrich_transcript_diarization \
  --jurisdiction-id municipality_0177256 --whisperx --limit 5
```

If the folder is empty, run `download_tuscaloosa_city_meeting_audio.py --download-only`.

Updates each caption-cache JSON in place (`YYYY-MM-DD_<title>.json`, same basename as Opus).

Outputs: `data/cache/gemini_transcript_policy/<jurisdiction_id>/` with step subfolders (see `README.md` in that folder):

| Folder | Step |
|--------|------|
| `01_transcripts/` | YouTube captions (`YYYY-MM-DD_<title>.json`) |
| `02_analysis/` | Part 1 JSON |
| `03_reports/` | Part 2 Markdown |
| `04_runs/` | `.meta.json`, `.diagrams.md` |

### Mermaid validation (automated)

Part 2 **sanitizes** diagram fences on save and **parses** them with the same Mermaid 11 used by the docs site. Failures log to the console and write a sidecar `03_reports/<report>.mermaid-errors.json` (message + line number).

One-time: `cd website && npm install`

```bash
# All Tuscaloosa reports: repair sanitizer, then show syntax errors
.venv/bin/python -m llm.gemini.validate_mermaid_reports \
  --jurisdiction-id municipality_0177256 --repair --write-sidecars

# CI gate (exit 1 if any diagram fails)
.venv/bin/python -m llm.gemini.validate_mermaid_reports \
  --jurisdiction-id municipality_0177256 --strict

# Skip auto-check when generating reports
.venv/bin/python -m llm.gemini.meeting_transcript_policy \
  --part-2-only --jurisdiction-id municipality_0177256 --no-validate-mermaid
```

Interactive debugging: paste a fence into [mermaid.live](https://mermaid.live).

Mindmaps from Gemini are often a **flat list** (every node connects to the center). The sanitizer re-indents so labels like `Arguments For`, `Arguments Against`, `Stakeholders`, and `Proposal` become **parents** and the following lines nest underneath.

One basename per meeting (matches Opus audio). Reorganize a flat folder:

```bash
.venv/bin/python -m llm.gemini.migrate_policy_cache_layout \
  --jurisdiction-id municipality_0177256
```

### Expensive path (avoid for bulk)

**`browser_policy_analysis.py`** — headed Chrome on gemini.google.com, often **Gemini 3.1 Pro + YouTube video** in the UI. Different quota and much higher cost than API Flash-Lite on text.
