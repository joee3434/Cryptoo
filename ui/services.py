"""Backend facade for the dashboard.

Thin layer over the existing modules (crypto_engine, modern_crypto, database,
ai.predict). It adds validation, timing, history recording, statistics and a
small background-task runner - it does NOT reimplement any cryptography.
"""
import hashlib
import importlib.util
import os
import queue
import re
import logging
import threading
import time
import traceback
from dataclasses import dataclass
from datetime import datetime, timedelta

import database as db
from ai import predict as ai_predict
from crypto_engine import encrypt_text, decrypt_text

try:  # modern crypto needs the `cryptography` package
    import modern_crypto as mc
    MODERN_ERROR = None
except Exception as exc:  # pragma: no cover - depends on the environment
    mc = None
    MODERN_ERROR = str(exc)

CLASSICAL = ["Caesar Cipher", "Vigenère Cipher", "Playfair Cipher", "Hill Cipher"]
ALL_ALGORITHMS = CLASSICAL + ["AES-GCM", "RSA", "SHA-256"]
RSA_MAX_BYTES = 190          # RSA-2048 with OAEP/SHA-256: 256 - 2*32 - 2
HEX64 = re.compile(r"^[0-9a-fA-F]{64}$")
logger = logging.getLogger(__name__)


class OpResult:
    def __init__(self, output, elapsed_ms, recorded=True):
        self.output, self.elapsed_ms, self.recorded = output, elapsed_ms, recorded


# ── History recording ────────────────────────────────────────────────────────
def hidden(text, what="plaintext"):
    return f"[{what} hidden · {len(text)} chars]"


def record(algorithm, operation, input_text, output_text, elapsed_ms):
    """Write to the SQLite history; never let a DB problem break an operation."""
    try:
        db.add_record(algorithm, operation, input_text, output_text, elapsed_ms)
        return True
    except Exception as exc:
        # Do not include exception text, since database errors can contain SQL
        # parameters or user data. The exception class is useful diagnostics.
        logger.warning("History write failed (%s)", type(exc).__name__)
        return False


def _timed(fn, *args):
    start = time.perf_counter()
    out = fn(*args)
    return out, (time.perf_counter() - start) * 1000


# ── Classical ciphers ────────────────────────────────────────────────────────
def run_classical(algorithm, operation, text, key):
    if not text.strip():
        raise ValueError("Enter a message or ciphertext first.")
    fn = encrypt_text if operation == "Encrypt" else decrypt_text
    out, ms = _timed(fn, algorithm, text.strip(), key.strip())
    return OpResult(out, ms, record(algorithm, operation, text.strip(), out, ms))


# ── AES-GCM ──────────────────────────────────────────────────────────────────
def _need_modern():
    if mc is None:
        raise RuntimeError(f"Modern cryptography module unavailable: {MODERN_ERROR}")


def run_aes(operation, text, password):
    _need_modern()
    if operation == "Encrypt":
        out, ms = _timed(mc.aes_encrypt, text, password)
        return OpResult(out, ms, record("AES-GCM", "Encrypt", hidden(text), out, ms))
    cipher = "".join(text.split())          # tolerate wrapped / padded copy-paste
    out, ms = _timed(mc.aes_decrypt, cipher, password)
    return OpResult(out, ms, record("AES-GCM", "Decrypt", cipher, hidden(out), ms))


# ── RSA ──────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class RsaKeySnapshot:
    """Immutable references to a key selection for one operation."""
    public: object = None
    private: object = None


