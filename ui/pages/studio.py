"""Encryption Studio: classical ciphers, AES-GCM and RSA in one workspace."""
import tkinter as tk
from tkinter import filedialog
from dataclasses import dataclass

import customtkinter as ctk

import database as db
from ui import services, theme as th
from ui.icons import Icon
from ui.pages.base import Page
from ui.widgets import (Banner, Button, Card, Chip, Dot, SecretEntry, TextPanel, eyebrow,
                        make_entry, make_option, make_segmented)

T = th.T

PEM_TYPES = [("PEM key", "*.pem"), ("All files", "*.*")]

KEY_HINTS = {
    "Caesar Cipher": ("3", "Integer shift, e.g. 3. Default is 3."),
    "Vigenère Cipher": ("LEMON", "English letters only, e.g. LEMON."),
    "Playfair Cipher": ("MONARCHY", "Keyword, e.g. MONARCHY. I/J are combined; output uses letter pairs."),
    "Hill Cipher": ("3,3,2,5", "2×2 matrix as a,b,c,d e.g. 3,3,2,5 (determinant must be invertible mod 26)."),
}

ABOUT = {
    "Caesar Cipher": ("Caesar Cipher", ("warn", "Educational only"),
                      "Shifts every letter by a fixed number of positions. With only 25 useful keys it can be "
                      "broken instantly by trying them all.",
                      ["Key: an integer shift such as 3.", "Non-letters are left unchanged."]),
    "Vigenère Cipher": ("Vigenère Cipher", ("warn", "Educational only"),
                        "Applies a different Caesar shift per letter using a repeating keyword. Short keys fall "
                        "to frequency analysis (Kasiski examination).",
                        ["Key: letters only, e.g. LEMON.", "The key repeats over letters, skipping spaces."]),
    "Playfair Cipher": ("Playfair Cipher", ("warn", "Educational only"),
                        "Encrypts letter pairs using a 5×5 square built from a keyword. I and J share a cell.",
                        ["Output is letters only; filler letters (X/Q) may be inserted.",
                         "Decrypted text can contain those filler letters."]),
    "Hill Cipher": ("Hill Cipher", ("warn", "Educational only"),
                    "Multiplies letter pairs by a 2×2 key matrix modulo 26. The determinant must be coprime "
                    "with 26 so the matrix can be inverted.",
                    ["Key: four integers a,b,c,d, e.g. 3,3,2,5.", "An odd number of letters is padded with X."]),
    "AES-GCM": ("AES-256-GCM", ("ok", "Authenticated encryption"),
                "Encrypts with AES-256 in GCM mode. The key is derived from your password with PBKDF2-HMAC-SHA256 "
                "(600,000 iterations) and a random salt; every message uses a fresh random nonce.",
                ["Output = Base64(salt ‖ nonce ‖ ciphertext ‖ tag).",
                 "The GCM tag verifies integrity: a wrong password or any modification makes decryption fail.",
                 "Security depends on the strength of your password."]),
    "RSA": ("RSA-2048 · OAEP", ("ok", "Public-key encryption"),
            "Encrypt with the recipient's public key; only the matching private key can decrypt. Uses OAEP "
            "padding with SHA-256.",
            [f"Maximum message size: {services.RSA_MAX_BYTES} bytes (RSA-2048 limit). Use AES-GCM for longer text.",
             "Private keys are saved encrypted with your passphrase and are kept in memory only while loaded.",
             "A lost key or passphrase cannot be recovered."]),
}


@dataclass(frozen=True)
class OperationContext:
    mode: str
    algorithm: str
    operation: str
    key_context: object
    input_text: str


