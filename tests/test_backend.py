"""Backend + database tests (no GUI)."""
import base64
import importlib.util
import sqlite3
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import dsa, ec, ed25519, rsa

import crypto_engine as ce
import modern_crypto as mc
from ai.predict import predict_password_strength
from ui import services


# ── classical ciphers ────────────────────────────────────────────────────────
def test_caesar():
    assert ce.encrypt_text("Caesar Cipher", "Hello, World!", "3") == "Khoor, Zruog!"
    assert ce.decrypt_text("Caesar Cipher", "Khoor, Zruog!", "3") == "Hello, World!"


def test_vigenere():
    enc = ce.encrypt_text("Vigenère Cipher", "ATTACKATDAWN", "LEMON")
    assert enc == "LXFOPVEFRNHR"
    assert ce.decrypt_text("Vigenère Cipher", enc, "LEMON") == "ATTACKATDAWN"


def test_playfair():
    enc = ce.encrypt_text("Playfair Cipher", "HIDETHEGOLD", "PLAYFAIREXAMPLE")
    assert ce.decrypt_text("Playfair Cipher", enc, "PLAYFAIREXAMPLE").startswith("HIDETHEGOLD")


def test_hill():
    enc = ce.encrypt_text("Hill Cipher", "HELP", "3,3,2,5")
    assert enc == "HIAT"
    assert ce.decrypt_text("Hill Cipher", enc, "3,3,2,5") == "HELP"


def test_hill_invalid_key():
    with pytest.raises(ValueError):
        ce.encrypt_text("Hill Cipher", "HELP", "2,4,2,4")


@pytest.mark.parametrize("plaintext", ["HELLO", "HELLO!", "HeLLo!", "ABX", "X", "HELLO, WORL"])
def test_hill_odd_length_padding_roundtrips_exactly(plaintext):
    encrypted = ce.encrypt_text("Hill Cipher", plaintext, "3,3,2,5")
    assert sum(ch.isascii() and ch.isalpha() for ch in encrypted) % 2 == 0
    assert encrypted.endswith("~!")
    if plaintext == "HELLO":
        assert encrypted == "HIOZHN~!"
    assert ce.decrypt_text("Hill Cipher", encrypted, "3,3,2,5") == plaintext


@pytest.mark.parametrize("plaintext", ["hello world", "HELLO WORLD!", "ABCX", "ABCX~!", "AX~!", "AB~~"])
def test_hill_even_length_behavior_and_trailing_x(plaintext):
    encrypted = ce.encrypt_text("Hill Cipher", plaintext, "3,3,2,5")
    assert ce.decrypt_text("Hill Cipher", encrypted, "3,3,2,5") == plaintext


def test_hill_empty_and_invalid_ciphertext():
    assert ce.encrypt_text("Hill Cipher", "", "3,3,2,5") == ""
    assert ce.decrypt_text("Hill Cipher", "", "3,3,2,5") == ""
    with pytest.raises(ValueError, match="even number"):
        ce.decrypt_text("Hill Cipher", "ABC", "3,3,2,5")
    with pytest.raises(ValueError, match="first"):
        services.run_classical("Hill Cipher", "Encrypt", "  ", "3,3,2,5")


def test_hill_even_ciphertext_trailing_marker_punctuation_roundtrips():
    plaintext = "AB~!"
    encrypted = ce.encrypt_text("Hill Cipher", plaintext, "3,3,2,5")
    assert ce.decrypt_text("Hill Cipher", encrypted, "3,3,2,5") == plaintext
    assert ce.decrypt_text("Hill Cipher", "DF~", "3,3,2,5") == "AB~"  # pre-marker even ciphertext
    assert ce.decrypt_text("Hill Cipher", "DF~!", "3,3,2,5") == "AB~!"


# ── AES-GCM ──────────────────────────────────────────────────────────────────
def test_aes_roundtrip():
    c = mc.aes_encrypt("secret ünïcode", "pw")
    assert mc.aes_decrypt(c, "pw") == "secret ünïcode"


def test_aes_wrong_password_rejected():
    c = mc.aes_encrypt("secret", "right")
    with pytest.raises(ValueError):
        mc.aes_decrypt(c, "wrong")


def test_aes_tampered_ciphertext_rejected():
    raw = bytearray(base64.b64decode(mc.aes_encrypt("secret", "pw")))
    raw[-1] ^= 0x01
    with pytest.raises(ValueError):
        mc.aes_decrypt(base64.b64encode(bytes(raw)).decode(), "pw")