class RsaKeys:
    """Holds the RSA keys currently loaded in memory (never displayed or logged)."""

    def __init__(self):
        self.public = None
        self.private = None
        self.public_source = ""
        self.private_source = ""

    @staticmethod
    def fingerprint(public_key):
        from cryptography.hazmat.primitives import serialization
        der = public_key.public_bytes(serialization.Encoding.DER,
                                      serialization.PublicFormat.SubjectPublicKeyInfo)
        h = hashlib.sha256(der).hexdigest()[:16].upper()
        return ":".join(h[i:i + 4] for i in range(0, 16, 4))

    @property
    def public_fingerprint(self):
        return self.fingerprint(self.public) if self.public is not None else ""

    def clear(self):
        self.public = self.private = None
        self.public_source = self.private_source = ""

    def snapshot(self):
        return RsaKeySnapshot(self.public, self.private)

    @staticmethod
    def generate_files(passphrase, public_path, private_path):
        """Generate and save a pair without mutating the live key manager."""
        _need_modern()
        if not passphrase:
            raise ValueError("Enter a passphrase to protect the private key.")
        if os.path.abspath(public_path) == os.path.abspath(private_path):
            raise ValueError("Public and private key files must be different files.")
        pub, priv = mc.rsa_generate_keys()
        mc.rsa_save_private_key(priv, private_path, passphrase)
        try:
            os.chmod(private_path, 0o600)
        except OSError:
            pass
        mc.rsa_save_public_key(pub, public_path)
        return pub, priv, os.path.basename(public_path), os.path.basename(private_path)

    @staticmethod
    def _require_matching_pair(public, private):
        if public is not None and private is not None and not mc.rsa_keys_match(public, private):
            raise ValueError("The selected RSA public and private keys do not match. Unload the current keys before replacing the pair.")

    def read_public(self, path):
        _need_modern()
        try:
            public = mc.rsa_load_public_key(path)
            self._require_matching_pair(public, self.private)
            return public
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("Could not read a supported RSA public key from that PEM file.") from exc

    def read_private(self, path, passphrase):
        _need_modern()
        try:
            private = mc.rsa_load_private_key(path, passphrase)
            self._require_matching_pair(self.public, private)
            return private
        except ValueError as exc:
            message = str(exc).lower()
            if any(part in message for part in ("do not match", "unsupported", "at least")):
                raise
            raise ValueError("Could not load the private key: wrong passphrase or invalid/unsupported RSA key file.") from exc
        except Exception as exc:
            raise ValueError("Could not load the private key: wrong passphrase, invalid file, or unsupported key type.") from exc

    def install_generated(self, material):
        public, private, public_source, private_source = material
        self._require_matching_pair(public, private)
        self.public, self.private = public, private
        self.public_source, self.private_source = public_source, private_source

    def install_public(self, public, path):
        mc.validate_rsa_public_key(public)
        self._require_matching_pair(public, self.private)
        self.public = public
        self.public_source = os.path.basename(path)

    def install_private(self, private, path):
        mc.validate_rsa_private_key(private)
        derived_public = private.public_key()
        self._require_matching_pair(self.public, private)
        self.private = private
        self.private_source = os.path.basename(path)
        # A successfully loaded private key always supplies its own public half.
        self.public = derived_public
        self.public_source = "derived from private key"

    def generate(self, passphrase, public_path, private_path):
        """Create a 2048-bit pair, save both files (private key encrypted) and load them."""
        self.install_generated(self.generate_files(passphrase, public_path, private_path))

    def load_public(self, path):
        self.install_public(self.read_public(path), path)

    def load_private(self, path, passphrase):
        self.install_private(self.read_private(path, passphrase), path)


def run_rsa(operation, text, keys):
    _need_modern()
    if keys.public is not None:
        mc.validate_rsa_public_key(keys.public)
    if keys.private is not None:
        mc.validate_rsa_private_key(keys.private)
    RsaKeys._require_matching_pair(keys.public, keys.private)
    if operation == "Encrypt":
        if keys.public is None:
            raise ValueError("Load or generate a public key first.")
        size = len(text.encode("utf-8"))
        capacity = mc.rsa_oaep_sha256_max_plaintext_bytes(keys.public)
        if size > capacity:
            raise ValueError(
                f"Message is {size} bytes; RSA-{keys.public.key_size} (OAEP-SHA256) can encrypt at most "
                f"{capacity} bytes. Use AES-GCM for longer messages.")
        out, ms = _timed(mc.rsa_encrypt, text, keys.public)
        return OpResult(out, ms, record("RSA", "Encrypt", hidden(text), out, ms))
    if keys.private is None:
        raise ValueError("Load your private key first.")
    cipher = "".join(text.split())
    out, ms = _timed(mc.rsa_decrypt, cipher, keys.private)
    return OpResult(out, ms, record("RSA", "Decrypt", cipher, hidden(out), ms))


