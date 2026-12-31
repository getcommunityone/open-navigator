"""Send YouTube requests through the VPN, or over the home line while the VPN is down (#488, #5807).

The VPN comes first: YouTube bans IPs that fetch captions in bulk. When the tunnel has been
down for ``YOUTUBE_HOME_AFTER_SECONDS``, :func:`require_vpn` lets YouTube use the home line
(owner, 2026-12-30), and goes back to the VPN as soon as it is up and passes its check. This
is for a VPN that is *down* only. A refusal by YouTube is never retried on the other line:
callers report it with :func:`note_youtube_refusal`, and one that happens on the home line
stops all YouTube requests from home for ``YOUTUBE_HOME_PAUSE_HOURS``, in every process.

Surfshark runs on the Windows host as a full-tunnel VPN; WSL sees it as an extra interface carrying the split-default
routes ``0.0.0.0/1`` and ``128.0.0.0/1``. When Surfshark disconnects, those routes
go away and traffic silently leaves through the home connection.

:func:`require_vpn` passes on the VPN only when

1. ``/proc/net/route`` has a ``0.0.0.0/1`` route on a tunnel interface (parsed the
   same way as :func:`scrapers.discovery.scrape_http.parse_direct_interface`), and
2. the public IP seen on the default route differs from the public IP seen from a
   socket bound (``SO_BINDTODEVICE``) to the home interface.

Anything else, including an IP lookup that fails after retries, raises
:class:`VpnRequiredError`, except the home line above: the check fails closed. The route table is read on
every call (it's a local file); the two IP lookups run at most every
``recheck_seconds`` while the check keeps passing.

Entry points that stop for the VPN exit with :data:`VPN_EXIT_CODE` (5); wrap a CLI
``main`` with :func:`exit_if_vpn_off` to get that. Long batch shells
(``youtube_run_priority_states_last_n.sh``) wait and retry on exit 5 (#644)
instead of ending the crawl.

Environment:
  YOUTUBE_REQUIRE_VPN — ``1`` (default). ``0`` turns the check off and logs a
    warning on every run; YouTube is then reached on whatever route is up.
  YOUTUBE_HOME_FALLBACK — ``1`` (default) allows the home line while the VPN is down; ``0`` stops instead.
  YOUTUBE_HOME_AFTER_SECONDS — how long the tunnel must be down first (default ``90``).
  YOUTUBE_HOME_PAUSE_HOURS — how long the home line rests after YouTube refuses it (default ``12``).
  YOUTUBE_HOME_PAUSE_FILE — where that rest is kept, shared by every process.
  VPN_IP_LOOKUP_ATTEMPTS — how many times to try each public-IP echo before
    treating the lookup as failed (default ``3``). Softens one-shot ifconfig
    blips that used to abort overnight crawls (#644).
  VPN_IP_LOOKUP_DELAY_SECONDS — sleep between lookup attempts (default ``2``).
  VPN_FLAP_GRACE_SECONDS — how long :func:`require_vpn` keeps re-checking a failed
    verdict before it raises (default ``90``; ``0`` raises on the first failure).
    Under WSL mirrored networking the home default route (or the tunnel route)
    drops out of the route table for a few seconds now and then while Surfshark
    is still up; failing on that one read ended multi-hour discover crawls with
    exit 5 (#1569). No YouTube request is made while it waits: the check stays
    fail-closed, it just doesn't give up on a blip.
  VPN_FLAP_POLL_SECONDS — sleep between those re-checks (default ``15``).
  VPN_WAIT_POLL_SECONDS — sleep between polls in :func:`wait_until_vpn_up`
    (default ``30``), matching ``youtube_run_priority_states_last_n.sh`` (#700).
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import ipaddress
import math
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional, TypeVar
from urllib.parse import urlsplit

from loguru import logger

VPN_EXIT_CODE = 5
DEFAULT_RECHECK_SECONDS = 120.0
DEFAULT_IP_LOOKUP_ATTEMPTS = 3
DEFAULT_IP_LOOKUP_DELAY_SECONDS = 2.0
DEFAULT_FLAP_GRACE_SECONDS = 90.0
DEFAULT_FLAP_POLL_SECONDS = 15.0
DEFAULT_WAIT_POLL_SECONDS = 30.0
DEFAULT_HOME_AFTER_SECONDS = 90.0
DEFAULT_HOME_PAUSE_HOURS = 12.0
HOME_PAUSE_FILE = Path.home() / ".local/state/open-navigator/youtube_home_refused"
ROUTE_TABLE = Path("/proc/net/route")
OFF_MESSAGE = "Surfshark is off: connect it, then re-run"

# Hosts that are YouTube for the purpose of this guard (suffix match).
YOUTUBE_HOST_SUFFIXES = (
    "youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
    "ytimg.com",
    "googlevideo.com",
)

F = TypeVar("F", bound=Callable[..., Any])


class VpnRequiredError(RuntimeError):
    """Raised when YouTube would be contacted without the VPN tunnel."""


@dataclass(frozen=True)
class RouteInfo:
    """Interfaces found in the kernel route table."""

    tunnel_interface: Optional[str]
    home_interface: Optional[str]


def is_youtube_url(url: str) -> bool:
    """True when ``url``'s host is a YouTube host (youtube.com, youtu.be, ytimg, googlevideo)."""
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    return any(host == s or host.endswith("." + s) for s in YOUTUBE_HOST_SUFFIXES)