# ── RSA ──────────────────────────────────────────────────────────────────────
def test_rsa_generate_save_load_roundtrip(tmp_path):
    pub, priv = mc.rsa_generate_keys()
    pu, pr = str(tmp_path / "pub.pem"), str(tmp_path / "priv.pem")
    mc.rsa_save_public_key(pub, pu)
    mc.rsa_save_private_key(priv, pr, "pass")
    assert b"ENCRYPTED PRIVATE KEY" in open(pr, "rb").read()      # private key is protected
    c = mc.rsa_encrypt("hello rsa", mc.rsa_load_public_key(pu))
    assert mc.rsa_decrypt(c, mc.rsa_load_private_key(pr, "pass")) == "hello rsa"


def test_rsa_wrong_key_rejected():
    pub, _ = mc.rsa_generate_keys()
    _, other = mc.rsa_generate_keys()
    with pytest.raises(ValueError):
        mc.rsa_decrypt(mc.rsa_encrypt("x", pub), other)


def test_rsa_wrong_passphrase_rejected(tmp_path):
    _, priv = mc.rsa_generate_keys()
    p = str(tmp_path / "k.pem")
    mc.rsa_save_private_key(priv, p, "good")
    with pytest.raises(Exception):
        mc.rsa_load_private_key(p, "bad")


def test_rsa_service_size_limit_and_key_flow(tmp_path, tmpdb):
    keys = services.RsaKeys()
    keys.generate("pw", str(tmp_path / "a.pub"), str(tmp_path / "a.priv"))
    ok = services.run_rsa("Encrypt", "A" * services.RSA_MAX_BYTES, keys)
    assert services.run_rsa("Decrypt", ok.output, keys).output == "A" * services.RSA_MAX_BYTES
    with pytest.raises(ValueError, match="at most"):
        services.run_rsa("Encrypt", "A" * (services.RSA_MAX_BYTES + 1), keys)
    keys2 = services.RsaKeys()
    with pytest.raises(ValueError):
        keys2.load_private(str(tmp_path / "a.priv"), "wrong")
    keys2.load_private(str(tmp_path / "a.priv"), "pw")
    assert keys2.public is not None


@pytest.fixture(scope="module")
def rsa_keypairs():
    return {size: rsa.generate_private_key(public_exponent=65537, key_size=size)
            for size in (2048, 3072, 4096)}


@pytest.mark.parametrize("bits,capacity", [(2048, 190), (3072, 318), (4096, 446)])
def test_rsa_dynamic_oaep_boundaries(bits, capacity, rsa_keypairs, tmpdb):
    private = rsa_keypairs[bits]
    keys = services.RsaKeySnapshot(private.public_key(), private)
    assert mc.rsa_oaep_sha256_max_plaintext_bytes(private) == capacity
    plain = "A" * capacity
    encrypted = services.run_rsa("Encrypt", plain, keys).output
    assert services.run_rsa("Decrypt", encrypted, keys).output == plain
    with pytest.raises(ValueError, match=f"at most {capacity} bytes"):
        services.run_rsa("Encrypt", plain + "A", keys)


def test_rsa_utf8_capacity_uses_encoded_byte_length(rsa_keypairs, tmpdb):
    private = rsa_keypairs[2048]
    keys = services.RsaKeySnapshot(private.public_key(), private)
    exact = "€" * 63 + "A"  # 190 UTF-8 bytes
    encrypted = services.run_rsa("Encrypt", exact, keys).output
    assert services.run_rsa("Decrypt", encrypted, keys).output == exact
    with pytest.raises(ValueError, match="191 bytes"):
        services.run_rsa("Encrypt", "€" * 63 + "AB", keys)