# ── SHA-256 (one-way hash; there is deliberately no "decrypt") ───────────────
def run_hash(text):
    _need_modern()
    digest, ms = _timed(mc.sha256_hash, text)
    return OpResult(digest, ms, record("SHA-256", "Hash", hidden(text, "input"), digest, ms))


def run_verify(text, expected):
    _need_modern()
    expected = expected.strip()
    if not HEX64.match(expected):
        raise ValueError("Expected hash must be exactly 64 hexadecimal characters (SHA-256).")
    ok, ms = _timed(mc.verify_hash, text, expected)
    record("SHA-256", "Verify", hidden(text, "input"), "MATCH" if ok else "MISMATCH", ms)
    return ok, ms


# ── AI password analyzer (never stored anywhere) ─────────────────────────────
LEVELS = ["Very Weak", "Weak", "Average", "Strong", "Very Strong"]


def analyze_password(password):
    if not password:
        raise ValueError("Enter a password first.")
    return ai_predict.predict_password_strength(password)


def password_checks(password):
    """Deterministic local checks shown next to the model output."""
    return [
        ("At least 12 characters", len(password) >= 12),
        ("Upper and lower case letters", any(c.isupper() for c in password) and any(c.islower() for c in password)),
        ("Contains a digit", any(c.isdigit() for c in password)),
        ("Contains a symbol", any(not c.isalnum() and not c.isspace() for c in password)),
        ("At least 8 different characters", len(set(password)) >= 8),
    ]


# ── Status & statistics for the dashboard ────────────────────────────────────
def module_status():
    mods = [{"name": "Classical ciphers", "icon": "lock", "kind": "ok", "state": "Online",
             "detail": "Caesar · Vigenère · Playfair · Hill"}]
    if mc is not None:
        mods.append({"name": "Modern cryptography", "icon": "shield", "kind": "ok", "state": "Online",
                     "detail": "AES-256-GCM · RSA-2048 OAEP"})
        mods.append({"name": "SHA-256 hashing", "icon": "hash", "kind": "ok", "state": "Online",
                     "detail": "One-way hash · constant-time verify"})
    else:
        mods.append({"name": "Modern cryptography", "icon": "shield", "kind": "crit", "state": "Offline",
                     "detail": MODERN_ERROR or "cryptography package missing"})
        mods.append({"name": "SHA-256 hashing", "icon": "hash", "kind": "crit", "state": "Offline",
                     "detail": "Requires modern_crypto"})
    libs = all(importlib.util.find_spec(m) for m in ("sklearn", "joblib"))
    if not ai_predict.model_available():
        mods.append({"name": "AI password analyzer", "icon": "cpu", "kind": "crit", "state": "Offline",
                     "detail": "Model file not found"})
    elif not libs:
        mods.append({"name": "AI password analyzer", "icon": "cpu", "kind": "crit", "state": "Offline",
                     "detail": "scikit-learn / joblib missing"})
    elif ai_predict.is_model_loaded():
        mods.append({"name": "AI password analyzer", "icon": "cpu", "kind": "ok", "state": "Loaded",
                     "detail": "Model in memory · local inference"})
    else:
        mods.append({"name": "AI password analyzer", "icon": "cpu", "kind": "ok", "state": "Ready",
                     "detail": "Model found · loads on first use"})
    return mods


def time_ago(stamp):
    try:
        delta = datetime.now() - datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return stamp or ""
    s = int(delta.total_seconds())
    if s < 60:
        return "just now"
    if s < 3600:
        return f"{s // 60}m ago"
    if s < 86400:
        return f"{s // 3600}h ago"
    return f"{s // 86400}d ago"