def parse_routes(route_table: str) -> RouteInfo:
    """Tunnel and home interfaces from ``/proc/net/route`` text.

    The tunnel is the interface carrying ``0.0.0.0/1``. The home interface is the
    lowest-metric ``0.0.0.0/0`` default route with a gateway that isn't the tunnel;
    with a tunnel up this equals ``scrape_http.parse_direct_interface``.
    """
    tunnel: Optional[str] = None
    defaults: list[tuple[int, str]] = []
    for line in route_table.splitlines()[1:]:
        cols = line.split()
        if len(cols) < 8:
            continue
        iface, dest, gateway, metric, mask = cols[0], cols[1], cols[2], cols[6], cols[7]
        if dest == "00000000" and mask == "00000080":  # 0.0.0.0/1 (little-endian hex)
            tunnel = tunnel or iface
        elif dest == "00000000" and mask == "00000000" and gateway != "00000000":
            try:
                defaults.append((int(metric), iface))
            except ValueError:
                continue
    home = next((iface for _m, iface in sorted(defaults) if iface != tunnel), None)
    return RouteInfo(tunnel_interface=tunnel, home_interface=home)


def read_routes(path: Path = ROUTE_TABLE) -> RouteInfo:
    """Parse the live route table; no table means no tunnel (fail closed)."""
    try:
        return parse_routes(path.read_text())
    except OSError:
        return RouteInfo(tunnel_interface=None, home_interface=None)


def mask_ip(ip: Optional[str]) -> str:
    """``136.239.12.34`` -> ``136.239.x.x`` (IPv6: first two groups) for logs."""
    if not ip:
        return "unknown"
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return "invalid"
    if addr.version == 4:
        a, b, *_ = ip.split(".")
        return f"{a}.{b}.x.x"
    groups = addr.exploded.split(":")
    return f"{groups[0]}:{groups[1]}:x:x:x:x:x:x"


def _ip_lookup_attempts() -> int:
    raw = (os.getenv("VPN_IP_LOOKUP_ATTEMPTS") or str(DEFAULT_IP_LOOKUP_ATTEMPTS)).strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return DEFAULT_IP_LOOKUP_ATTEMPTS


def _ip_lookup_delay_seconds() -> float:
    raw = (
        os.getenv("VPN_IP_LOOKUP_DELAY_SECONDS") or str(DEFAULT_IP_LOOKUP_DELAY_SECONDS)
    ).strip()
    try:
        return max(0.0, float(raw))
    except ValueError:
        return DEFAULT_IP_LOOKUP_DELAY_SECONDS


