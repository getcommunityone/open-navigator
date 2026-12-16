"""Production deployment orchestrator.

Runs an ordered set of deployment steps (e.g. ``database`` → Neon prod,
``web`` → HuggingFace Spaces) as a single detached job. Each step is a child
subprocess; stdout/stderr stream to a per-step log file and the overall job
status (per-step state, exit codes, timestamps) is written to a JSON file the
``/api/deployments`` dashboard polls.

Design notes
------------
* **Stdlib only** — so it stays importable (``python -m hosting.deploy``)
  *and* runnable by file path (the API launches it that way to dodge the
  hosting-not-installed-in-the-API-venv gotcha).
* **Dry-run is orchestrator-level**: in ``--dry-run`` no child command runs at
  all — each step logs the command it *would* run and is marked completed. This
  is the safe default so the dashboard can be exercised without touching prod.
* **Sequential, fail-fast**: a failing step stops the job; the remaining steps
  are marked ``skipped`` and the job status becomes ``failed``.

Run::

    python -m hosting.deploy.run_deployment --job-id <id> --steps database,web [--dry-run] [--ref v1.0.0]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Step registry
# ---------------------------------------------------------------------------
# ``{python}`` is replaced with the running interpreter. Add a new deployment
# target by adding an entry here — the API and UI discover steps from
# :func:`available_steps`, so no other change needed.
#
# A prod deployment is, by design, just a DATA COPY: it mirrors the already-built
# local ``public`` serving objects (29 dbt views over gold + the serving tables)
# into the Neon **prod** ``public`` schema — it does NOT rebuild anything with
# dbt on Neon. The copy deliberately EXCLUDES the runtime/app-owned auth + user +
# feed tables that the live prod app owns (see hosting.neon.sync_public_to_neon
# RUNTIME_OWNED) so production user accounts are never overwritten.
#
# ``web`` (HuggingFace) is a SEPARATE concern, kept as an optional step in the
# panel (deselect it for a DB-only deploy). It is not part of the default
# pipeline below because it stands up the orphan-branch HF mirror, not the data.
#
# Steps belong to a ``group``: ``load`` (tab "2 Load": saved analysis files → bronze →
# dbt gold tables, all in the LOCAL warehouse) and ``deploy`` (tab "3 Deploy": publish the
# local serving objects to prod). The two groups never run in the same job (#796).
# ``{dbt}`` is replaced with the dbt executable (see :func:`dbt_bin`).
STEP_DEFS: Dict[str, Dict[str, Any]] = {
    "dbt-staging": {
        "group": "load",
        "label": "Prepare video names — dbt",
        "description": (
            "Build the staging view the next step reads for each video's jurisdiction name "
            "(staging.stg_youtube__event). One view; quick. Without it the promotion step fails."
        ),
        "target": "local-warehouse",
        # One view, no "+": promotion reads only this (#843). It is built here because nothing else in a
        # Load run builds it, and a recreated bronze table drops it.
        "argv": ["{dbt}", "run", "--project-dir", "dbt_project", "--select", "stg_youtube__event"],
    },
    "promote-events": {
        "group": "load",
        "label": "Promote events — videos → civic_event",
        "description": (
            "Give every analysed video an event row (bronze_event_youtube -> civic_event), so the next step can attach its analysis. Safe to repeat: it upserts."
        ),
        "target": "local-warehouse",
        # --local-warehouse: the same database the loader writes to, never production (#827).
        "argv": ["{python}", "-m", "ingestion.youtube.promote_to_c1_event", "--local-warehouse",
                 "--result-json", "{result}"],
    },
    "load-analysis": {
        "group": "load",
        "label": "Load analyses — files → bronze",
        "description": (
            "Read the saved analysis files (data/cache/gemini_transcript_policy) and load them into "
            "bronze.bronze_events_analysis_ai. Reads files only; never moves or deletes one."
        ),
        "target": "local-warehouse",
        "argv": ["{python}", "-m", "llm.enrichment.load_analysis_cache_to_bronze", "--result-json", "{result}"],
    },
    "dbt-gold": {
        "group": "load",
        "label": "Rebuild gold — dbt",
        "description": (
            "dbt run for the analysis models and everything downstream (decisions, meetings, topics, "
            "places), then refresh the public serving views."
        ),
        "target": "local-warehouse",
        "argv": [
            "{dbt}", "run", "--project-dir", "dbt_project",
            # The first two selectors are the marts to rebuild. The rest are every other bronze_*_from_ai
            # model that reads the analysis table (#836): they read the analyses the step before just
            # loaded, and the marts above read them. event_meeting needs bronze_meetings_from_ai (and
            # event_decision drops a decision whose meeting row is missing), event_topic needs
            # bronze_topics_from_ai, public_comment needs bronze_public_participation_from_ai, and so on.
            # Left out, the marts were built from stale bronze tables, or failed when one lacked a new
            # column. They are selected WITHOUT "+" on purpose: the descendants of the persons, places and
            # organizations models include the whole MDM clustering (about 50 more models), which a load
            # must not rebuild. A test keeps this list equal to the files on disk.
            "--select", "int_preferred_event_analysis+", "bronze_decisions_from_ai+",
            "bronze_meetings_from_ai", "bronze_topics_from_ai", "bronze_places_from_ai",
            "bronze_persons_from_ai", "bronze_bills_from_ai", "bronze_financial_items_from_ai",
            "bronze_public_participation_from_ai", "bronze_organizations_from_ai", "bronze_causes_from_ai",
            "bronze_uncontested_items_from_ai",
        ],
    },
    "assign-questions": {
        "group": "load",
        "label": "Assign to policy questions — embeddings",
        "description": (
            "Embed new decisions locally and attach each to the nearest stored policy question "
            "(no LLM calls; below-threshold decisions stay unassigned for the next full re-cluster)."
        ),
        "target": "local-warehouse",
        # --local-warehouse: same local database as promotion and the loader, never production (#885).
        "argv": [
            "{python}", "-m", "llm.policy_questions.assign_instances",
            "--embed", "--local-warehouse", "--result-json", "{result}",
        ],
    },
    "dbt-questions": {
        "group": "load",
        "label": "Rebuild question marts — dbt",
        "description": (
            "dbt run for stg_question_instance and its downstream question marts (question_instance, "
            "policy_question rollups, browse counts), then refresh the public serving views."
        ),
        "target": "local-warehouse",
        "argv": ["{dbt}", "run", "--project-dir", "dbt_project", "--select", "stg_question_instance+"],
    },
    "database": {
        "group": "deploy",
        "label": "Database — serving copy (Neon prod)",
        "description": "Copy local public serving objects → Neon prod public (excludes runtime/auth tables).",
        "target": "neon-prod",
        "argv": ["{python}", "-m", "hosting.neon.sync_public_to_neon", "--target", "prod"],
    },
    "web": {
        "group": "deploy",
        "label": "Web (HuggingFace)",
        "description": "Build & deploy the web app + docs to HuggingFace Spaces.",
        "target": "huggingface",
        "argv": ["bash", "packages/hosting/scripts/huggingface/deploy-huggingface.sh", "--skip-test"],
    },
}
# Default pipeline per group. For ``deploy`` it is the database serving copy only; ``web`` is
# selectable in the panel but not run by default (it's a separate, flakier concern).
DEFAULT_STEPS_BY_GROUP: Dict[str, List[str]] = {
    "load": [
        "dbt-staging",
        "promote-events",
        "load-analysis",
        "dbt-gold",
        "assign-questions",
        "dbt-questions",
    ],
    "deploy": ["database"],
}
DEFAULT_STEPS: List[str] = DEFAULT_STEPS_BY_GROUP["deploy"]  # back-compat


def step_group(key: str) -> str:
    return str(STEP_DEFS[key].get("group", "deploy"))


def job_group(steps: List[str]) -> str:
    """``load`` when every step is a load step, else ``deploy``."""
    return "load" if steps and all(step_group(k) == "load" for k in steps) else "deploy"


def available_steps() -> List[Dict[str, str]]:
    """Step metadata for the API/UI (no argv — that's an orchestrator detail)."""
    return [
        {
            "key": key,
            "label": str(defn["label"]),
            "description": str(defn["description"]),
            "target": str(defn["target"]),
            "group": str(defn.get("group", "deploy")),
        }
        for key, defn in STEP_DEFS.items()
    ]


def _repo_root() -> Path:
    # packages/hosting/src/hosting/deploy/run_deployment.py -> repo root
    return Path(__file__).resolve().parents[5]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Job state file
# ---------------------------------------------------------------------------
class DeploymentJob:
    """In-memory job state mirrored to ``<status_dir>/<job_id>.json``."""

    def __init__(
        self,
        *,
        job_id: str,
        steps: List[str],
        dry_run: bool,
        status_dir: Path,
        log_dir: Path,
        ref: Optional[str] = None,
    ) -> None:
        self.job_id = job_id
        self.ref = ref
        self.dry_run = dry_run
        self.status_dir = status_dir
        self.log_dir = log_dir
        self.status_path = status_dir / f"{job_id}.json"
        self.started_at = _now_iso()
        self.finished_at: Optional[str] = None
        self.status = "running"
        self.steps: List[Dict[str, Any]] = []
        for key in steps:
            defn = STEP_DEFS[key]
            self.steps.append(
                {
                    "key": key,
                    "label": defn["label"],
                    "description": defn["description"],
                    "target": defn["target"],
                    "status": "pending",
                    "started_at": None,
                    "finished_at": None,
                    "exit_code": None,
                    "note": None,
                    "log": str((log_dir / f"{job_id}_{key}.log").relative_to(_repo_root())),
                    "cmd": "",
                    # Counts for the Load tab (#823): filled when the step leaves a result file.
                    "counts": None,
                    "result": None,
                }
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "job_type": "deployment",
            "group": job_group([st["key"] for st in self.steps]),
            "label": (
                "Load analysis → gold" if job_group([st["key"] for st in self.steps]) == "load"
                else "Prod deployment"
            ) + (" (dry run)" if self.dry_run else ""),
            "dry_run": self.dry_run,
            # The release tag the web step deploys (#3594); null deploys main.
            "ref": self.ref,
            "pid": os.getpid(),
            "status": self.status,
            "started_at": self.started_at,
            "updated_at": _now_iso(),
            "finished_at": self.finished_at,
            "steps": self.steps,
        }

    def flush(self) -> None:
        """Atomically write the status JSON (tmp + rename) so readers never see
        a half-written file."""
        self.status_dir.mkdir(parents=True, exist_ok=True)
        data = json.dumps(self.to_dict(), indent=2)
        fd, tmp = tempfile.mkstemp(dir=str(self.status_dir), suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as fh:
                fh.write(data)
            os.replace(tmp, self.status_path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise


# Human-readable hints keyed by a step's exit code, surfaced in the panel so the
# operator sees the *cause* without opening the raw step log. Exit 3 is the
# convention used by network-dependent steps (e.g. hosting.neon.sync_public_to_neon)
# for a DNS / name-resolution failure — almost always a VPN/split-DNS blip on WSL2.
_EXIT_NOTES: Dict[int, str] = {
    3: (
        "Network/DNS failure — couldn't resolve the Neon host. This is usually a "
        "VPN or split-DNS issue (common on WSL2), not a Neon outage. Disconnect/"
        "reconnect the VPN and retry; already-copied objects persist."
    ),
}


def dbt_bin() -> str:
    """The dbt executable. dbt lives in its own environment (its pins conflict with the main
    one), so look there first: ``DBT_BIN``, ``dbt_project/.venv_dbt``, ``.venv-dbt``, then PATH."""
    explicit = os.environ.get("DBT_BIN", "").strip()
    if explicit:
        return explicit
    root = _repo_root()
    for cand in (
        root / "dbt_project" / ".venv_dbt" / "bin" / "dbt",
        root / ".venv-dbt" / "bin" / "dbt",
        root / "dbt_project" / ".dbtenv" / "bin" / "dbt",
    ):
        if cand.is_file():
            return str(cand)
    return "dbt"


def result_path_for(status_dir: Path, job_id: str, key: str) -> Path:
    """Where a step's counts and per-item results are written (next to its log)."""
    return status_dir / f"{job_id}_{key}.result.json"


def _step_argv(key: str, result_path: Optional[Path] = None, ref: Optional[str] = None) -> List[str]:
    """The step's command. ``{result}`` becomes ``result_path``; without one the flag is left out.

    ``ref`` (a release tag such as ``v1.0.0``) goes to the web step as ``--ref``, so the Space is built from that tag
    and carries its version (#3594); other steps ignore it."""
    raw = list(STEP_DEFS[key]["argv"])
    if result_path is None and "{result}" in raw:
        at = raw.index("{result}")
        del raw[at - 1 : at + 1]
    out: List[str] = []
    for tok in raw:
        if tok == "{result}":
            out.append(str(result_path))
        elif tok == "{python}":
            out.append(sys.executable)
        elif tok == "{dbt}":
            # One build at a time (#3751). The guard finds dbt through DBT_BIN, set in the step's environment.
            out += [sys.executable, "-m", "hosting.dbt_guard", "--"]
        else:
            out.append(tok)
    if ref and key == "web":
        out += ["--ref", ref]
    return out


def summarize_load_counts(counts: Dict[str, Any]) -> Dict[str, int]:
    """The loader's many counters as the four numbers a step row shows."""
    def n(key: str) -> int:
        try:
            return int(counts.get(key) or 0)
        except (TypeError, ValueError):
            return 0

    skipped = sum(n(k) for k in counts if k.startswith("skipped_") and k != "skipped_other_tier")
    # Files of the tier this run was not asked for were never candidates, so they are not "read".
    read = max(0, n("discovered") - n("skipped_other_tier"))
    return {"read": read, "loaded": n("loaded"), "skipped": skipped, "errors": n("errors")}


def dbt_result_from_run_results(run_results: Path, started_epoch: float) -> Optional[Dict[str, Any]]:
    """Per-model outcome of the dbt step, from dbt's own ``run_results.json``.

    ``None`` when the file is missing, unreadable, or older than this step (left by another dbt run):
    stale numbers are worse than no numbers."""
    try:
        if run_results.stat().st_mtime < started_epoch - 1:
            return None
        data = json.loads(run_results.read_text())
    except (OSError, ValueError):
        return None
    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, list):
        return None
    counts = {"models": 0, "success": 0, "error": 0, "skipped": 0}
    items: List[Dict[str, Any]] = []
    for r in results:
        if not isinstance(r, dict):
            continue
        status = str(r.get("status") or "").lower()
        counts["models"] += 1
        if status in ("success", "pass"):
            counts["success"] += 1
            continue
        outcome = "skipped" if status == "skipped" else "error"
        counts[outcome] += 1
        message = r.get("message")
        items.append({
            "file": str(r.get("unique_id") or ""),
            "video_id": None,
            "tier": None,
            "outcome": outcome,
            "reason": status or "unknown",
            "detail": str(message)[:1000] if message else None,
        })
    return {"schema": 1, "kind": "dbt", "dry_run": False, "generated_at": _now_iso(), "counts": counts, "items": items}


def collect_step_result(key: str, result_path: Path, root: Path, started_epoch: float) -> Optional[Dict[str, int]]:
    """Counts for a finished step, or ``None`` when it left nothing to count. Never raises."""
    try:
        if key.startswith("dbt-"):
            result = dbt_result_from_run_results(root / "dbt_project" / "target" / "run_results.json", started_epoch)
            if result is None:
                return None
            result_path.write_text(json.dumps(result))
            return dict(result["counts"])
        if not result_path.is_file():
            return None
        data = json.loads(result_path.read_text())
        counts = data.get("counts") if isinstance(data, dict) else None
        if not isinstance(counts, dict):
            return None
        if key == "load-analysis":
            return summarize_load_counts(counts)
        # Other steps (promotion) already write the few numbers their row shows.
        return {str(k): int(v) for k, v in counts.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    except (OSError, ValueError, TypeError):
        return None


def _child_env() -> Dict[str, str]:
    """Child env with ``packages/hosting/src`` on PYTHONPATH so ``-m hosting.*``
    step commands resolve even when hosting isn't installed in this venv."""
    env = dict(os.environ)
    srcs = [
        str(_repo_root() / "packages" / "hosting" / "src"),
        str(_repo_root() / "packages" / "llm" / "src"),
        str(_repo_root() / "packages" / "ingestion" / "src"),
        str(_repo_root() / "packages" / "core-lib" / "src"),
    ]
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = os.pathsep.join(srcs + ([existing] if existing else []))
    profiles_dir = dbt_profiles_dir(env)
    if profiles_dir:
        env["DBT_PROFILES_DIR"] = profiles_dir
    env["DBT_BIN"] = dbt_bin()  # hosting.dbt_guard runs this dbt (#3751)
    return env


def dbt_profiles_dir(env: Optional[Dict[str, str]] = None) -> Optional[str]:
    """The dbt profiles directory the dbt steps should use (#875).

    An explicit ``DBT_PROFILES_DIR`` is kept. Otherwise the project's own ``dbt_project/profiles.yml``
    is used when it exists, as ``scripts/dbt.sh`` does, so a Load run and a run by hand hit the same
    database. dbt is started from the repository root, where it would not look in ``dbt_project``
    by itself and would fall back to ``~/.dbt``. ``None`` leaves dbt to its own search.
    """
    env = os.environ if env is None else env
    explicit = (env.get("DBT_PROFILES_DIR") or "").strip()
    if explicit:
        return explicit
    project = _repo_root() / "dbt_project"
    if (project / "profiles.yml").is_file():
        return str(project)
    return None


class _Orchestrator:
    def __init__(self, job: DeploymentJob) -> None:
        self.job = job
        self._current: Optional[subprocess.Popen] = None
        self._cancelled = False

    def _on_signal(self, signum, _frame) -> None:  # noqa: ANN001
        self._cancelled = True
        if self._current and self._current.poll() is None:
            try:
                self._current.terminate()
            except Exception:
                pass

    def run(self) -> int:
        signal.signal(signal.SIGTERM, self._on_signal)
        signal.signal(signal.SIGINT, self._on_signal)
        root = _repo_root()
        self.job.flush()
        failed = False

        for step in self.job.steps:
            if self._cancelled:
                step["status"] = "skipped"
                continue
            if failed:
                step["status"] = "skipped"
                self.job.flush()
                continue

            result_path = result_path_for((root / step["log"]).parent, self.job.job_id, step["key"])
            argv = _step_argv(step["key"], result_path, self.job.ref)
            started_epoch = time.time()
            step["cmd"] = " ".join(argv)
            step["status"] = "running"
            step["started_at"] = _now_iso()
            self.job.flush()

            log_path = root / step["log"]
            log_path.parent.mkdir(parents=True, exist_ok=True)

            if self.job.dry_run:
                with open(log_path, "w") as fh:
                    fh.write(f"[{_now_iso()}] [dry-run] would run: {step['cmd']}\n")
                    fh.write("[dry-run] no command executed.\n")
                step["exit_code"] = 0
                step["status"] = "completed"
                step["finished_at"] = _now_iso()
                self.job.flush()
                continue

            try:
                with open(log_path, "w") as logf:
                    logf.write(f"[{_now_iso()}] $ {step['cmd']}\n")
                    if step["key"].startswith("dbt-"):
                        # Which database a dbt step writes to depends on this, so say it in the log (#875).
                        logf.write(f"[{_now_iso()}] dbt profiles directory: {dbt_profiles_dir() or 'dbt default (~/.dbt)'}\n")
                    logf.flush()
                    self._current = subprocess.Popen(
                        argv,
                        cwd=str(root),
                        env=_child_env(),
                        stdout=logf,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                    )
                    rc = self._current.wait()
                self._current = None
            except Exception as exc:  # launch itself failed
                with open(log_path, "a") as fh:
                    fh.write(f"\n[{_now_iso()}] launch failed: {exc}\n")
                rc = 127

            step["exit_code"] = rc
            # Counts are recorded whatever the exit code: a failed step is when they matter most.
            step["counts"] = collect_step_result(step["key"], result_path, root, started_epoch)
            if step["counts"] is not None:
                try:
                    step["result"] = str(result_path.relative_to(root))
                except ValueError:  # a status dir outside the repo (tests, custom --status-dir)
                    step["result"] = str(result_path)
            if self._cancelled:
                step["status"] = "cancelled"
                step["finished_at"] = _now_iso()
                self.job.flush()
                self._remember_step(step, argv, started_epoch, root)
                break
            if rc == 0:
                step["status"] = "completed"
            else:
                step["status"] = "failed"
                step["note"] = _EXIT_NOTES.get(rc)
                failed = True
            step["finished_at"] = _now_iso()
            self.job.flush()
            self._remember_step(step, argv, started_epoch, root)

        if self._cancelled:
            self.job.status = "cancelled"
        elif failed:
            self.job.status = "failed"
        else:
            self.job.status = "completed"
        self.job.finished_at = _now_iso()
        self.job.flush()
        self._remember_job()
        return 0 if self.job.status == "completed" else 1

    def _remember_step(self, step: Dict[str, Any], argv: List[str], started_epoch: float, root: Path) -> None:
        """Write the parent row for this step, and the dbt subtype when it is a dbt step.

        A failure to record is logged inside ``try_record_orchestrator_step`` and
        does not change the step's status. Dry runs are not runs.
        """
        if self.job.dry_run:
            return
        try:
            from core_lib.batch_job_run import load_run_results, try_record_orchestrator_step

            results = None
            if str(step.get("key") or "").startswith("dbt-"):
                results = load_run_results(
                    root / "dbt_project" / "target" / "run_results.json",
                    started_epoch,
                )
            try_record_orchestrator_step(
                job_id=self.job.job_id,
                group=job_group([s["key"] for s in self.job.steps]),
                step_key=str(step.get("key") or ""),
                command=step.get("cmd"),
                status=str(step.get("status") or "unknown"),
                started_at=step.get("started_at"),
                finished_at=step.get("finished_at"),
                exit_code=step.get("exit_code"),
                argv=argv,
                run_results=results,
            )
        except Exception:
            return

    def _remember_job(self) -> None:
        """One parent row for the Load or Deploy job. Dry runs are not runs."""
        if self.job.dry_run:
            return
        try:
            from core_lib.batch_job_run import try_record_orchestrator_job

            try_record_orchestrator_job(
                job_id=self.job.job_id,
                group=job_group([s["key"] for s in self.job.steps]),
                command=" ".join(sys.argv),
                status=self.job.status,
                started_at=self.job.started_at,
                finished_at=self.job.finished_at,
                exit_code=0 if self.job.status == "completed" else 1,
            )
        except Exception:
            return


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run a production deployment job.")
    parser.add_argument("--job-id", required=True, help="Unique job id (used for status/log filenames).")
    parser.add_argument(
        "--steps",
        default=",".join(DEFAULT_STEPS),
        help=f"Comma-separated ordered steps. Known: {','.join(STEP_DEFS)}",
    )
    parser.add_argument("--dry-run", action="store_true", help="Log commands without executing them.")
    parser.add_argument(
        "--status-dir",
        default=str(_repo_root() / "data" / "cache" / "batch_jobs" / "deployments"),
        help="Directory for the job status JSON + per-step logs.",
    )
    parser.add_argument(
        "--ref",
        help="Release tag (v1.0.0, v1.0.0-rc.1) the web step deploys in place of main (#3594). Rollback: the previous tag.",
    )
    args = parser.parse_args(argv)
    if args.ref and not re.match(r"^v\d+\.\d+\.\d+(-rc\.\d+)?$", args.ref):
        parser.error(f"--ref {args.ref!r} is not a release tag (vMAJOR.MINOR.PATCH or vMAJOR.MINOR.PATCH-rc.N)")

    steps = [s.strip() for s in args.steps.split(",") if s.strip()]
    unknown = [s for s in steps if s not in STEP_DEFS]
    if unknown:
        parser.error(f"unknown step(s): {unknown}; known: {list(STEP_DEFS)}")
    if not steps:
        parser.error("no steps given")
    if len({step_group(s) for s in steps}) > 1:
        parser.error("load steps and deploy steps cannot run in the same job")

    status_dir = Path(args.status_dir)
    job = DeploymentJob(
        job_id=args.job_id,
        steps=steps,
        dry_run=args.dry_run,
        status_dir=status_dir,
        log_dir=status_dir,
        ref=args.ref,
    )
    return _Orchestrator(job).run()


if __name__ == "__main__":
    raise SystemExit(main())
