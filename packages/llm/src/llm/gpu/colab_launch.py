"""Run a long speaker-transcription batch on the owner's Colab from one sign-in (#5890).

A paid GPU run starts only on the owner's explicit yes for that run (``AGENTS.md``, "GPU and paid compute"). The owner
runs one command, opens the link it prints, approves and pastes the code back. Then it goes on in the background:

1. reads the compute-unit balance, starts one T4 session and installs ``--ref`` of this repository on it;
2. runs ``llm.gpu.colab_diarize`` there, and copies each result here as it finishes;
3. stops if the first meetings come back without speakers; after ``PILOT_ITEMS`` works out the whole cost from what they used, and stops when that passes ``--cap-cu``;
4. always ends the session, then reads the balance again.

It drives Google's ``google-colab-cli``, so it runs with that tool's Python, and imports nothing else from ``llm``:

    PYTHONPATH=packages/llm/src ~/.local/share/uv/tools/google-colab-cli/bin/python -m llm.gpu.colab_launch \\
        --items-file items.tsv --out data/cache/gpu_runs/stockbridge --cap-cu 18

``items.tsv``: one line per meeting, best first: ``url <tab> seconds <tab> platform <tab> meeting_uid``. A meeting whose
result is already in ``--out`` is left out, so the same command carries on a run that stopped. A file named ``STOP`` in
``--out`` ends the run.

The Google sign-in is kept in this process's memory only: never on disk, in a log or on the command line.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SESSION = "speakers"
REPO = "https://github.com/getcommunityone/open-navigator.git"
RESULTS = "/content/results"
VENV = "/content/speakers"
POLL_SECONDS = 180
PILOT_ITEMS = 2
MAX_POLL_FAILURES = 10              # half an hour out of reach
USD_PER_CU = 9.99 / 100             # Colab's pay-as-you-go price; same as llm.gpu.colab_io.COLAB_USD_PER_CU
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")


# ------------------------------------------------------------------------------------------------- plain helpers
def result_name(url: str) -> str:
    """The file ``colab_diarize`` writes for a link. A copy of ``diarize_common.output_name`` (a test holds them equal):
    the Colab tool's Python has none of this repository's packages."""
    base = re.sub(r"^https?://[^/]+/", "", url).split("?")[0]
    base = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", base)
    return re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("_") + ".diarized.json"


def read_items(text: str) -> dict[str, float]:
    """{link: seconds} in file order."""
    out: dict[str, float] = {}
    for line in text.splitlines():
        if line.strip():
            url, seconds = line.split("\t")[:2]
            if not re.match(r"^https?://[^\s,]+$", url):
                raise ValueError(f"not a link: {url!r}")
            out[url] = float(seconds)
    return out


def projected_cu(used: float, done_seconds: float, total_seconds: float, setup: float = 0.0) -> float | None:
    """What the whole batch will use at the speed so far (setting up is paid once); None before anything is done."""
    return None if done_seconds <= 0 else setup + (used - setup) * total_seconds / done_seconds


def reason_to_stop(used: float, done: int, done_seconds: float, total_seconds: float, cap: float,
                   setup: float = 0.0) -> str | None:
    """Why the run must stop now, or None."""
    if used >= cap:
        return f"used {used:.1f} units, the cap is {cap:g}"
    whole = projected_cu(used, done_seconds, total_seconds, setup)
    if done >= PILOT_ITEMS and whole is not None and whole > cap:
        return f"the whole run would use about {whole:.1f} units, the cap is {cap:g}"
    return None


def without_speakers(result: dict) -> bool:
    """True when the words came back but the speakers didn't: the run is paid for its speakers."""
    segments = result.get("segments") or []
    return bool(segments) and not any(s.get("speaker") for s in segments)


def setup_code(ref: str) -> str:
    if not _REF.match(ref):
        raise ValueError(f"not a git ref: {ref!r}")
    return f"""
import subprocess, sys
def sh(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode: raise RuntimeError(' '.join(a[:4]) + ' failed: ' + r.stderr[-600:])
sh('git', 'clone', '-q', '--depth', '1', '--branch', {ref!r}, {REPO!r}, '/content/open-navigator')
sys.path[:0] = ['/content/open-navigator/packages/core-lib/src', '/content/open-navigator/packages/llm/src']
from llm.gpu.diarize_common import WHISPERX_PACKAGES
# A clean environment: Colab's own torch, torchvision and transformers don't match the ones WhisperX pins.
sh(sys.executable, '-m', 'pip', 'install', '-q', 'uv')
sh('uv', 'venv', '-q', '--python', '3.12', {VENV!r})
sh('uv', 'pip', 'install', '-q', '--python', {VENV + '/bin/python'!r}, *WHISPERX_PACKAGES, 'python-dotenv')
import os; os.makedirs({RESULTS!r}, exist_ok=True)
print('ready')
"""


