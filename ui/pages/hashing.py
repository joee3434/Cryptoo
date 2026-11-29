"""Hashing Laboratory: SHA-256 generation and verification (one-way, no decryption)."""
import customtkinter as ctk

from ui import services, theme as th
from ui.pages.base import Page
from ui.widgets import Banner, Button, Card, Chip, TextPanel, eyebrow, make_entry

T = th.T


class HashingPage(Page):
    key = "hashing"
    title = "Hashing Laboratory"
    subtitle = "SHA-256 fingerprints and integrity verification"

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self.last_digest = ""
        self._busy = False
        self._generate_epoch = 0
        self._verify_epoch = 0
        self.grid_columnconfigure((0, 1), weight=1, uniform="h")
        self.grid_rowconfigure(1, weight=1)
        self._build_explainer()
        self._build_generate()
        self._build_verify()

    # ── layout ───────────────────────────────────────────────────────────────
    def _build_explainer(self):
        card = Card(self, "Hashing is not encryption", "info", th.AMBER)
        card.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        card.body.grid_columnconfigure((0, 1), weight=1, uniform="x")
        for col, (head, kind, lines) in enumerate((
            ("Encryption (AES, RSA, classical)", "info",
             ["Reversible: the original text comes back with the right key.",
              "Protects confidentiality — output can be decrypted."]),
            ("Hashing (SHA-256)", "warn",
             ["One-way: the original text cannot be recovered from a hash.",
              "Fixed 256-bit fingerprint; the same input always gives the same hash.",
              "Used to check integrity — so there is intentionally no “decrypt” here."]),
        )):
            box = ctk.CTkFrame(card.body, fg_color=th.SURFACE_2, corner_radius=10)
            box.grid(row=0, column=col, sticky="nsew", padx=(0, 6) if col == 0 else (6, 0))
            Chip(box, head, kind).pack(anchor="w", padx=12, pady=(12, 6))
            for line in lines:
                ctk.CTkLabel(box, text="•  " + line, font=T.font(12), text_color=th.TEXT_SOFT, anchor="w",
                             justify="left", wraplength=470).pack(fill="x", padx=14, pady=2)
            ctk.CTkFrame(box, height=8, fg_color="transparent").pack()

    def _build_generate(self):
        card = Card(self, "Generate SHA-256", "hash", th.EMERALD)
        card.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        b = card.body
        b.grid_columnconfigure(0, weight=1)
        b.grid_rowconfigure(0, weight=1)
        self.g_input = TextPanel(b, "Input text", th.EMERALD, "file", height=120)
        self.g_input.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        self.g_input.box.bind("<Control-Return>", lambda e: (self._generate(), "break")[1])
        self.g_banner = Banner(b)
        self.g_banner.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.g_banner.hide()
        act = ctk.CTkFrame(b, fg_color="transparent")
        act.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        self.generate_btn = Button(act, "Generate hash", self._generate, kind="primary", icon="hash", height=40, parent_bg=th.SURFACE)
        self.generate_btn.pack(side="left", padx=(0, 8))
        self.copy_btn = Button(act, "Copy hash", self._copy, icon="copy", height=40, parent_bg=th.SURFACE)
        self.copy_btn.pack(side="left", padx=(0, 8))
        self.clear_generate_btn = Button(act, "Clear", self._clear_generate, kind="danger", icon="x", height=40, parent_bg=th.SURFACE)
        self.clear_generate_btn.pack(side="left")
        self.g_output = TextPanel(b, "SHA-256 digest (hex)", th.TEAL, "lock", readonly=True, height=64)
        self.g_output.grid(row=3, column=0, sticky="ew")
        stats = ctk.CTkFrame(b, fg_color="transparent")
        stats.grid(row=4, column=0, sticky="w", pady=(10, 0))
        self.chip_in = Chip(stats, "Input —", "neutral")
        self.chip_in.pack(side="left", padx=(0, 8))
        self.chip_len = Chip(stats, "256-bit digest", "neutral")
        self.chip_len.pack(side="left", padx=(0, 8))
        self.chip_ms = Chip(stats, "— ms", "neutral")
        self.chip_ms.pack(side="left")

    def _build_verify(self):
        card = Card(self, "Verify a hash", "shield", th.TEAL)
        card.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        b = card.body
        b.grid_columnconfigure(0, weight=1)
        b.grid_rowconfigure(0, weight=1)
        self.v_input = TextPanel(b, "Text to verify", th.TEAL, "file", height=120)
        self.v_input.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        eyebrow(b, "Expected SHA-256 hash").grid(row=1, column=0, sticky="w", pady=(0, 5))
        row = ctk.CTkFrame(b, fg_color="transparent")
        row.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        row.grid_columnconfigure(0, weight=1)
        self.expected = make_entry(row, placeholder="64 hexadecimal characters", mono=True)
        self.expected.grid(row=0, column=0, sticky="ew")
        self.expected.bind("<Return>", lambda e: self._verify())
        self.use_generated_btn = Button(row, "Use generated hash", self._use_generated, kind="secondary", height=40, parent_bg=th.SURFACE)
        self.use_generated_btn.grid(row=0, column=1, padx=(8, 0))
        self.v_banner = Banner(b)
        self.v_banner.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        self.v_banner.hide()
        act = ctk.CTkFrame(b, fg_color="transparent")
        act.grid(row=4, column=0, sticky="ew")
        self.verify_btn = Button(act, "Verify", self._verify, kind="primary", icon="check", height=40, parent_bg=th.SURFACE)
        self.verify_btn.pack(side="left", padx=(0, 8))
        self.clear_verify_btn = Button(act, "Clear", self._clear_verify, kind="danger", icon="x", height=40, parent_bg=th.SURFACE)
        self.clear_verify_btn.pack(side="left")

    # ── actions ──────────────────────────────────────────────────────────────
    def _set_busy(self, busy):
        self._busy = busy
        for widget in (self.g_input.box, self.v_input.box, self.expected):
            widget.configure(state="disabled" if busy else "normal")
        for button in (self.generate_btn, self.copy_btn, self.use_generated_btn, self.verify_btn):
            button.set_disabled(busy)

    def _generate(self):
        if self._busy or self.app._closing:
            return
        self.g_banner.hide()
        text = self.g_input.get()
        epoch = self._generate_epoch
        self._set_busy(True)
        accepted = self.app.runner.run(
            lambda: services.run_hash(text),
            lambda res: self._generated(epoch, text, res),
            lambda exc: self._fail(exc, epoch, "Hashing failed", "generate"),
        )
        if accepted is None:
            self._set_busy(False)

    def _generated(self, epoch, text, res):
        self._set_busy(False)
        if epoch != self._generate_epoch or self.app._closing:
            return
        self.last_digest = res.output
        self.g_output.set(res.output)
        self.chip_in.set(f"Input {len(text.encode('utf-8'))} bytes", "info")
        self.chip_len.set(f"{len(res.output)} hex chars · 256-bit", "info")
        self.chip_ms.set(f"{res.elapsed_ms:.3f} ms", "ok")
        if not res.recorded:
            self.g_banner.show("warn", "Hash generated, but it could not be written to the history database.")
        self.app.notify(f"SHA-256 generated in {res.elapsed_ms:.3f} ms")
        self.app.refresh_count()

    def _fail(self, exc, epoch, label, pane):
        self._set_busy(False)
        current_epoch = self._generate_epoch if pane == "generate" else self._verify_epoch
        if epoch != current_epoch or self.app._closing:
            return
        msg = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else f"Unexpected error: {exc}"
        (self.g_banner if pane == "generate" else self.v_banner).show("crit", msg)
        self.app.notify(label, "crit")

    def _copy(self):
        if not self.last_digest:
            self.g_banner.show("info", "Nothing to copy yet — generate a hash first.")
            return
        self.clipboard_clear()
        self.clipboard_append(self.last_digest)
        self.update()
        self.g_banner.hide()
        self.app.notify("Hash copied to clipboard")

    def _clear_generate(self):
        self._generate_epoch += 1
        was_busy = self._busy
        if was_busy:
            self.g_input.box.configure(state="normal")
        self.g_input.clear()
        if was_busy:
            self.g_input.box.configure(state="disabled")
        self.g_output.clear()
        self.last_digest = ""
        self.g_banner.hide()
        self.chip_in.set("Input —", "neutral")
        self.chip_len.set("256-bit digest", "neutral")
        self.chip_ms.set("— ms", "neutral")

    def _use_generated(self):
        if not self.last_digest:
            self.v_banner.show("info", "Generate a hash on the left first.")
            return
        self.expected.delete(0, "end")
        self.expected.insert(0, self.last_digest)
        self.v_banner.hide()

    def _verify(self):
        if self._busy or self.app._closing:
            return
        self.v_banner.hide()
        text, expected = self.v_input.get(), self.expected.get()
        epoch = self._verify_epoch
        self._set_busy(True)
        accepted = self.app.runner.run(
            lambda: services.run_verify(text, expected),
            lambda result: self._verified(epoch, result),
            lambda exc: self._fail(exc, epoch, "Verification failed", "verify"),
        )
        if accepted is None:
            self._set_busy(False)

    def _verified(self, epoch, result):
        self._set_busy(False)
        if epoch != self._verify_epoch or self.app._closing:
            return
        ok, ms = result
        if ok:
            self.v_banner.show("ok", "MATCH — the text produces exactly this SHA-256 hash.")
        else:
            self.v_banner.show("crit", "MISMATCH — the text does not produce this hash. It may have been changed.")
        self.app.notify("Hash verified" if ok else "Hash mismatch", "ok" if ok else "warn")
        self.app.refresh_count()

    def _clear_verify(self):
        self._verify_epoch += 1
        was_busy = self._busy
        if was_busy:
            self.v_input.box.configure(state="normal")
            self.expected.configure(state="normal")
        self.v_input.clear()
        self.expected.delete(0, "end")
        if was_busy:
            self.v_input.box.configure(state="disabled")
            self.expected.configure(state="disabled")
        self.v_banner.hide()

    def on_show(self):
        self.g_input.focus()