def _env_seconds(name: str, default: float) -> float:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return default
    try:
        val = float(raw)
        return max(0.0, val) if math.isfinite(val) else default
    except ValueError:
        return default


def _flap_grace_seconds() -> float:
    return _env_seconds("VPN_FLAP_GRACE_SECONDS", DEFAULT_FLAP_GRACE_SECONDS)


def _flap_poll_seconds() -> float:
    return max(1.0, _env_seconds("VPN_FLAP_POLL_SECONDS", DEFAULT_FLAP_POLL_SECONDS))


def _wait_poll_seconds() -> float:
    return max(1.0, _env_seconds("VPN_WAIT_POLL_SECONDS", DEFAULT_WAIT_POLL_SECONDS))


def _valid_ip(text: str) -> Optional[str]:
    try:
        return str(ipaddress.ip_address(text.strip()))
    except ValueError:
        return None


def _with_ip_lookup_retries(
    label: str, once: Callable[[], Optional[str]]
) -> Optional[str]:
    """Run ``once`` up to ``VPN_IP_LOOKUP_ATTEMPTS`` times; return the first IP."""
    attempts = _ip_lookup_attempts()
    delay = _ip_lookup_delay_seconds()
    for i in range(attempts):
        try:
            ip = once()
        except Exception as exc:  # noqa: BLE001 - any failure means retry / unknown
            logger.debug("vpn_guard: {} lookup failed ({}/{}): {!r}", label, i + 1, attempts, exc)
            ip = None
        if ip:
            if i > 0:
                logger.info("vpn_guard: {} lookup succeeded on attempt {}", label, i + 1)
            return ip
        if i + 1 < attempts and delay > 0:
            time.sleep(delay)
    return None


def default_route_public_ip(timeout: float = 10.0) -> Optional[str]:
    """Public IP over the default route (the VPN when it's up)."""
    from scrapers.youtube.vpn_refresh import public_ip

    def once() -> Optional[str]:
        ip = public_ip(timeout=timeout)
        return _valid_ip(ip) if ip else None

    return _with_ip_lookup_retries("default-route public IP", once)


async def _bound_public_ip(iface: str, timeout: float) -> Optional[str]:
    import httpx

    from scrapers.discovery.scrape_http import interface_bound_transport
    from scrapers.youtube.vpn_refresh import ip_echo_urls, note_ip_echo_answered

    async with httpx.AsyncClient(
        transport=interface_bound_transport(iface), timeout=timeout, trust_env=False
    ) as client:
        for url in ip_echo_urls():
            try:
                resp = await client.get(url)
            except httpx.HTTPError:
                continue
            if resp.status_code == 200:
                ip = _valid_ip(resp.text)
                if ip:
                    note_ip_echo_answered(url)
                    return ip
    return None


def home_public_ip(iface: str, timeout: float = 10.0) -> Optional[str]:
    """Public IP seen from a socket bound to ``iface`` (the home connection).

    Runs scrape_http's interface-bound transport on a private event loop in a worker
    thread, so it works whether or not the caller is inside an event loop. Retries
    transient echo failures (#644).
    """

    def once() -> Optional[str]:
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, _bound_public_ip(iface, timeout)).result()

    return _with_ip_lookup_retries(f"home IP on {iface}", once)


def vpn_status(*, routes: Optional[RouteInfo] = None) -> dict[str, Any]:
    """Tunnel interface, home interface, public IP and home IP, plus a verdict.

    Keys: ``tunnel_interface``, ``home_interface``, ``public_ip``, ``home_ip``,
    ``vpn_up`` (bool) and ``reason`` (why it's down, ``""`` when up). Contains no
    credentials; mask the IPs with :func:`mask_ip` before writing them anywhere shared.
    """
    routes = routes if routes is not None else read_routes()
    public = default_route_public_ip()
    home = home_public_ip(routes.home_interface) if routes.home_interface else None
    if not routes.tunnel_interface:
        reason = "no VPN tunnel route (0.0.0.0/1) in the route table"
    elif not routes.home_interface:
        reason = "no home default route found to compare against"
    elif not public:
        reason = "public IP lookup on the default route failed"
    elif not home:
        reason = f"public IP lookup bound to the home interface {routes.home_interface} failed"
    elif public == home:
        reason = "default-route public IP equals the home IP: traffic is not leaving through the VPN"
    else:
        reason = ""
    return {
        "tunnel_interface": routes.tunnel_interface,
        "home_interface": routes.home_interface,
        "public_ip": public,
        "home_ip": home,
        "vpn_up": not reason,
        "reason": reason,
    }