def start_code(urls: list[str], run_date: str, cu_per_hour: float) -> str:
    args = ["--items", ",".join(urls), "--limit", str(len(urls)), "--run-date", run_date, "--drive-root", RESULTS,
            "--prefetch"]
    if cu_per_hour > 0:
        args += ["--cu-per-hour", str(cu_per_hour)]
    return f"""
import os, subprocess
env = dict(os.environ, LLM_USAGE_LOG_DIR='/content/llm_usage',
           PYTHONPATH='/content/open-navigator/packages/core-lib/src:/content/open-navigator/packages/llm/src')
job = subprocess.Popen([{VENV + '/bin/python'!r}, '-m', 'llm.gpu.colab_diarize', *{args!r}], env=env,
                       stdout=open('/content/job.log', 'a'), stderr=subprocess.STDOUT, start_new_session=True)
print('started')
"""


def poll_code(run_date: str) -> str:
    return f"""
import json, os
folder = {f'{RESULTS}/diarized/{run_date}'!r}
names = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
tail = open('/content/job.log').read()[-1500:] if os.path.exists('/content/job.log') else ''
print('POLL' + json.dumps({{'names': [n for n in names if not n.endswith('.partial')],
                            'running': job.poll() is None, 'tail': tail}}))
"""


# ----------------------------------------------------------------------------------------------------- the Colab side
def _keep_sign_in_in_memory() -> None:
    import keyring
    from keyring.backend import KeyringBackend

    class MemoryKeyring(KeyringBackend):
        priority = 1  # type: ignore[assignment]

        def __init__(self) -> None:
            super().__init__()
            self.kept: dict[tuple[str, str], str] = {}

        def get_password(self, service: str, username: str) -> str | None:
            return self.kept.get((service, username))

        def set_password(self, service: str, username: str, password: str) -> None:
            self.kept[(service, username)] = password

        def delete_password(self, service: str, username: str) -> None:
            self.kept.pop((service, username), None)

    keyring.set_keyring(MemoryKeyring())


class Colab:
    """The few calls a run needs, on top of ``colab_cli``."""

    def __init__(self) -> None:
        from colab_cli.common import state

        self.state = state

    def usage(self) -> Any:
        return self.state.client.get_consumption_user_info()

    def new(self) -> None:
        from colab_cli.commands.session import new

        new(session=SESSION, tpu=None, gpu="T4", high_mem=False)

    def stop(self) -> None:
        from colab_cli.commands.session import stop

        stop(session=SESSION)

    def run(self, code: str, timeout: float) -> str:
        from colab_cli.runtime import ColabRuntime

        s = self.state.get_session(SESSION)

        def keep(field: str) -> Any:
            def on(value: str) -> None:
                setattr(s, field, value)
                self.state.store.add(s)
            return on

        runtime = ColabRuntime(s.url, s.token, kernel_id=s.kernel_id, session_id=s.session_id,
                               on_kernel_started=keep("kernel_id"), on_session_started=keep("session_id"))
        try:
            outputs = runtime.execute_code(code, timeout=timeout)
        finally:
            runtime.stop()
        for o in outputs:
            if o.get("output_type") == "error":
                raise RuntimeError(f"{o.get('ename')}: {str(o.get('evalue'))[:600]}")
        return "".join(o.get("text", "") for o in outputs if o.get("output_type") == "stream")

    def download(self, remote: str, local: Path) -> None:
        from colab_cli.contents import ContentsClient

        part = local.with_name(local.name + ".partial")
        ContentsClient(self.state.get_session(SESSION)).download(remote, str(part))
        part.replace(local)


def _detach(log: Path) -> None:
    """Go on in the background, so the owner can close the terminal."""
    if os.fork():
        os._exit(0)
    os.setsid()
    fd = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    null = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null, 0)
    os.dup2(fd, 1)
    os.dup2(fd, 2)


def say(text: str) -> None:
    print(f"{datetime.now().strftime('%H:%M:%S')} {text}", flush=True)


