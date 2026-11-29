"""Headless GUI tests. Run under a display, e.g.:  xvfb-run -a pytest tests/test_gui.py"""
import os
import threading
import time

import pytest

if not os.environ.get("DISPLAY"):
    pytest.skip("needs a display (use xvfb-run)", allow_module_level=True)

os.environ.setdefault("CRYPTOO_SCALE", "1.33")


def pump(app, cond=lambda: False, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        app.update()
        if cond():
            return True
        time.sleep(0.01)
    return cond()


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    import database
    database.DB_NAME = str(tmp_path_factory.mktemp("gui") / "gui.db")
    database.init_db()
    from ui.shell import CryptooApp
    a = CryptooApp()
    pump(a, timeout=0.5)
    yield a
    a.close()


def studio(app):
    app.show("studio")
    return app.pages["studio"]


def test_startup_and_navigation(app):
    assert set(app.pages) == {"overview", "studio", "hashing", "analyzer", "history"}
    for key in app.pages:
        app.show(key)
        pump(app, timeout=0.4)
        assert app.current == key and app.title_label.cget("text") == app.pages[key].title


def test_overview_empty_state(app):
    app.show("overview")
    pump(app, lambda: app.pages["overview"].k_total.cget("text") == "0")
    assert app.pages["overview"].k_total.cget("text") == "0"
    assert app.pages["overview"].k_avg.cget("text") == "—"


def test_classical_encrypt_decrypt_via_ui(app):
    s = studio(app)
    s.mode.set("Classical"); s._on_mode()
    s.algorithm.set("Caesar Cipher"); s._on_algo(); s.key_var.set("3")
    s.operation.set("Encrypt"); s.input.set("Hello"); s._execute()
    assert pump(app, lambda: not s._busy)
    assert s.output.get() == "Khoor"
    s.operation.set("Decrypt"); s.input.set("Khoor"); s._execute()
    assert pump(app, lambda: not s._busy)
    assert s.output.get() == "Hello"
    assert "ms" in s.res_vals["Execution time"].cget("text")


@pytest.mark.parametrize("algo,key", [("Vigenère Cipher", "LEMON"), ("Playfair Cipher", "MONARCHY"), ("Hill Cipher", "3,3,2,5")])
def test_other_classical_via_ui(app, algo, key):
    s = studio(app)
    s.mode.set("Classical"); s._on_mode()
    s.algorithm.set(algo); s._on_algo(); s.key_var.set(key)
    s.operation.set("Encrypt"); s.input.set("HELLO WORLD"); s._execute()
    assert pump(app, lambda: not s._busy)
    assert s.output.get() and not s.banner.winfo_ismapped()


def test_error_handling_inline(app):
    s = studio(app)
    s.mode.set("Classical"); s._on_mode()
    s.operation.set("Encrypt"); s.input.set(""); s._execute()
    assert pump(app, lambda: s.banner.winfo_manager() == "grid")
    assert s.banner.winfo_manager() == "grid" and "first" in s.banner._label.cget("text")
    s.algorithm.set("Hill Cipher"); s._on_algo(); s.key_var.set("2,4,2,4"); s.input.set("HELP"); s._execute()
    assert pump(app, lambda: s.banner.winfo_manager() == "grid" and "determinant" in s.banner._label.cget("text"))
    assert "determinant" in s.banner._label.cget("text")


def test_aes_workflow(app):
    s = studio(app)
    s.mode.set("AES-GCM"); s._on_mode()
    s.operation.set("Encrypt"); s._on_op(); s.input.set("top secret")
    s.aes_pw.entry.delete(0, "end"); s.aes_pw.entry.insert(0, "pw")
    s._execute()
    assert pump(app, lambda: not s._busy and s.output.get())
    cipher = s.output.get()
    s.operation.set("Decrypt"); s._on_op(); s.input.set(cipher); s._execute()
    assert pump(app, lambda: not s._busy and s.output.get() == "top secret")
    # wrong password -> inline error, no crash
    s.aes_pw.entry.delete(0, "end"); s.aes_pw.entry.insert(0, "WRONG")
    s._execute()
    assert pump(app, lambda: s.banner.winfo_manager() == "grid")
    assert "Decryption failed" in s.banner._label.cget("text")
    # missing password
    s.aes_pw.clear(); s.banner.hide(); s._execute()
    assert "password" in s.banner._label.cget("text").lower()


def test_rsa_workflow(app, tmp_path, monkeypatch):
    from ui.pages import studio as studio_mod
    s = studio(app)
    s.mode.set("RSA"); s._on_mode()
    paths = iter([str(tmp_path / "p.pem"), str(tmp_path / "k.pem")])
    monkeypatch.setattr(studio_mod.filedialog, "asksaveasfilename", lambda **k: next(paths))
    s.rsa_pass.clear(); s._rsa_generate()                    # no passphrase -> warning
    assert "passphrase" in s.banner._label.cget("text").lower()
    s.rsa_pass.entry.insert(0, "secret-pass"); s._rsa_generate()
    assert pump(app, lambda: not s._busy and app.rsa_keys.private is not None, 30)
    assert "No public" not in s.pub_chip.cget("text")
    s.operation.set("Encrypt"); s._on_op(); s.input.set("rsa hello"); s._execute()
    assert pump(app, lambda: not s._busy and s.output.get())
    cipher = s.output.get()
    s.operation.set("Decrypt"); s._on_op(); s.input.set(cipher); s._execute()
    assert pump(app, lambda: not s._busy and s.output.get() == "rsa hello")
    # unload keys -> clear error; wrong passphrase on load -> clear error
    s._rsa_clear_keys(); s.banner.hide(); s._execute()
    assert pump(app, lambda: not s._busy and s.banner.winfo_manager() == "grid")
    assert "load your private key" in s.banner._label.cget("text").lower()
    monkeypatch.setattr(studio_mod.filedialog, "askopenfilename", lambda **k: str(tmp_path / "k.pem"))
    s.rsa_pass.entry.insert(0, "WRONG"); s._rsa_load_private()
    assert pump(app, lambda: not s._busy and "wrong passphrase" in s.banner._label.cget("text"))
    assert app.rsa_keys.private is None
    s.rsa_pass.clear(); s.rsa_pass.entry.insert(0, "secret-pass"); s._rsa_load_private()
    assert pump(app, lambda: not s._busy and app.rsa_keys.private is not None)
    # too-long message
    s.banner.hide(); s.operation.set("Encrypt"); s._on_op(); s.input.set("A" * 200); s._execute()
    assert pump(app, lambda: not s._busy and s.banner.winfo_manager() == "grid")
    assert "at most" in s.banner._label.cget("text")


def test_copy_and_export(app, tmp_path, monkeypatch):
    from ui.pages import studio as studio_mod
    s = studio(app)
    s.mode.set("Classical"); s._on_mode(); s.algorithm.set("Caesar Cipher"); s._on_algo()
    s.operation.set("Encrypt"); s.input.set("abc"); s.key_var.set("1"); s._execute()
    assert pump(app, lambda: not s._busy)
    s._copy()
    assert app.clipboard_get() == "bcd"
    out = tmp_path / "o.txt"
    monkeypatch.setattr(studio_mod.filedialog, "asksaveasfilename", lambda **k: str(out))
    s._export()
    assert out.read_text(encoding="utf-8") == "bcd"
    s._clear()
    assert s.input.get() == "" and s.output.get() == ""


def test_hashing_generate_and_verify(app):
    app.show("hashing"); h = app.pages["hashing"]
    h.g_input.set("abc"); h._generate()
    assert pump(app, lambda: not h._busy)
    assert h.last_digest == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    h._copy(); assert app.clipboard_get() == h.last_digest
    h.v_input.set("abc"); h._use_generated(); h._verify()
    assert pump(app, lambda: not h._busy)
    assert "MATCH" in h.v_banner._label.cget("text") and "MISMATCH" not in h.v_banner._label.cget("text")
    h.v_input.set("abd"); h._verify()
    assert pump(app, lambda: not h._busy)
    assert "MISMATCH" in h.v_banner._label.cget("text")
    h.expected.delete(0, "end"); h.expected.insert(0, "zz"); h._verify()
    assert pump(app, lambda: not h._busy and h.v_banner.winfo_manager() == "grid")
    assert "64 hexadecimal" in h.v_banner._label.cget("text")
    h.g_input.set(""); h._generate()
    assert pump(app, lambda: not h._busy and h.g_banner.winfo_manager() == "grid")
    assert "Enter text" in h.g_banner._label.cget("text")
    # there must be no decrypt control anywhere on this page
    texts = []
    def walk(w):
        try:
            texts.append(str(w.cget("text")).lower())
        except Exception:
            pass
        for c in w.winfo_children():
            walk(c)
    walk(h)
    assert not any(t.strip() == "decrypt" for t in texts)


def test_analyzer(app):
    app.show("analyzer"); a = app.pages["analyzer"]
    a._analyze()
    assert "Enter a password" in a.banner._label.cget("text")
    a.entry.entry.insert(0, "Zx9!kLm#2pQr7$vT"); a._update_checks(); a._analyze()
    assert pump(app, lambda: not a._busy and a.level.cget("text") != "No analysis yet", 30)
    assert a.level.cget("text") in ("Strong", "Very Strong", "Average", "Weak", "Very Weak")
    assert a.conf_text.cget("text").endswith("%")
    import database
    assert "Zx9!" not in repr(database.get_history(100))     # password never stored
    a._clear()
    assert a.level.cget("text") == "No analysis yet" and a.entry.get() == ""


def test_history_view_filter_search_clear(app, monkeypatch):
    from ui import dialogs
    app.show("history"); hv = app.pages["history"]
    pump(app, timeout=0.3)
    assert len(hv.tree.get_children()) > 0
    hv.algo_var.set("SHA-256"); hv.refresh()
    assert all(hv.rows[i][0] == "SHA-256" for i in hv.tree.get_children())
    hv.algo_var.set("All algorithms"); hv.op_var.set("Decrypt"); hv.refresh()
    assert all(hv.rows[i][1] == "Decrypt" for i in hv.tree.get_children())
    hv.op_var.set("All operations"); hv.search.insert(0, "no-such-text-xyz"); hv.refresh(); app.update()
    assert len(hv.tree.get_children()) == 0 and hv.empty.winfo_ismapped()
    hv.search.delete(0, "end"); hv.refresh()
    first = hv.tree.get_children()[0]
    hv.tree.selection_set(first); hv._on_select()
    assert hv.d_in.get() or hv.d_out.get()
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: False)
    hv._clear_history(); assert len(hv.tree.get_children()) > 0         # cancelled -> kept
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: True)
    hv._clear_history(); assert len(hv.tree.get_children()) == 0         # confirmed -> cleared