def vpn_required() -> bool:
    """False only for an explicit ``YOUTUBE_REQUIRE_VPN=0`` (or false/no/off)."""
    v = (os.getenv("YOUTUBE_REQUIRE_VPN") or "1").strip().lower()
    return v not in ("0", "false", "no", "off")


_lock = threading.Lock()
_last_pass: Optional[float] = None
_last_routes: Optional[RouteInfo] = None
_opt_out_warned = False
_down_since: Optional[float] = None
_on_home = False
_clock: Callable[[], float] = time.monotonic
_sleep: Callable[[float], None] = time.sleep
_wait_loop_state = threading.local()


def reset_cache() -> None:
    """Forget the last passing check and the opt-out warning (tests, new runs)."""
    global _last_pass, _last_routes, _opt_out_warned, _down_since, _on_home
    with _lock:
        _last_pass = None
        _last_routes = None
        _opt_out_warned = False
        _down_since = None
        _on_home = False


def _home_pause_file() -> Path:
    return Path(os.getenv("YOUTUBE_HOME_PAUSE_FILE") or HOME_PAUSE_FILE)


def _home_paused() -> bool:
    """True while the home line rests after a refusal. An unreadable date counts as a refusal just now."""
    path = _home_pause_file()
    hours = _env_seconds("YOUTUBE_HOME_PAUSE_HOURS", DEFAULT_HOME_PAUSE_HOURS)
    try:
        return time.time() - path.stat().st_mtime < hours * 3600
    except FileNotFoundError:
        return False
    except OSError:
        return True


def _home_allowed(routes: RouteInfo) -> bool:
    """May YouTube use the home line now? Only with no tunnel at all, a home route, and no rest under way."""
    if (os.getenv("YOUTUBE_HOME_FALLBACK") or "1").strip().lower() in ("0", "false", "no", "off"):
        return False
    return not routes.tunnel_interface and bool(routes.home_interface) and not _home_paused()


def using_home_line() -> bool:
    """True when the last :func:`require_vpn` passed on the home line, not the VPN."""
    return _on_home


def note_youtube_refusal(reason: str) -> None:
    """YouTube refused a request (403, 429 or a block). On the home line, rest it; on the VPN, nothing."""
    global _on_home
    if not _on_home:
        return
    path = _home_pause_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{reason[:200]}\n", encoding="utf-8")
    _on_home = False
    logger.warning(
        "vpn_guard: YouTube refused the home line ({}); no YouTube from home for {:g} hours, only over the VPN",
        reason[:200],
        _env_seconds("YOUTUBE_HOME_PAUSE_HOURS", DEFAULT_HOME_PAUSE_HOURS),
    )


def _error(status: dict[str, Any]) -> VpnRequiredError:
    return VpnRequiredError(
        f"{OFF_MESSAGE}. YouTube is only reached through the VPN ({status['reason']}; "
        f"tunnel={status['tunnel_interface'] or 'none'}, home={status['home_interface'] or 'none'}, "
        f"public_ip={mask_ip(status['public_ip'])}, home_ip={mask_ip(status['home_ip'])}). "
        "Set YOUTUBE_REQUIRE_VPN=0 only to override on purpose."
    )