def overview_stats(days=30):
    """Everything the Overview page shows, straight from the SQLite history."""
    total = db.count_operations()
    by_algo = db.operations_by_algorithm()
    by_type = dict(db.operations_by_type())
    today = datetime.now().date()
    labels = [(today - timedelta(days=days - 1 - i)).strftime("%Y-%m-%d") for i in range(days)]
    index = {d: i for i, d in enumerate(labels)}
    series = {}
    daily = [0] * days
    for day, algo, n in db.operations_per_day(days):
        if day in index:
            series.setdefault(algo, [0] * days)[index[day]] += n
            daily[index[day]] += n
    return {
        "total": total,
        "by_algorithm": by_algo,
        "by_type": by_type,
        "days": labels,
        "series": series,
        "daily": daily,
        "last7": sum(daily[-7:]),
        "avg_ms": db.average_elapsed_ms(),
        "recent": db.get_history(8),
        "recent_ms": db.recent_elapsed(40),
        "algorithms_used": len({a for a, _ in by_algo if a in ALL_ALGORITHMS}),
    }


# ── Background task runner (keeps the UI responsive) ─────────────────────────
class AsyncRunner:
    """Run work off-thread and deliver callbacks only on the Tk thread.

    Shutdown rejects new work, suppresses pending UI callbacks, and waits
    asynchronously for started work to finish before notifying the owner. The
    application can therefore commit already-started history writes before it
    destroys Tk, then clear in-memory keys on the Tk thread.
    """

    def __init__(self, root):
        self.root = root
        self._q = queue.Queue()
        self._polling = False
        self._closing = False
        self._idle_notified = False
        self._on_idle = None
        self._lock = threading.Lock()
        self._active = 0
        self._next_id = 1

    @property
    def active_count(self):
        with self._lock:
            return self._active

    def run(self, fn, on_done, on_error=None):
        with self._lock:
            if self._closing:
                return None
            task_id = self._next_id
            self._next_id += 1
            self._active += 1

        def work():
            try:
                result, error = fn(), None
            except Exception as exc:  # delivered to the UI thread
                result, error = None, exc
            self._q.put((on_done, on_error, result, error))
            with self._lock:
                self._active -= 1

        thread = threading.Thread(target=work, daemon=True, name=f"cryptoo-task-{task_id}")
        try:
            thread.start()
        except Exception as exc:
            with self._lock:
                self._active -= 1
            self._q.put((on_done, on_error, None, exc))
        if not self._polling:
            self._polling = True
            self.root.after(0, self._poll)
        return task_id

    def _poll(self):
        try:
            while True:
                on_done, on_error, result, exc = self._q.get_nowait()
                if not self._closing:
                    callback = on_error if exc is not None else on_done
                    if callback is not None:
                        try:
                            callback(exc if exc is not None else result)
                        except Exception as callback_exc:
                            self._report_callback_exception(callback_exc)
        except queue.Empty:
            pass

        with self._lock:
            active = self._active
        if self._closing and active == 0 and self._q.empty():
            self._polling = False
            if not self._idle_notified:
                self._idle_notified = True
                callback, self._on_idle = self._on_idle, None
                if callback is not None:
                    callback()
            return
        if active or not self._q.empty() or self._closing:
            self.root.after(30, self._poll)
        else:
            self._polling = False

    def _report_callback_exception(self, exc):
        reporter = getattr(self.root, "report_callback_exception", None)
        if reporter is not None:
            reporter(type(exc), exc, exc.__traceback__)

    def shutdown(self, on_idle=None):
        with self._lock:
            if self._closing:
                return
            self._closing = True
            self._on_idle = on_idle
        if not self._polling:
            self._polling = True
            self.root.after(0, self._poll)

    def close(self):
        """Backward-compatible alias for beginning shutdown."""
        self.shutdown()