def test_overview_with_data_and_resize(app):
    studio(app)
    s = app.pages["studio"]
    s.mode.set("Classical"); s._on_mode(); s.operation.set("Encrypt"); s.algorithm.set("Caesar Cipher"); s._on_algo()
    s.input.set("data"); s.key_var.set("3"); s._execute()
    assert pump(app, lambda: not s._busy)
    import database
    expected = f"{database.count_operations():,}"
    app.show("overview"); o = app.pages["overview"]
    assert pump(app, lambda: o.k_total.cget("text") == expected) and expected != "0"
    for size in ("1100x700", "1366x768", "1700x950"):
        app.geometry(size)
        pump(app, timeout=0.5)
        for key in app.pages:
            app.show(key); pump(app, timeout=0.15)
    app.show("overview")


def test_clean_shutdown_clears_keys(app):
    app.rsa_keys.generate  # exists
    app.rsa_keys.clear()
    assert app.rsa_keys.private is None and app.rsa_keys.public is None


def test_studio_locks_algorithm_and_mode_during_active_task(app, monkeypatch):
    from ui import services
    s = studio(app)
    started, release = threading.Event(), threading.Event()

    def slow_classical(algo, op, text, key):
        started.set()
        assert release.wait(3)
        return services.OpResult(f"{algo}:{op}:{key}:{text}", 1.0, False)

    monkeypatch.setattr(services, "run_classical", slow_classical)
    s.mode.set("Classical"); s._on_mode()
    s.algorithm.set("Caesar Cipher"); s._on_algo()
    s.operation.set("Encrypt"); s.key_var.set("3"); s.input.set("captured")
    s._execute()
    assert started.wait(2)

    s.algorithm.set("Hill Cipher"); s._on_algo()
    s.operation.set("Decrypt"); s._on_op()
    s.mode.set("RSA"); s._on_mode()
    assert s.mode.get() == "Classical"
    assert s.algorithm.get() == "Caesar Cipher"
    assert s.operation.get() == "Encrypt"

    release.set()
    assert pump(app, lambda: not s._busy)
    assert s.output.get() == "Caesar Cipher:Encrypt:3:captured"
    assert app.status_var.get().startswith("Caesar Cipher · Encrypt completed")


