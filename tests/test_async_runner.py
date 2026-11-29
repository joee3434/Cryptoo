"""Headless lifecycle tests for the Tk callback dispatcher."""
import time
from collections import deque
from threading import Event

from ui.services import AsyncRunner


class FakeRoot:
    def __init__(self):
        self.callbacks = deque()
        self.callback_errors = []

    def after(self, _delay, callback):
        self.callbacks.append(callback)
        return len(self.callbacks)

    def report_callback_exception(self, kind, exc, _traceback):
        self.callback_errors.append((kind, exc))

    def pump_once(self):
        if self.callbacks:
            self.callbacks.popleft()()


def pump_until(root, predicate, timeout=2):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and not predicate():
        root.pump_once()
        time.sleep(0.002)
    root.pump_once()
    return predicate()


def test_worker_result_and_exception_callbacks_run_on_pump():
    root = FakeRoot()
    runner = AsyncRunner(root)
    results = []
    errors = []

    assert runner.run(lambda: 7, results.append, errors.append) is not None
    assert pump_until(root, lambda: bool(results))
    assert results == [7]

    def fail():
        raise ValueError("worker failed")

    runner.run(fail, results.append, errors.append)
    assert pump_until(root, lambda: bool(errors))
    assert isinstance(errors[0], ValueError)
    assert str(errors[0]) == "worker failed"


def test_callback_exception_is_reported_and_runner_keeps_polling():
    root = FakeRoot()
    runner = AsyncRunner(root)
    runner.run(lambda: 1, lambda _value: (_ for _ in ()).throw(RuntimeError("callback failed")))
    assert pump_until(root, lambda: bool(root.callback_errors))
    assert isinstance(root.callback_errors[0][1], RuntimeError)
    result = []
    runner.run(lambda: 2, result.append)
    assert pump_until(root, lambda: bool(result))
    assert result == [2]


def test_shutdown_drains_active_work_and_suppresses_ui_callbacks():
    root = FakeRoot()
    runner = AsyncRunner(root)
    started, release = Event(), Event()
    results, errors, idle = [], [], []

    def slow_work():
        started.set()
        assert release.wait(2)
        return "finished"

    runner.run(slow_work, results.append, errors.append)
    assert started.wait(1)
    runner.shutdown(lambda: idle.append(True))
    assert runner.run(lambda: "late", results.append) is None
    root.pump_once()
    assert not idle and not results
    assert runner.active_count == 1

    release.set()
    assert pump_until(root, lambda: bool(idle))
    assert idle == [True]
    assert results == [] and errors == []
    assert runner.active_count == 0


def test_shutdown_cannot_repopulate_rsa_state_from_finished_worker():
    from ui.services import RsaKeys

    root = FakeRoot()
    runner = AsyncRunner(root)
    keys = RsaKeys()
    mutations = []
    started, release = Event(), Event()

    class LoadedMaterial:
        @staticmethod
        def public_key():
            return object()

    private = LoadedMaterial()

    def load_key():
        started.set()
        assert release.wait(2)
        return private

    runner.run(load_key, lambda loaded: (mutations.append(loaded), keys.install_private(loaded, "late.pem")))
    assert started.wait(1)
    runner.shutdown(lambda: None)
    release.set()
    assert pump_until(root, lambda: runner.active_count == 0)
    assert mutations == []
    assert keys.private is None and keys.public is None


def test_shutdown_waits_for_started_temporary_database_write(tmp_path, monkeypatch):
    import database

    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "shutdown-history.sqlite"))
    database.init_db()
    root = FakeRoot()
    runner = AsyncRunner(root)
    started, release = Event(), Event()
    callbacks = []

    def write_after_release():
        started.set()
        assert release.wait(2)
        database.add_record("RSA", "Encrypt", "[hidden]", "cipher", 1.0)
        return "written"

    runner.run(write_after_release, callbacks.append)
    assert started.wait(1)
    runner.shutdown(lambda: callbacks.append("idle"))
    release.set()
    assert pump_until(root, lambda: runner.active_count == 0 and bool(callbacks))
    assert callbacks == ["idle"]
    assert database.count_operations() == 1