def test_rsa_rejects_unsupported_and_too_small_key_types(tmp_path):
    manager = services.RsaKeys()
    private_keys = [
        ec.generate_private_key(ec.SECP256R1()),
        dsa.generate_private_key(key_size=2048),
        ed25519.Ed25519PrivateKey.generate(),
    ]
    for private in private_keys:
        public = private.public_key()
        with pytest.raises(ValueError, match="Unsupported public key type"):
            manager.install_public(public, "unsupported.pem")
        with pytest.raises(ValueError, match="Unsupported public key type"):
            mc.rsa_encrypt("x", public)
        with pytest.raises(ValueError, match="Unsupported private key type"):
            manager.install_private(private, "unsupported.pem")

    ec_private = private_keys[0]
    unsupported_public_path = tmp_path / "ec-public.pem"
    unsupported_public_path.write_bytes(ec_private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    with pytest.raises(ValueError, match="Unsupported public key type"):
        mc.rsa_load_public_key(str(unsupported_public_path))
    unsupported_private_path = tmp_path / "ec-private.pem"
    unsupported_private_path.write_bytes(ec_private.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(b"pass")))
    with pytest.raises(ValueError, match="Unsupported private key type"):
        mc.rsa_load_private_key(str(unsupported_private_path), "pass")

    small = rsa.generate_private_key(public_exponent=65537, key_size=1024)
    with pytest.raises(ValueError, match="at least 2048 bits"):
        manager.install_private(small, "small.pem")


def test_rsa_invalid_pem_and_wrong_passphrase_are_clear(tmp_path):
    public_file = tmp_path / "invalid-public.pem"
    private_file = tmp_path / "invalid-private.pem"
    public_file.write_bytes(b"not a PEM key")
    private_file.write_bytes(b"not a PEM key")
    with pytest.raises(ValueError, match="Invalid RSA public-key PEM"):
        mc.rsa_load_public_key(str(public_file))
    with pytest.raises(ValueError, match="Invalid RSA private-key PEM"):
        mc.rsa_load_private_key(str(private_file), "pass")


def test_rsa_key_pair_loading_order_and_replacement(tmp_path, rsa_keypairs):
    private_a, private_b = rsa_keypairs[2048], rsa_keypairs[3072]
    pub_a, pub_b = private_a.public_key(), private_b.public_key()
    pub_a_file, pub_b_file = tmp_path / "a.pub", tmp_path / "b.pub"
    priv_a_file, priv_b_file = tmp_path / "a.priv", tmp_path / "b.priv"
    mc.rsa_save_public_key(pub_a, str(pub_a_file))
    mc.rsa_save_public_key(pub_b, str(pub_b_file))
    mc.rsa_save_private_key(private_a, str(priv_a_file), "pass-a")
    mc.rsa_save_private_key(private_b, str(priv_b_file), "pass-b")

    public_first = services.RsaKeys()
    public_first.load_public(str(pub_a_file))
    with pytest.raises(ValueError, match="do not match"):
        public_first.load_private(str(priv_b_file), "pass-b")
    assert public_first.private is None
    public_first.load_private(str(priv_a_file), "pass-a")
    assert mc.rsa_keys_match(public_first.public, public_first.private)

    private_first = services.RsaKeys()
    private_first.load_private(str(priv_a_file), "pass-a")
    with pytest.raises(ValueError, match="do not match"):
        private_first.load_public(str(pub_b_file))
    assert mc.rsa_keys_match(private_first.public, private_first.private)
    private_first.load_public(str(pub_a_file))
    assert private_first.public_source == "a.pub"

    private_first.clear()
    private_first.load_public(str(pub_b_file))
    private_first.load_private(str(priv_b_file), "pass-b")
    assert mc.rsa_keys_match(private_first.public, private_first.private)
    assert private_first.public_source == "derived from private key"


def test_rsa_operations_reject_mismatched_and_missing_keys(rsa_keypairs, tmpdb):
    a, b = rsa_keypairs[2048], rsa_keypairs[3072]
    mismatched = services.RsaKeySnapshot(a.public_key(), b)
    for operation in ("Encrypt", "Decrypt"):
        with pytest.raises(ValueError, match="do not match"):
            services.run_rsa(operation, "payload", mismatched)
    with pytest.raises(ValueError, match="public key"):
        services.run_rsa("Encrypt", "payload", services.RsaKeySnapshot())
    with pytest.raises(ValueError, match="private key"):
        services.run_rsa("Decrypt", "cipher", services.RsaKeySnapshot(a.public_key(), None))


