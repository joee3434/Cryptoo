
import os
import base64

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def aes_encrypt(plaintext, password):
    if not plaintext:
        raise ValueError("Enter text to encrypt.")

    if not password:
        raise ValueError("Enter an encryption password.")

    # Generate a random 16-byte salt
    salt = os.urandom(16)

    # Derive a 256-bit encryption key from the password
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes

    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=600000,
    )

    key = kdf.derive(password.encode("utf-8"))

    # Generate a random 12-byte nonce
    nonce = os.urandom(12)

    # Encrypt and authenticate the message
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(
        nonce,
        plaintext.encode("utf-8"),
        None
    )

    # Store salt + nonce + ciphertext in Base64
    result = salt + nonce + ciphertext

    return base64.b64encode(result).decode("utf-8")


def aes_decrypt(encrypted_text, password):
    if not encrypted_text or not password:
        raise ValueError("Encrypted text and password are required.")

    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes

    try:
        data = base64.b64decode(encrypted_text, validate=True)

        salt = data[:16]
        nonce = data[16:28]
        ciphertext = data[28:]

        if len(salt) != 16 or len(nonce) != 12 or len(ciphertext) < 16:
            raise ValueError("Invalid encrypted data.")

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=600000,
        )

        key = kdf.derive(password.encode("utf-8"))

        aesgcm = AESGCM(key)
        plaintext = aesgcm.decrypt(nonce, ciphertext, None)

        return plaintext.decode("utf-8")

    except Exception as error:
        raise ValueError(
            "Decryption failed. Check the password or encrypted data."
        ) from error

# =========================
# RSA - Public Key Encryption
# =========================

import base64

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.serialization import (
    load_pem_public_key,
    load_pem_private_key,
)

RSA_MIN_KEY_SIZE = 2048
OAEP_SHA256_DIGEST_SIZE = 32


def validate_rsa_public_key(public_key):
    if not isinstance(public_key, rsa.RSAPublicKey):
        raise ValueError("Unsupported public key type. Select an RSA public key.")
    if public_key.key_size < RSA_MIN_KEY_SIZE:
        raise ValueError(f"RSA keys must be at least {RSA_MIN_KEY_SIZE} bits.")
    return public_key


def validate_rsa_private_key(private_key):
    if not isinstance(private_key, rsa.RSAPrivateKey):
        raise ValueError("Unsupported private key type. Select an RSA private key.")
    if private_key.key_size < RSA_MIN_KEY_SIZE:
        raise ValueError(f"RSA keys must be at least {RSA_MIN_KEY_SIZE} bits.")
    return private_key


def rsa_keys_match(public_key, private_key):
    validate_rsa_public_key(public_key)
    validate_rsa_private_key(private_key)
    return public_key.public_numbers() == private_key.public_key().public_numbers()


def rsa_oaep_sha256_max_plaintext_bytes(key):
    if isinstance(key, rsa.RSAPublicKey):
        validate_rsa_public_key(key)
    elif isinstance(key, rsa.RSAPrivateKey):
        validate_rsa_private_key(key)
    else:
        raise ValueError("Unsupported RSA key type.")
    return (key.key_size + 7) // 8 - 2 * OAEP_SHA256_DIGEST_SIZE - 2


def rsa_generate_keys():
    """Generate a new RSA public/private key pair."""

    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    public_key = private_key.public_key()

    return public_key, private_key


def rsa_save_public_key(public_key, file_path):
    """Save the public key in PEM format."""

    validate_rsa_public_key(public_key)

    pem_data = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    with open(file_path, "wb") as file:
        file.write(pem_data)


def rsa_save_private_key(private_key, file_path, password):
    """Save the private key encrypted with a password."""

    validate_rsa_private_key(private_key)

    if not password:
        raise ValueError("A password is required.")

    pem_data = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(
            password.encode("utf-8")
        ),
    )

    with open(file_path, "wb") as file:
        file.write(pem_data)


def rsa_load_public_key(file_path):
    """Load a public key from a PEM file."""

    try:
        with open(file_path, "rb") as file:
            key = load_pem_public_key(file.read())
    except Exception as error:
        raise ValueError("Invalid RSA public-key PEM file.") from error
    return validate_rsa_public_key(key)


def rsa_load_private_key(file_path, password):
    """Load a password-protected private key."""

    if not password:
        raise ValueError("A password is required.")

    try:
        with open(file_path, "rb") as file:
            key = load_pem_private_key(
                file.read(),
                password=password.encode("utf-8"),
            )
    except Exception as error:
        raise ValueError("Invalid RSA private-key PEM file or incorrect passphrase.") from error
    return validate_rsa_private_key(key)


def rsa_encrypt(plaintext, public_key):
    """Encrypt text using the recipient's public key."""

    validate_rsa_public_key(public_key)

    if not plaintext:
        raise ValueError("Enter text to encrypt.")

    capacity = rsa_oaep_sha256_max_plaintext_bytes(public_key)
    message_size = len(plaintext.encode("utf-8"))
    if message_size > capacity:
        raise ValueError(f"Message is {message_size} bytes; this RSA key can encrypt at most {capacity} bytes with OAEP-SHA256.")

    encrypted = public_key.encrypt(
        plaintext.encode("utf-8"),
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )

    return base64.b64encode(encrypted).decode("utf-8")


def rsa_decrypt(encrypted_text, private_key):
    """Decrypt text using the matching private key."""

    validate_rsa_private_key(private_key)

    if not encrypted_text:
        raise ValueError("Enter encrypted text.")

    try:
        encrypted_data = base64.b64decode(
            encrypted_text,
            validate=True,
        )

        decrypted = private_key.decrypt(
            encrypted_data,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )

        return decrypted.decode("utf-8")

    except Exception as error:
        raise ValueError(
            "RSA decryption failed. Check the key or encrypted data."
        ) from error

# =========================
# SHA-256 Hashing
# =========================

import hashlib
import hmac


def sha256_hash(text):
    """Generate a SHA-256 hash for text."""

    if not text:
        raise ValueError("Enter text to hash.")

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


def verify_hash(text, expected_hash):
    """Verify text against an expected SHA-256 hash."""

    if not text or not expected_hash:
        raise ValueError("Text and hash are required.")

    actual_hash = sha256_hash(text)

    return hmac.compare_digest(
        actual_hash.lower(),
        expected_hash.lower()
    )
