"""Repo systemd units: status and install against temporary folders, systemctl faked (#4897)."""

from __future__ import annotations

from datetime import datetime

from core_lib import systemd_units as su

SERVICE = "[Unit]\nDescription=x\n[Service]\nType=oneshot\nExecStart=/bin/true\n"
TIMER = "[Timer]\nOnCalendar=daily\n[Install]\nWantedBy=timers.target\n"
STANDING = (
    "[Service]\nType=simple\nExecStart=/bin/true\n[Install]\nWantedBy=default.target\n"
)


def _repo(tmp_path):
    root = tmp_path / "repo"
    sd = root / "packages" / "lib" / "systemd"
    sd.mkdir(parents=True)
    (sd / "nightly.service").write_text(SERVICE)
    (sd / "nightly.timer").write_text(TIMER)
    (sd / "rebuild.service").write_text(
        SERVICE
    )  # started by OnSuccess=, no timer, no [Install]
    dep = root / "packages" / "lib" / "deploy"
    dep.mkdir()
    (dep / "crawler.service").write_text(STANDING)
    units = tmp_path / "units"
    units.mkdir()
    return root, units


class FakeSystemctl:
    def __init__(self):
        self.calls: list[list[str]] = []

    def __call__(self, args):
        self.calls.append(list(args))
        if args[0] == "is-enabled":
            return 0, "enabled"
        if args[0] == "list-timers":
            return (
                0,
                "Mon 2026-12-21 02:30:00 CST 17h - - nightly.timer nightly.service",
            )
        return 0, ""


def test_status_reports_missing_differs_same_and_standing(tmp_path):
    root, units = _repo(tmp_path)
    (units / "nightly.service").write_text(SERVICE + "# old\n")
    (units / "nightly.timer").write_text(TIMER)
    got = {u.name: (u.state, u.standing) for u in su.unit_status(root, units)}
    assert got == {
        "crawler.service": ("missing", True),
        "nightly.service": ("differs", False),
        "nightly.timer": ("same", False),
        "rebuild.service": ("missing", False),
    }
    text = su.render_status(su.unit_status(root, units), units, FakeSystemctl())
    assert "nightly.timer" in text and "enabled, next Mon 2026-12-21" in text
    assert "2 to install or update" in text


def test_install_default_skips_standing_backs_up_and_keeps_timer_state(tmp_path):
    root, units = _repo(tmp_path)
    (units / "nightly.service").write_text("old copy")
    (units / "nightly.timer").write_text("old timer")
    fake = FakeSystemctl()
    picked = su.select_units(su.unit_status(root, units))
    assert [u.name for u in picked] == [
        "nightly.service",
        "nightly.timer",
        "rebuild.service",
    ]
    rc = su.install(
        picked, units, named=False, systemctl=fake, now=datetime(2026, 12, 20, 9, 0, 0)
    )
    assert rc == 0
    assert (units / "nightly.service").read_text() == SERVICE
    assert (units / "rebuild.service").exists() and not (
        units / "crawler.service"
    ).exists()
    backup = units / su.BACKUP_DIR_NAME
    assert (backup / "nightly.service.20261220T090000").read_text() == "old copy"
    # The timer was already installed: daemon-reload only, it keeps its enabled or disabled state.
    assert fake.calls == [["daemon-reload"]]


def test_install_enables_a_new_timer(tmp_path):
    root, units = _repo(tmp_path)
    fake = FakeSystemctl()
    su.install(
        su.select_units(su.unit_status(root, units)), units, named=False, systemctl=fake
    )
    assert ["enable", "--now", "nightly.timer"] in fake.calls


def test_named_stem_installs_service_and_timer_and_standing_only_by_name(tmp_path):
    root, units = _repo(tmp_path)
    status = su.unit_status(root, units)
    assert [u.name for u in su.select_units(status, ["nightly"])] == [
        "nightly.service",
        "nightly.timer",
    ]
    fake = FakeSystemctl()
    picked = su.select_units(status, ["crawler.service"])
    su.install(picked, units, named=True, systemctl=fake)
    assert (units / "crawler.service").exists()
    assert not any(c[:1] == ["enable"] for c in fake.calls)  # installed, never started


def test_dry_run_changes_nothing(tmp_path):
    root, units = _repo(tmp_path)
    fake = FakeSystemctl()
    assert (
        su.install(
            su.select_units(su.unit_status(root, units)),
            units,
            named=False,
            dry_run=True,
            systemctl=fake,
        )
        == 0
    )
    assert list(units.iterdir()) == [] and fake.calls == []


def test_unknown_name_is_refused(tmp_path):
    root, units = _repo(tmp_path)
    rc = su.main(
        ["--repo-root", str(root), "--unit-dir", str(units), "install", "nope"],
        systemctl=FakeSystemctl(),
    )
    assert rc == 2


def test_timer_named_alone_brings_its_service(tmp_path):
    root, units = _repo(tmp_path)
    status = su.unit_status(root, units)
    assert [u.name for u in su.select_units(status, ["nightly.timer"])] == [
        "nightly.timer",
        "nightly.service",
    ]


def test_install_in_a_comment_is_not_a_standing_service(tmp_path):
    root, units = _repo(tmp_path)
    (root / "packages" / "lib" / "systemd" / "rebuild.service").write_text(
        "# See [Install] notes in the docs\n" + SERVICE
    )
    got = {u.name: u.standing for u in su.unit_status(root, units)}
    assert got["rebuild.service"] is False and got["crawler.service"] is True