def test_clear_during_active_task_discards_stale_result(app, monkeypatch):
    from ui import services
    s = studio(app)
    started, release = threading.Event(), threading.Event()

    def slow_aes(op, text, password):
        started.set()
        assert release.wait(3)
        return services.OpResult("stale-output", 1.0, False)

    monkeypatch.setattr(services, "run_aes", slow_aes)
    s.mode.set("AES-GCM"); s._on_mode()
    s.operation.set("Encrypt"); s._on_op()
    s.aes_pw.entry.insert(0, "test-password")
    s.input.set("captured input")
    s._execute()
    assert started.wait(2)

    s._clear()
    assert s.input.get() == "" and s.output.get() == ""
    release.set()
    assert pump(app, lambda: not s._busy)
    assert s.output.get() == ""
    assert app.status_var.get() == "Workspace cleared"


def test_rsa_key_mutations_are_rejected_during_rsa_operation(app, monkeypatch):
    from ui import services
    from ui.pages import studio as studio_mod
    s = studio(app)
    public, private = services.mc.rsa_generate_keys()
    app.rsa_keys.public, app.rsa_keys.private = public, private
    started, release = threading.Event(), threading.Event()

    def slow_rsa(op, text, keys):
        started.set()
        assert release.wait(3)
        assert keys.public is public and keys.private is private
        return services.OpResult("rsa-result", 1.0, False)

    monkeypatch.setattr(services, "run_rsa", slow_rsa)
    monkeypatch.setattr(studio_mod.filedialog, "askopenfilename",
                        lambda **_kw: (_ for _ in ()).throw(AssertionError("dialog opened while busy")))
    s.mode.set("RSA"); s._on_mode()
    s.operation.set("Encrypt"); s._on_op()
    s.input.set("rsa input")
    s._execute()
    assert started.wait(2)

    s._rsa_load_public()
    s._rsa_load_private()
    s._rsa_generate()
    s._rsa_clear_keys()
    assert app.rsa_keys.public is public and app.rsa_keys.private is private

    release.set()
    assert pump(app, lambda: not s._busy)
    assert s.output.get() == "rsa-result"


def test_close_waits_for_worker_and_suppresses_callbacks(tmp_path, monkeypatch):
    import database
    from ui.shell import CryptooApp

    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "shutdown.db"))
    app = CryptooApp()
    started, release = threading.Event(), threading.Event()
    callbacks = []

    def work_with_history_write():
        started.set()
        assert release.wait(3)
        database.add_record("test", "worker", "input", "output", 1.0)
        return "done"

    app.runner.run(work_with_history_write, callbacks.append, callbacks.append)
    assert started.wait(2)
    app.close()
    assert app._closing and app.winfo_exists()
    assert app.runner.run(lambda: None, callbacks.append) is None

    release.set()
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        try:
            if not app.winfo_exists():
                break
            app.update()
        except Exception:
            break
        time.sleep(0.005)

    try:
        alive = bool(app.winfo_exists())
    except Exception:
        alive = False
    assert not alive
    assert callbacks == []
    assert database.count_operations() == 1