def require_vpn(*, recheck_seconds: float = DEFAULT_RECHECK_SECONDS) -> None:
    """Raise :class:`VpnRequiredError` unless YouTube may be reached: over the VPN, or from home while it is down.

    Call it at the start of every run that contacts YouTube and before each YouTube
    request in long runs: the route table is checked every call, the public-IP
    comparison at most every ``recheck_seconds`` while it keeps passing.
    """
    global _last_pass, _last_routes, _opt_out_warned, _down_since, _on_home
    if not vpn_required():
        with _lock:
            if not _opt_out_warned:
                _opt_out_warned = True
                logger.warning(
                    "YOUTUBE_REQUIRE_VPN=0: the VPN check is OFF; YouTube may be reached "
                    "on the home IP this run"
                )
        return

    with _lock:
        routes = read_routes()
        now = _clock()
        if (
            routes.tunnel_interface
            and _last_pass is not None
            and routes == _last_routes
            and now - _last_pass < recheck_seconds
        ):
            return
        if _on_home and _home_allowed(routes):
            return
        status = _check(routes)
        if not status["vpn_up"]:
            _last_pass = None
            if _down_since is None:
                _down_since = now
            status, routes = _recheck_through_flap(status)
        if not status["vpn_up"]:
            _last_pass = None
            after = _env_seconds("YOUTUBE_HOME_AFTER_SECONDS", DEFAULT_HOME_AFTER_SECONDS)
            if _home_allowed(routes) and _clock() - _down_since >= after:
                _on_home = True
                logger.warning(
                    "vpn_guard: the VPN has been down for {:.0f}s; YouTube goes over the home line until it is back",
                    _clock() - _down_since,
                )
                return
            _on_home = False
            raise _error(status)
        if _on_home:
            logger.info("vpn_guard: the VPN is back; YouTube goes through it again")
        _on_home = False
        _down_since = None
        if _last_pass is None:
            logger.info(
                "vpn_guard: VPN up via {} (public {} vs home {} on {})",
                status["tunnel_interface"],
                mask_ip(status["public_ip"]),
                mask_ip(status["home_ip"]),
                status["home_interface"],
            )
        _last_pass = _clock()
        _last_routes = routes


def _check(routes: RouteInfo) -> dict[str, Any]:
    """One verdict; no IP lookups at all when the tunnel route is missing."""
    if not routes.tunnel_interface:
        return {
            "reason": "no VPN tunnel route (0.0.0.0/1) in the route table",
            "tunnel_interface": None,
            "home_interface": routes.home_interface,
            "public_ip": None,
            "home_ip": None,
            "vpn_up": False,
        }
    return vpn_status(routes=routes)


def _recheck_through_flap(
    status: dict[str, Any],
) -> tuple[dict[str, Any], RouteInfo]:
    """Re-check a failed verdict for ``VPN_FLAP_GRACE_SECONDS`` before giving up (#1569).

    Returns the last verdict and the routes it was taken on. Caller holds ``_lock``,
    so other threads wait here too instead of reaching YouTube unverified.
    """
    routes = read_routes()
    if getattr(_wait_loop_state, "active", False):
        return status, routes
    grace = _flap_grace_seconds()
    if grace <= 0:
        return status, routes
    poll = _flap_poll_seconds()
    deadline = _clock() + grace
    logger.warning(
        "vpn_guard: VPN check failed ({}); re-checking every {:.0f}s for up to {:.0f}s "
        "before stopping",
        status["reason"],
        poll,
        grace,
    )
    while _clock() < deadline:
        _sleep(min(poll, max(0.0, deadline - _clock())))
        routes = read_routes()
        status = _check(routes)
        if status["vpn_up"]:
            logger.info("vpn_guard: VPN check passed again after a route blip")
            return status, routes
    return status, routes


def require_vpn_for_url(
    url: str, *, recheck_seconds: float = DEFAULT_RECHECK_SECONDS
) -> None:
    """:func:`require_vpn` when ``url`` is a YouTube URL; no-op for any other host."""
    if is_youtube_url(url):
        require_vpn(recheck_seconds=recheck_seconds)