class StudioPage(Page):
    key = "studio"
    title = "Encryption Studio"
    subtitle = "Classical ciphers, AES-GCM and RSA in one workspace"

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self.mode = tk.StringVar(value="Classical")
        self.algorithm = tk.StringVar(value="Caesar Cipher")
        self.operation = tk.StringVar(value="Encrypt")
        self.key_var = tk.StringVar(value="3")
        self._busy = False
        self._active_context = None
        self._display_epoch = 0
        self._recent_job = None
        self.grid_columnconfigure(0, weight=3, uniform="st")
        self.grid_columnconfigure(1, weight=1, uniform="st")
        self.grid_rowconfigure(1, weight=1)
        self._build_tabs()
        self._build_workspace()
        self._build_side()
        self._on_mode()

    # ── layout ───────────────────────────────────────────────────────────────
    def _build_tabs(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        self.tabs = make_segmented(bar, ["Classical", "AES-GCM", "RSA"], self.mode, lambda _v: self._on_mode(), height=42)
        self.tabs.pack(side="left")
        self.rating = Chip(bar, "", "neutral")
        self.rating.pack(side="right")

    def _build_workspace(self):
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(4, weight=1)

        cfg = Card(left, "Configuration", "key")
        cfg.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        cfg.body.grid_columnconfigure(0, weight=1)
        self.cfg_frames = {
            "Classical": self._build_classical(cfg.body),
            "AES-GCM": self._build_aes(cfg.body),
            "RSA": self._build_rsa(cfg.body),
        }

        self.banner = Banner(left)
        self.banner.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.banner.hide()

        io = ctk.CTkFrame(left, fg_color="transparent")
        io.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        io.grid_columnconfigure((0, 1), weight=1, uniform="io")
        self.input = TextPanel(io, "Plaintext", th.EMERALD, "file", height=150)
        self.input.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        self.output = TextPanel(io, "Ciphertext", th.TEAL, "lock", readonly=True, height=150)
        self.output.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        self.input.box.bind("<KeyRelease>", lambda e: self._on_input_key())
        self.input.box.bind("<Control-Return>", lambda e: (self._execute(), "break")[1])

        act = ctk.CTkFrame(left, fg_color="transparent")
        act.grid(row=3, column=0, sticky="ew", pady=(0, 10))
        self.run_btn = Button(act, "Execute", self._execute, kind="primary", icon="bolt", height=42)
        self.run_btn.pack(side="left", padx=(0, 8))
        self.copy_btn = Button(act, "Copy output", self._copy, icon="copy", height=42)
        self.copy_btn.pack(side="left", padx=(0, 8))
        self.export_btn = Button(act, "Export", self._export, icon="download", height=42)
        self.export_btn.pack(side="left", padx=(0, 8))
        self.clear_btn = Button(act, "Clear", self._clear, kind="danger", icon="x", height=42)
        self.clear_btn.pack(side="left")
        ctk.CTkLabel(act, text="Ctrl + Enter to run", font=T.font(12), text_color=th.FAINT).pack(side="right")

        self.recent = Card(left, "Recent in this mode", "clock")
        self.recent.grid(row=4, column=0, sticky="nsew")
        self.recent_list = ctk.CTkFrame(self.recent.body, fg_color="transparent")
        self.recent_list.pack(fill="both", expand=True)
        self.recent_list.pack_propagate(False)
        self.recent_list.bind("<Configure>", lambda e: self._schedule_recent())

    def _build_classical(self, parent):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid_columnconfigure((0, 1, 2), weight=1, uniform="cc")
        eyebrow(f, "Algorithm").grid(row=0, column=0, sticky="w", pady=(0, 5))
        eyebrow(f, "Operation").grid(row=0, column=1, sticky="w", pady=(0, 5), padx=12)
        eyebrow(f, "Key / parameters").grid(row=0, column=2, sticky="w", pady=(0, 5))
        self.algo_menu = make_option(f, services.CLASSICAL, self.algorithm, lambda _v: self._on_algo())
        self.algo_menu.grid(row=1, column=0, sticky="ew")
        self.operation_control = make_segmented(f, ["Encrypt", "Decrypt"], self.operation, lambda _v: self._on_op())
        self.operation_control.grid(
            row=1, column=1, sticky="ew", padx=12)
        self.key_entry = make_entry(f, self.key_var, "Enter cipher key", mono=True)
        self.key_entry.grid(row=1, column=2, sticky="ew")
        self.key_hint = ctk.CTkLabel(f, text="", font=T.font(12), text_color=th.MUTED, anchor="w")
        self.key_hint.grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        return f

    def _build_aes(self, parent):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid_columnconfigure((0, 1, 2), weight=1, uniform="ca")
        eyebrow(f, "Operation").grid(row=0, column=0, sticky="w", pady=(0, 5))
        eyebrow(f, "Encryption password").grid(row=0, column=1, columnspan=2, sticky="w", pady=(0, 5), padx=12)
        make_segmented(f, ["Encrypt", "Decrypt"], self.operation, lambda _v: self._on_op()).grid(row=1, column=0, sticky="ew")
        self.aes_pw = SecretEntry(f, "Password used to derive the AES-256 key")
        self.aes_pw.grid(row=1, column=1, columnspan=2, sticky="ew", padx=(12, 0))
        self.aes_pw.bind_return(self._execute)
        ctk.CTkLabel(f, text="The password is never stored. Decryption needs the same password and the exact ciphertext.",
                     font=T.font(12), text_color=th.MUTED, anchor="w").grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        return f

    def _build_rsa(self, parent):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid_columnconfigure((0, 1, 2), weight=1, uniform="cr")
        eyebrow(f, "Operation").grid(row=0, column=0, sticky="w", pady=(0, 5))
        eyebrow(f, "Private key passphrase (for generating / loading keys)").grid(
            row=0, column=1, columnspan=2, sticky="w", pady=(0, 5), padx=12)
        make_segmented(f, ["Encrypt", "Decrypt"], self.operation, lambda _v: self._on_op()).grid(row=1, column=0, sticky="ew")
        self.rsa_pass = SecretEntry(f, "Passphrase that protects the private key file")
        self.rsa_pass.grid(row=1, column=1, columnspan=2, sticky="ew", padx=(12, 0))

        btns = ctk.CTkFrame(f, fg_color="transparent")
        btns.grid(row=2, column=0, columnspan=3, sticky="w", pady=(12, 0))
        self.rsa_generate_btn = Button(btns, "Generate key pair", self._rsa_generate, icon="key", height=38, parent_bg=th.SURFACE)
        self.rsa_generate_btn.pack(side="left", padx=(0, 8))
        self.rsa_load_public_btn = Button(btns, "Load public key", self._rsa_load_public, icon="file", height=38, parent_bg=th.SURFACE)
        self.rsa_load_public_btn.pack(side="left", padx=(0, 8))
        self.rsa_load_private_btn = Button(btns, "Load private key", self._rsa_load_private, icon="lock", height=38, parent_bg=th.SURFACE)
        self.rsa_load_private_btn.pack(side="left", padx=(0, 8))
        self.rsa_clear_btn = Button(btns, "Unload keys", self._rsa_clear_keys, kind="ghost", icon="x", height=38, parent_bg=th.SURFACE)
        self.rsa_clear_btn.pack(side="left")

        status = ctk.CTkFrame(f, fg_color="transparent")
        status.grid(row=3, column=0, columnspan=3, sticky="w", pady=(10, 0))
        self.pub_chip = Chip(status, "No public key", "neutral")
        self.pub_chip.pack(side="left", padx=(0, 8))
        self.priv_chip = Chip(status, "No private key", "neutral")
        self.priv_chip.pack(side="left", padx=(0, 12))
        self.fp_label = ctk.CTkLabel(status, text="", font=T.font(12, mono=True), text_color=th.MUTED)
        self.fp_label.pack(side="left")
        return f

    def _build_side(self):
        side = ctk.CTkFrame(self, fg_color="transparent")
        side.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        side.grid_columnconfigure(0, weight=1)

        about = Card(side, "About this algorithm", "info", th.TEAL)
        about.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.about_title = ctk.CTkLabel(about.body, text="", font=T.font(17, True), text_color=th.TEXT, anchor="w")
        self.about_title.pack(fill="x")
        self.about_desc = ctk.CTkLabel(about.body, text="", font=T.font(13), text_color=th.TEXT_SOFT, anchor="w",
                                       justify="left", wraplength=300)
        self.about_desc.pack(fill="x", pady=(8, 8))
        self.about_tips = ctk.CTkFrame(about.body, fg_color="transparent")
        self.about_tips.pack(fill="x")
        about.body.bind("<Configure>", lambda e: self._wrap(e.width))

        res = Card(side, "Last result", "bolt", th.AMBER)
        res.grid(row=1, column=0, sticky="ew")
        res.body.grid_columnconfigure(1, weight=1)
        self.res_vals = {}
        for i, name in enumerate(("Execution time", "Output size", "History")):
            ctk.CTkLabel(res.body, text=name, font=T.font(12), text_color=th.MUTED, anchor="w").grid(row=i, column=0, sticky="w", pady=4)
            lab = ctk.CTkLabel(res.body, text="—", font=T.font(13, True), text_color=th.TEXT, anchor="e")
            lab.grid(row=i, column=1, sticky="e", pady=4)
            self.res_vals[name] = lab

    def _wrap(self, width):
        w = max(160, int(width / T.scale) - 8)
        self.about_desc.configure(wraplength=w)
        for lab in self.about_tips.winfo_children():
            for c in lab.winfo_children():
                if isinstance(c, ctk.CTkLabel) and c.cget("text"):
                    c.configure(wraplength=w - 26)

    # ── mode / algorithm state ───────────────────────────────────────────────
    def _current_key(self):
        return self.algorithm.get() if self.mode.get() == "Classical" else self.mode.get()

    def _on_mode(self):
        if self._busy:
            self._restore_operation_context()
            return
        mode = self.mode.get()
        for name, frame in self.cfg_frames.items():
            if name == mode:
                frame.grid(row=0, column=0, sticky="ew")
            else:
                frame.grid_remove()
        self.banner.hide()
        if mode == "Classical":
            self._update_key_hint()
        self._refresh_about()
        self._on_op()
        self._rsa_status()
        self._schedule_recent()

    def _on_algo(self):
        if self._busy:
            self._restore_operation_context()
            return
        self._update_key_hint()
        self._refresh_about()
        self._schedule_recent()

    def _on_op(self):
        if self._busy:
            self._restore_operation_context()
            return
        enc = self.operation.get() == "Encrypt"
        mode = self.mode.get()
        if mode == "Classical":
            a, b = ("Plaintext", "Ciphertext") if enc else ("Ciphertext", "Plaintext")
        elif mode == "AES-GCM":
            a, b = ("Plaintext", "Ciphertext (Base64)") if enc else ("Ciphertext (Base64)", "Plaintext")
        else:
            a, b = ("Plaintext (max 190 bytes)", "Ciphertext (Base64)") if enc else ("Ciphertext (Base64)", "Plaintext")
        self.input.title_label.configure(text=a)
        self.output.title_label.configure(text=b)
        self._on_input_key()

    def _on_input_key(self):
        n = len(self.input.get())
        if self.mode.get() == "RSA" and self.operation.get() == "Encrypt":
            size = len(self.input.get().encode("utf-8"))
            over = size > services.RSA_MAX_BYTES
            self.input.counter.configure(text=f"{size} / {services.RSA_MAX_BYTES} bytes",
                                         text_color=th.RED if over else th.FAINT)
        else:
            self.input.counter.configure(text=f"{n} chars", text_color=th.FAINT)

    def _update_key_hint(self):
        algo = self.algorithm.get()
        placeholder, hint = KEY_HINTS[algo]
        self.key_hint.configure(text=hint)
        self.key_entry.configure(placeholder_text=placeholder)
        cur = self.key_var.get().strip()
        if algo == "Caesar Cipher" and not cur:
            self.key_var.set("3")
        elif algo != "Caesar Cipher" and cur == "3":
            self.key_var.set("")

    def _refresh_about(self):
        title, (kind, label), desc, tips = ABOUT[self._current_key()]
        self.about_title.configure(text=title)
        self.about_desc.configure(text=desc)
        self.rating.set(label, kind)
        for w in self.about_tips.winfo_children():
            w.destroy()
        for tip in tips:
            row = ctk.CTkFrame(self.about_tips, fg_color="transparent")
            row.pack(fill="x", pady=3)
            Dot(row, th.EMERALD_DIM, bg=th.SURFACE, size=6).pack(side="left", anchor="n", padx=(0, 10), pady=6)
            ctk.CTkLabel(row, text=tip, font=T.font(12), text_color=th.MUTED, anchor="w", justify="left",
                         wraplength=240).pack(side="left", fill="x", expand=True)

    # ── execute ──────────────────────────────────────────────────────────────
    def _set_busy(self, busy):
        self._busy = busy
        self.run_btn.set_text("Working…" if busy else "Execute")
        self.run_btn.set_disabled(busy)
        for widget in (self.tabs, self.algo_menu, self.operation_control, self.key_entry,
                       self.input.box, self.aes_pw.entry, self.rsa_pass.entry):
            widget.configure(state="disabled" if busy else "normal")
        for button in (self.copy_btn, self.export_btn, self.rsa_generate_btn,
                       self.rsa_load_public_btn, self.rsa_load_private_btn, self.rsa_clear_btn):
            button.set_disabled(busy)
        if not busy:
            self._active_context = None

    def _restore_operation_context(self):
        context = self._active_context
        if context is None:
            return
        self.mode.set(context.mode)
        self.algorithm.set(context.algorithm)
        self.operation.set(context.operation)
        if context.mode == "Classical":
            self.key_var.set(context.key_context)

    def _execute(self):
        if self._busy or self.app._closing:
            return
        self.banner.hide()
        mode, op = self.mode.get(), self.operation.get()
        text = self.input.get()
        try:
            if not text:
                raise ValueError("Enter text to encrypt." if op == "Encrypt" else "Paste the ciphertext to decrypt.")
            algorithm = self.algorithm.get() if mode == "Classical" else mode
            if mode == "Classical":
                key_context = self.key_var.get()
                job = lambda: services.run_classical(algorithm, op, text, key_context)
            if mode == "AES-GCM":
                pw = self.aes_pw.get()
                if not pw:
                    raise ValueError("Enter an encryption password.")
                key_context = pw
                job = lambda: services.run_aes(op, text, pw)
            elif mode == "RSA":
                key_context = self.app.rsa_keys.snapshot()
                job = lambda: services.run_rsa(op, text, key_context)
        except Exception as exc:
            self._fail(exc)
            return
        context = OperationContext(mode, algorithm, op, key_context, text)
        epoch = self._display_epoch
        self._active_context = context
        self._set_busy(True)
        accepted = self.app.runner.run(
            job,
            lambda result: self._finish_operation(context, epoch, result),
            lambda exc: self._fail(exc, context, epoch),
        )
        if accepted is None:
            self._set_busy(False)

    def _finish_operation(self, context, epoch, res):
        self._set_busy(False)
        if epoch != self._display_epoch or self.app._closing:
            return
        self.output.set(res.output)
        self.res_vals["Execution time"].configure(text=f"{res.elapsed_ms:.2f} ms")
        self.res_vals["Output size"].configure(text=f"{len(res.output)} chars")
        self.res_vals["History"].configure(text="Saved" if res.recorded else "Not saved",
                                           text_color=th.EMERALD if res.recorded else th.AMBER)
        if not res.recorded:
            self.banner.show("warn", "The operation succeeded but could not be written to the history database.")
        self.app.notify(f"{context.algorithm} · {context.operation} completed in {res.elapsed_ms:.2f} ms")
        self.app.refresh_count()
        self._schedule_recent()

    def _fail(self, exc, context=None, epoch=None):
        self._set_busy(False)
        if (epoch is not None and epoch != self._display_epoch) or self.app._closing:
            return
        msg = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else f"Unexpected error: {exc}"
        self.banner.show("crit", msg)
        self.app.notify("Operation failed", "crit")

    # ── output actions ───────────────────────────────────────────────────────
    def _copy(self):
        text = self.output.get()
        if not text:
            self.banner.show("info", "Nothing to copy yet — run an operation first.")
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update()
        self.banner.hide()
        self.app.notify("Output copied to clipboard")

    def _export(self):
        text = self.output.get()
        if not text:
            self.banner.show("info", "Nothing to export yet — run an operation first.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text file", "*.txt")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as exc:
            self.banner.show("crit", f"Could not write the file: {exc}")
            return
        self.banner.hide()
        self.app.notify("Output exported")

    def _clear(self):
        self._display_epoch += 1
        was_busy = self._busy
        if was_busy:
            self.input.box.configure(state="normal")
        self.input.clear()
        if was_busy:
            self.input.box.configure(state="disabled")
        self.output.clear()
        self.banner.hide()
        for lab in self.res_vals.values():
            lab.configure(text="—", text_color=th.TEXT)
        self._on_input_key()
        self.app.notify("Workspace cleared")

    # ── RSA key management ───────────────────────────────────────────────────
    def _rsa_status(self):
        k = self.app.rsa_keys
        if k.public is not None:
            self.pub_chip.set(f"Public key · {k.public_source}", "ok")
            self.fp_label.configure(text=f"fingerprint {k.public_fingerprint}")
        else:
            self.pub_chip.set("No public key", "neutral")
            self.fp_label.configure(text="")
        if k.private is not None:
            self.priv_chip.set(f"Private key loaded · {k.private_source}", "ok")
        else:
            self.priv_chip.set("No private key", "neutral")

    def _rsa_generate(self):
        if self._busy or self.app._closing:
            return
        self.banner.hide()
        pw = self.rsa_pass.get()
        if not pw:
            self.banner.show("warn", "Enter a passphrase first — it protects the private key file.")
            return
        pub = filedialog.asksaveasfilename(title="Save PUBLIC key", defaultextension=".pem",
                                           initialfile="cryptoo_public.pem", filetypes=PEM_TYPES)
        if not pub:
            return
        priv = filedialog.asksaveasfilename(title="Save PRIVATE key (encrypted with your passphrase)",
                                            defaultextension=".pem", initialfile="cryptoo_private.pem",
                                            filetypes=PEM_TYPES)
        if not priv:
            return
        keys = self.app.rsa_keys
        self._set_busy(True)
        self.app.notify("Generating RSA-2048 key pair…", "info")

        def done(material):
            if self.app._closing:
                return
            self.app.rsa_keys.install_generated(material)
            self._set_busy(False)
            self.rsa_pass.clear()
            self._rsa_status()
            self.banner.show("ok", f"Key pair generated. The private key was saved encrypted to “{priv}”. "
                                   "Keep the passphrase safe — it cannot be recovered.")
            self.app.notify("RSA key pair generated")

        accepted = self.app.runner.run(lambda: keys.generate_files(pw, pub, priv), done, self._fail)
        if accepted is None:
            self._set_busy(False)

    def _rsa_load_public(self):
        if self._busy or self.app._closing:
            return
        self.banner.hide()
        path = filedialog.askopenfilename(title="Load PUBLIC key", filetypes=PEM_TYPES)
        if not path:
            return
        keys = self.app.rsa_keys
        self._set_busy(True)

        def done(public):
            if self.app._closing:
                return
            keys.install_public(public, path)
            self._set_busy(False)
            self._rsa_status()
            self.app.notify("Public key loaded")

        accepted = self.app.runner.run(lambda: keys.read_public(path), done, self._fail)
        if accepted is None:
            self._set_busy(False)

    def _rsa_load_private(self):
        if self._busy or self.app._closing:
            return
        self.banner.hide()
        pw = self.rsa_pass.get()
        if not pw:
            self.banner.show("warn", "Enter the private key's passphrase in the field above first.")
            return
        path = filedialog.askopenfilename(title="Load PRIVATE key", filetypes=PEM_TYPES)
        if not path:
            return
        keys = self.app.rsa_keys
        self._set_busy(True)

        def done(private):
            if self.app._closing:
                return
            keys.install_private(private, path)
            self._set_busy(False)
            self.rsa_pass.clear()
            self._rsa_status()
            self.app.notify("Private key loaded (kept in memory only)")

        accepted = self.app.runner.run(lambda: keys.read_private(path, pw), done, self._fail)
        if accepted is None:
            self._set_busy(False)

    def _rsa_clear_keys(self):
        if self._busy or self.app._closing:
            return
        self.app.rsa_keys.clear()
        self._rsa_status()
        self.app.notify("Keys unloaded from memory")

    # ── recent operations list ───────────────────────────────────────────────
    def _schedule_recent(self):
        if self._recent_job:
            try:
                self.after_cancel(self._recent_job)
            except Exception:
                pass
        self._recent_job = self.after(60, self._render_recent)

    def _render_recent(self):
        self._recent_job = None
        mode = self.mode.get()
        names = services.CLASSICAL if mode == "Classical" else [mode]
        self.recent.title_label.configure(text=f"Recent {mode if mode != 'Classical' else 'classical'} operations")
        for w in self.recent_list.winfo_children():
            w.destroy()
        try:
            rows = [r for r in db.get_history(80) if r[1] in names]
        except Exception:
            rows = []
        if not rows:
            ctk.CTkLabel(self.recent_list, text="Nothing here yet — run an operation and it will appear.",
                         font=T.font(12), text_color=th.FAINT).pack(expand=True)
            return
        fit = max(1, self.recent_list.winfo_height() // T.px(34))
        for rid, algo, op, inp, out, stamp, ms in rows[:fit]:
            row = ctk.CTkFrame(self.recent_list, fg_color="transparent")
            row.pack(fill="x", pady=2)
            row.grid_columnconfigure(2, weight=1)
            Dot(row, th.algo_color(algo), bg=th.SURFACE).grid(row=0, column=0, padx=(2, 10))
            ctk.CTkLabel(row, text=f"{algo} · {op}", font=T.font(12, True), text_color=th.TEXT, anchor="w",
                         width=T.px(190)).grid(row=0, column=1, sticky="w")
            prev = " ".join(str(out).split())
            prev = prev if len(prev) <= 60 else prev[:59] + "…"
            ctk.CTkLabel(row, text=prev, font=T.font(12, mono=True), text_color=th.MUTED, anchor="w").grid(
                row=0, column=2, sticky="w")
            ctk.CTkLabel(row, text=f"{ms:.2f} ms", font=T.font(11), text_color=th.FAINT, width=T.px(70),
                         anchor="e").grid(row=0, column=3)
            ctk.CTkLabel(row, text=services.time_ago(stamp), font=T.font(11), text_color=th.FAINT, width=T.px(70),
                         anchor="e").grid(row=0, column=4)

    def on_show(self):
        self._schedule_recent()
        self.input.focus()
