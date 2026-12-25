import sys
from pathlib import Path

# Ensure packages/agents is on sys.path so the root __init__.py can import it
# during pytest collection without throwing ModuleNotFoundError.
agents_src = Path(__file__).parent / "packages" / "agents"
if agents_src.exists():
    sys.path.insert(0, str(agents_src))


def pytest_collection_modifyitems(config, items):
    """Tests marked ``live`` reach real websites or local services: they run only with RUN_LIVE_TESTS=1 (#305), so the
    CI run stays deterministic and offline-safe."""
    import os

    import pytest

    if os.environ.get("RUN_LIVE_TESTS") == "1":
        return
    skip = pytest.mark.skip(reason="live: needs a website, the network or a local service; set RUN_LIVE_TESTS=1 to run")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


def pytest_configure(config):
    """Tests never read or write the real saved-hosts file in data/cache (#767): a test that sends a request through
    the VPN bypass would otherwise save its fake host there. A test that needs the file sets its own path."""
    import os

    os.environ.setdefault("SCRAPE_DIRECT_HOSTS_FILE", "off")
    # Nor the saved Batch jobs summary (#3903).
    os.environ.setdefault("BATCH_JOBS_SAVE_SUMMARY", "0")


def _reset_batch_jobs_runtime_cache():
    mod = sys.modules.get("api.routes.batch_jobs")
    if mod is not None and hasattr(mod, "_reset_runtime_cache"):
        mod._reset_runtime_cache()


import pytest as _pytest


@_pytest.fixture(autouse=True)
def _fresh_batch_jobs_runtime_cache():
    """Each test sees a fresh launch-status totals cache (#3695), so one test's patched
    ``_dashboard_runtime`` never answers for the next."""
    _reset_batch_jobs_runtime_cache()
    yield
    _reset_batch_jobs_runtime_cache()


@_pytest.fixture(autouse=True)
def _fresh_search_cache():
    """Each test starts with an empty /api/search cache (#4139), so one test's mocked answer never serves the next."""
    mod = sys.modules.get("api.search_cache")
    if mod is not None:
        mod.clear_search_cache()
    yield
    mod = sys.modules.get("api.search_cache")
    if mod is not None:
        mod.clear_search_cache()


@_pytest.fixture(autouse=True)
def _no_live_vidnavigator_search():
    """No test spends VidNavigator credits (#4887): a loader's ``load_dotenv`` can put the real key in the environment,
    and channel discovery would then search for real. A test that wants the client passes its own.

    Sets ``os.environ`` directly, not through ``monkeypatch``: an autouse fixture that asks for ``monkeypatch`` makes it
    the first fixture set up and the last torn down, so a test's own ``sys.modules`` patches would outlive its other
    fixtures' teardown (tests/test_telemetry_db.py)."""
    import os

    name = "VIDNAVIGATOR_SEARCH"
    before = os.environ.get(name)
    os.environ[name] = "0"
    yield
    if before is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = before


@_pytest.fixture(autouse=True)
def _no_live_ytdlp_channel_search():
    """No test hits YouTube via the ``yt-dlp`` channel-search fallback (#5197)."""
    import os

    name = "YTDLP_CHANNEL_SEARCH"
    before = os.environ.get(name)
    os.environ[name] = "0"
    yield
    if before is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = before


_DB_TRACERS = (
    ("opentelemetry.instrumentation.asyncpg", "AsyncPGInstrumentor"),
    ("opentelemetry.instrumentation.psycopg2", "Psycopg2Instrumentor"),
    ("opentelemetry.instrumentation.sqlalchemy", "SQLAlchemyInstrumentor"),
)


def pytest_runtest_setup(item):
    """Each test starts with database tracing off (#4176). Importing ``api.main`` with
    ``OTEL_INSTRUMENT_DATABASES=1`` (or calling ``instrument_databases``) can leave drivers
    instrumented for the rest of the run, and the tracing hook then crashed Python in unrelated
    tests by using an OpenTelemetry context that had already been freed. Production defaults
    those drivers off (#4357). The tests that check tracing turn it on themselves
    (tests/test_telemetry_db.py)."""
    for module_name, class_name in _DB_TRACERS:
        module = sys.modules.get(module_name)
        if module is None:
            continue
        instrumentor = getattr(module, class_name)()
        if instrumentor.is_instrumented_by_opentelemetry:
            instrumentor.uninstrument()