def wait_until_vpn_up(
    what: str = "YouTube step",
    poll_seconds: float | None = None,
    *,
    stop_event: threading.Event | None = None,
) -> None:
    """Poll :func:`require_vpn` until the VPN is up, sleeping between tries (#700).

    Honors ``VPN_WAIT_POLL_SECONDS`` (default 30) when ``poll_seconds`` is omitted,
    matching ``youtube_run_priority_states_last_n.sh``. Suppresses the inner
    ``VPN_FLAP_GRACE_SECONDS`` wait while polling so each retry sleeps once per
    ``poll_seconds``. Logs a Surfshark/VPN warning on the first failure so the
    batch-jobs dashboard keeps surfacing VPN-down status while waiting.

    When ``stop_event`` is passed and set, stops waiting and raises
    :class:`VpnRequiredError` so async callers can cancel cleanly.
    """
    poll = (
        _wait_poll_seconds()
        if poll_seconds is None
        else max(0.0, float(poll_seconds))
    )
    warned = False
    prev_active = getattr(_wait_loop_state, "active", False)
    _wait_loop_state.active = True
    try:
        while True:
            if stop_event is not None and stop_event.is_set():
                raise VpnRequiredError(f"VPN wait cancelled during {what}")
            try:
                require_vpn()
                if warned:
                    logger.info("vpn_guard: VPN up again; retrying {}", what)
                return
            except VpnRequiredError as exc:
                if not warned:
                    warned = True
                    logger.warning(
                        "vpn_guard: VPN down during {} ({}); waiting until vpn_guard passes "
                        "(poll {:.0f}s)...",
                        what,
                        exc,
                        poll,
                    )
                else:
                    logger.debug(
                        "vpn_guard: still waiting for VPN during {}: {}", what, exc
                    )
                if stop_event is not None and _sleep is time.sleep:
                    if stop_event.wait(poll):
                        raise VpnRequiredError(
                            f"VPN wait cancelled during {what}"
                        ) from exc
                else:
                    _sleep(poll)
    finally:
        _wait_loop_state.active = prev_active


def exit_if_vpn_off(func: F) -> F:
    """Decorate a CLI ``main``: a :class:`VpnRequiredError` exits with code 5.

    Works for plain and ``async`` functions.
    """
    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def _async(*args: Any, **kwargs: Any) -> Any:
            try:
                return await func(*args, **kwargs)
            except VpnRequiredError as exc:
                logger.error("{}", exc)
                raise SystemExit(VPN_EXIT_CODE) from exc

        return _async  # type: ignore[return-value]

    @functools.wraps(func)
    def _sync(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except VpnRequiredError as exc:
            logger.error("{}", exc)
            raise SystemExit(VPN_EXIT_CODE) from exc

    return _sync  # type: ignore[return-value]


def main(argv: Optional[list[str]] = None) -> int:
    """``python -m scrapers.youtube.vpn_guard``: print the masked status; exit 0 or 5.

    Makes no YouTube request: only the route table and two public-IP echo lookups.

    Stdout is one JSON object, or empty when the check is turned off. Notes go to
    stderr, not the process logger: a stdout log sink left by another caller
    (``core_lib.logging.setup_logging``) must not add a second line (#3573).
    """
    import argparse
    import json
    import sys

    parser = argparse.ArgumentParser(
        description="Check that YouTube would go through the VPN."
    )
    parser.parse_args(argv)
    if not vpn_required():
        print("YOUTUBE_REQUIRE_VPN=0: the VPN check is OFF", file=sys.stderr)
        return 0
    routes = read_routes()
    status = vpn_status(routes=routes)
    home = not status["vpn_up"] and _home_allowed(routes)
    shown = {
        **status,
        "home_line": home,
        "public_ip": mask_ip(status["public_ip"]),
        "home_ip": mask_ip(status["home_ip"]),
    }
    print(json.dumps(shown), file=sys.stdout)
    if home:
        print("The VPN is down: YouTube would use the home line", file=sys.stderr)
        return 0
    if not status["vpn_up"]:
        print(_error(status), file=sys.stderr)
        return VPN_EXIT_CODE
    print(f"VPN up via {status['tunnel_interface']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