# ── SHA-256 ──────────────────────────────────────────────────────────────────
def test_sha256_known_vector_and_verify():
    assert mc.sha256_hash("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert mc.verify_hash("abc", "BA7816BF8F01CFEA414140DE5DAE2223B00361A396177A9CB410FF61F20015AD")
    assert not mc.verify_hash("abd", mc.sha256_hash("abc"))


def test_verify_service_rejects_non_hex(tmpdb):
    with pytest.raises(ValueError):
        services.run_verify("abc", "not-a-hash")


# ── AI ───────────────────────────────────────────────────────────────────────
def test_ai_prediction_shape_and_ordering():
    weak = predict_password_strength("abc")
    strong = predict_password_strength("Zx9!kLm#2pQr7$vT")
    assert set(weak) == {"level", "confidence"}
    assert 0 <= weak["confidence"] <= 100
    assert weak["level"] in services.LEVELS and strong["level"] in services.LEVELS
    assert services.LEVELS.index(strong["level"]) > services.LEVELS.index(weak["level"])


def test_ai_empty_password_rejected():
    with pytest.raises(ValueError):
        services.analyze_password("")


def test_ai_model_load_diagnostics_and_password_privacy(tmp_path, monkeypatch, tmpdb, caplog):
    from ai import predict
    import joblib

    count = tmpdb.count_operations()
    assert services.analyze_password("sensitive-password-value")
    assert tmpdb.count_operations() == count
    assert "sensitive-password-value" not in caplog.text

    monkeypatch.setattr(predict, "_MODEL", None)
    missing = tmp_path / "missing-model.pkl"
    monkeypatch.setattr(predict, "_resolve_model_path", lambda: str(missing))
    with pytest.raises(RuntimeError, match="model is missing"):
        predict.predict_password_strength("sensitive-password-value")

    corrupt = tmp_path / "corrupt-model.pkl"
    corrupt.write_bytes(b"not a valid joblib model")
    monkeypatch.setattr(predict, "_resolve_model_path", lambda: str(corrupt))
    with pytest.raises(RuntimeError, match="unreadable or incompatible"):
        predict.predict_password_strength("sensitive-password-value")

    incompatible = tmp_path / "incompatible-model.pkl"
    joblib.dump(object(), incompatible)
    monkeypatch.setattr(predict, "_resolve_model_path", lambda: str(incompatible))
    with pytest.raises(RuntimeError, match="expected prediction interface"):
        predict.predict_password_strength("sensitive-password-value")



# ── database ─────────────────────────────────────────────────────────────────
def test_database_add_get_clear(tmpdb):
    assert tmpdb.count_operations() == 0
    tmpdb.add_record("Caesar Cipher", "Encrypt", "a", "d", 0.5)
    tmpdb.add_record("AES-GCM", "Decrypt", "x", "y", 1.5)
    rows = tmpdb.get_history(10)
    assert len(rows) == 2 and rows[0][1] == "AES-GCM" and len(rows[0]) == 7
    assert tmpdb.count_operations() == 2
    assert dict(tmpdb.operations_by_algorithm()) == {"Caesar Cipher": 1, "AES-GCM": 1}
    assert len(tmpdb.search_history("Caesar")) == 1
    assert len(tmpdb.search_history("", None, "Decrypt")) == 1
    tmpdb.clear_history()
    assert tmpdb.count_operations() == 0


def test_existing_records_remain_after_reinit(tmpdb):
    tmpdb.add_record("Hill Cipher", "Encrypt", "HELP", "HIAT", 0.1)
    before = tmpdb.get_history(1)[0]
    tmpdb.init_db()                                   # re-running init must not wipe data
    assert tmpdb.count_operations() == 1
    assert tmpdb.get_history(1)[0] == before


def test_history_never_stores_secrets(tmpdb):
    services.run_aes("Encrypt", "TOP-SECRET-PLAINTEXT", "my-password-123")
    services.run_hash("TOP-SECRET-PLAINTEXT")
    blob = repr(tmpdb.get_history(10))
    assert "TOP-SECRET-PLAINTEXT" not in blob and "my-password-123" not in blob


def test_rsa_history_redacts_plaintext(tmpdb):
    public, private = mc.rsa_generate_keys()
    keys = services.RsaKeySnapshot(public, private)
    secret = "RSA-HISTORY-PLAINTEXT"
    cipher = services.run_rsa("Encrypt", secret, keys).output
    services.run_rsa("Decrypt", cipher, keys)
    history = repr(tmpdb.get_history(10))
    assert secret not in history
    assert "[plaintext hidden" in history


def test_classical_history_retains_compatibility_behavior(tmpdb):
    services.run_classical("Caesar Cipher", "Encrypt", "hello!", "3")
    row = tmpdb.get_history(1)[0]
    assert row[3] == "hello!"
    assert row[4] == "khoor!"


def test_history_search_filters_and_treats_query_as_data(tmpdb):
    tmpdb.add_record("Caesar Cipher", "Encrypt", "alpha", "delta", 1.0)
    tmpdb.add_record("RSA", "Decrypt", "cipher", "hidden", 2.0)
    assert [row[1] for row in tmpdb.search_history("alpha", algorithm="Caesar Cipher")] == ["Caesar Cipher"]
    assert [row[2] for row in tmpdb.search_history(operation="Decrypt")] == ["Decrypt"]
    assert tmpdb.search_history("%' OR 1=1 --") == []
    assert len(tmpdb.get_history(1)) == 1


def test_history_statistics_queries(tmpdb):
    tmpdb.add_record("Caesar Cipher", "Encrypt", "a", "d", 2.0)
    tmpdb.add_record("RSA", "Decrypt", "cipher", "hidden", 4.0)
    assert dict(tmpdb.operations_by_type()) == {"Encrypt": 1, "Decrypt": 1}
    assert tmpdb.average_elapsed_ms() == 3.0
    assert tmpdb.recent_elapsed(2) == [2.0, 4.0]
    assert tmpdb.distinct_algorithms() == ["Caesar Cipher", "RSA"]
    assert tmpdb.operations_per_day(30)


def test_baseline_schema_is_compatible_with_redesigned_database(tmp_path, monkeypatch):
    baseline_path = Path(__file__).resolve().parents[1] / "backups" / "pre_dashboard" / "database.py"
    spec = importlib.util.spec_from_file_location("baseline_database_for_test", baseline_path)
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    monkeypatch.setattr(baseline, "DB_NAME", str(tmp_path / "baseline.sqlite"))
    import database as current
    monkeypatch.setattr(current, "DB_NAME", str(tmp_path / "redesigned.sqlite"))
    baseline.init_db()
    current.init_db()

    def schema(module):
        with sqlite3.connect(module.DB_NAME) as con:
            return [(row[1], row[2], row[3], row[5]) for row in
                    con.execute("PRAGMA table_info(operations)")]

    assert schema(current) == schema(baseline) == [
        ("id", "INTEGER", 0, 1),
        ("algorithm", "TEXT", 1, 0),
        ("operation", "TEXT", 1, 0),
        ("input_text", "TEXT", 1, 0),
        ("output_text", "TEXT", 1, 0),
        ("created_at", "TEXT", 1, 0),
        ("elapsed_ms", "REAL", 1, 0),
    ]
    baseline.add_record("Hill Cipher", "Encrypt", "HELP", "HIAT", 0.25)
    with sqlite3.connect(baseline.DB_NAME) as con:
        old_row = con.execute("SELECT algorithm, operation, input_text, output_text, created_at, elapsed_ms FROM operations").fetchone()
    with sqlite3.connect(current.DB_NAME) as con:
        con.execute("INSERT INTO operations (algorithm, operation, input_text, output_text, created_at, elapsed_ms) VALUES (?, ?, ?, ?, ?, ?)", old_row)
    assert current.get_history(1)[0][1:] == old_row


def test_default_database_path_is_independent_of_working_directory(tmp_path, monkeypatch):
    import database
    expected = Path(database.__file__).resolve().parent / "cryptoo_history.db"
    monkeypatch.chdir(tmp_path)
    assert Path(database.DB_NAME) == expected


def test_history_write_error_logs_type_without_error_text(tmpdb, monkeypatch, caplog):
    secret_marker = "SENSITIVE-DB-ERROR-DETAIL"

    def fail(*args):
        raise sqlite3.OperationalError(secret_marker)

    monkeypatch.setattr(tmpdb, "add_record", fail)
    assert services.record("AES-GCM", "Encrypt", secret_marker, secret_marker, 1.0) is False
    assert "OperationalError" in caplog.text
    assert secret_marker not in caplog.text


def test_overview_stats_empty_and_filled(tmpdb):
    s = services.overview_stats()
    assert s["total"] == 0 and s["avg_ms"] is None and s["by_algorithm"] == []
    services.run_classical("Caesar Cipher", "Encrypt", "hello", "3")
    s = services.overview_stats()
    assert s["total"] == 1 and s["last7"] == 1 and s["daily"][-1] == 1