def supervise(colab: Any, items: dict[str, float], out: Path, *, ref: str, run_date: str, cap: float,
              balance_before: float, sleep: Any = time.sleep, clock: Any = time.monotonic) -> str:
    """Set the session up, run the batch and bring the results back; returns how it ended. The caller ends the session."""
    todo = [u for u in items if not (out / result_name(u)).exists()]
    if not todo:
        return "nothing left to do"
    began = clock()
    rate = colab.usage().consumption_rate_hourly

    def used_so_far() -> float:
        """The balance's own drop, or hours times the rate when the balance is slow to move."""
        return max(balance_before - colab.usage().paid_compute_units_balance, (clock() - began) / 3600 * rate)

    say("setting up the GPU machine (a few minutes)")
    if "ready" not in colab.run(setup_code(ref), 1200):
        return "stopped: the GPU machine did not finish setting up"
    colab.run(f"import os; os.environ['HF_TOKEN'] = {os.environ['HF_TOKEN']!r}", 60)
    colab.run(start_code(todo, run_date, rate), 60)
    say(f"started {len(todo)} meetings")
    setup = used_so_far()
    total = sum(items[u] for u in todo)
    by_name = {result_name(u): u for u in todo}
    usage_file = out / f"usage_{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}.jsonl"
    failures = 0
    while True:
        sleep(POLL_SECONDS)
        try:
            found = json.loads(colab.run(poll_code(run_date), 120).split("POLL", 1)[1])
            for name in found["names"]:
                if name in by_name and not (out / name).exists():
                    colab.download(f"{RESULTS}/diarized/{run_date}/{name}", out / name)
            if "usage.jsonl" in found["names"]:
                colab.download(f"{RESULTS}/diarized/{run_date}/usage.jsonl", usage_file)
            used = used_so_far()
            failures = 0
        except Exception as exc:  # noqa: BLE001 - a dropped connection must not end a paid run
            failures += 1
            say(f"could not reach the session ({failures}): {type(exc).__name__}")
            if failures >= MAX_POLL_FAILURES:
                return "stopped: the session could not be reached for half an hour"
            continue
        done = [u for n, u in by_name.items() if (out / n).exists()]
        done_seconds = sum(items[u] for u in done)
        whole = projected_cu(used, done_seconds, total, setup)
        status = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "done": len(done), "of": len(todo),
                  "hours_done": round(done_seconds / 3600, 1), "hours": round(total / 3600, 1),
                  "units_used": round(used, 2), "units_for_all": None if whole is None else round(whole, 1)}
        (out / "status.json").write_text(json.dumps(status))
        say(json.dumps(status))
        if not found["running"]:
            (out / "job_tail.log").write_text(found["tail"])
            return "finished" if len(done) == len(todo) else f"the job ended with {len(done)} of {len(todo)} done"
        if (out / "STOP").exists():
            return "stopped: STOP file"
        if len(done) <= PILOT_ITEMS:
            for u in done:
                result = json.loads((out / result_name(u)).read_text(encoding="utf-8"))
                if without_speakers(result):
                    return f"stopped: no speakers in the first results ({result.get('diarization_error')})"
        why = reason_to_stop(used, len(done), done_seconds, total, cap, setup)
        if why:
            return f"stopped: {why}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m llm.gpu.colab_launch", description=__doc__.split("\n")[0])
    p.add_argument("--items-file", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cap-cu", type=float, required=True, help="stop at this many compute units")
    p.add_argument("--ref", default="main", help="branch of this repository to install on the session")
    a = p.parse_args(argv)
    items = read_items(a.items_file.read_text())
    setup_code(a.ref)
    if not os.environ.get("HF_TOKEN"):
        print("HF_TOKEN is not set.", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    _keep_sign_in_in_memory()
    colab = Colab()
    before = colab.usage()            # asks the owner to sign in
    balance = before.paid_compute_units_balance
    print(f"\nSigned in. Compute units before: {balance:.2f}. {len(items)} meetings, "
          f"{sum(items.values()) / 3600:.0f} hours, cap {a.cap_cu:g} units (about {a.cap_cu * USD_PER_CU:.2f} dollars).")
    if balance < a.cap_cu:
        print("That balance is under the cap, so nothing was started.", file=sys.stderr)
        return 3
    print("Going on in the background. You can close this terminal.")
    _detach(a.out / "launch.log")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    ended = "stopped: error before the start"
    run_date = datetime.now(UTC).strftime("%Y-%m-%d")
    say(f"units before {balance:.2f}")
    try:
        colab.new()
        ended = supervise(colab, items, a.out, ref=a.ref, run_date=run_date, cap=a.cap_cu, balance_before=balance)
    except Exception as exc:  # noqa: BLE001 - said in the log; the session still ends below
        ended = f"stopped: {type(exc).__name__}: {str(exc)[:600]}".replace(os.environ["HF_TOKEN"], "***")
    finally:
        for wait in (0, 30, 120):
            time.sleep(wait)
            try:
                colab.stop()
                say("session ended")
                break
            except BaseException as exc:  # noqa: BLE001 - typer.Exit included: a session left on costs money
                say(f"could not end the session: {type(exc).__name__}. End it at https://colab.research.google.com")
    time.sleep(60)
    after = colab.usage().paid_compute_units_balance
    used = balance - after
    summary = {"ended": ended, "units_before": round(balance, 2), "units_after": round(after, 2),
               "units_used": round(used, 2), "usd_at_list_price": round(used * USD_PER_CU, 2)}
    (a.out / "summary.json").write_text(json.dumps(summary, indent=1))
    say(json.dumps(summary))
    return 0 if ended == "finished" else 1


if __name__ == "__main__":
    sys.exit(main())
