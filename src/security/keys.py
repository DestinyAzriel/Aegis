"""
AegisRecover Cryptographic Key Lifecycle Manager.

Manages Ed25519 signing keys for audit checkpoints and case manifests:
- DPAPI protection at rest on Windows
- Key fingerprinting (Key IDs)
- Public key export for independent third-party verification
- Key rotation with historical key archive
- Passphrase-encrypted backup export (Argon2id + AES-256-GCM)
"""

from __future__ import annotations

import os
import sys
import json
import time
import hashlib
from pathlib import Path
from typing import Optional, Tuple, Dict, Any

from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.backends import default_backend

import struct
try:
    import argon2.low_level as argon2_low
    HAS_ARGON2 = True
except ImportError:
    HAS_ARGON2 = False

from src.util.security import (
    protect_secret_bytes,
    unprotect_secret_bytes,
    set_restricted_file_permissions,
)


def check_passphrase_strength(passphrase: str) -> bool:
    """Enforce minimum 12 characters with at least 3 distinct character classes."""
    if len(passphrase) < 12:
        raise ValueError("Passphrase must be at least 12 characters long.")
    has_upper = any(c.isupper() for c in passphrase)
    has_lower = any(c.islower() for c in passphrase)
    has_digit = any(c.isdigit() for c in passphrase)
    has_special = any(not c.isalnum() for c in passphrase)
    if sum([has_upper, has_lower, has_digit, has_special]) < 3:
        raise ValueError("Passphrase must contain at least 3 character types (uppercase, lowercase, numbers, symbols).")
    return True


def get_key_id(public_key: ed25519.Ed25519PublicKey) -> str:
    """Return deterministic SHA-256 fingerprint for Ed25519 public key."""
    raw_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return hashlib.sha256(raw_bytes).hexdigest()[:16]


class KeyManager:
    """Manages installation-wide Ed25519 signing keys and archives."""

    def __init__(self, base_dir: Optional[Path] = None):
        if base_dir:
            self.base_dir = base_dir
        else:
            from src.core.paths import get_keys_dir
            self.base_dir = get_keys_dir()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.archive_dir = self.base_dir / "archived"
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        self.active_key_file = self.base_dir / "signing_key.pem"
        self._private_key: Optional[ed25519.Ed25519PrivateKey] = None

    def get_or_create_signing_key(self) -> ed25519.Ed25519PrivateKey:
        """Load active DPAPI-protected Ed25519 key, or generate a fresh keypair."""
        if self._private_key is not None:
            return self._private_key

        if self.active_key_file.exists():
            try:
                data = self.active_key_file.read_bytes()
                if not data.startswith(b"-----BEGIN"):
                    decrypted = unprotect_secret_bytes(data)
                    if decrypted and decrypted.startswith(b"-----BEGIN"):
                        data = decrypted
                loaded_key = serialization.load_pem_private_key(
                    data, password=None, backend=default_backend()
                )
                if isinstance(loaded_key, ed25519.Ed25519PrivateKey):
                    self._private_key = loaded_key
                    return self._private_key
            except Exception:
                pass

        # Generate fresh Ed25519 keypair
        priv = ed25519.Ed25519PrivateKey.generate()
        self._save_key(priv, self.active_key_file)
        self._private_key = priv
        return priv

    def _save_key(self, key: ed25519.Ed25519PrivateKey, path: Path) -> None:
        """Save Ed25519 key protected with Windows DPAPI and strict file ACLs."""
        pem = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        payload = protect_secret_bytes(pem, description="AegisRecoverSigningKey")
        path.write_bytes(payload)
        set_restricted_file_permissions(path)

    def export_public_key_pem(self) -> str:
        """Export the active public key in standard PEM format."""
        priv = self.get_or_create_signing_key()
        pub = priv.public_key()
        pem = pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        return pem.decode("utf-8")

    def get_active_key_id(self) -> str:
        """Return the active signing key fingerprint."""
        priv = self.get_or_create_signing_key()
        return get_key_id(priv.public_key())

    def rotate_key(self) -> Tuple[str, str]:
        """
        Archive current signing key under its fingerprint and generate a fresh keypair.
        Returns (old_key_id, new_key_id).
        """
        old_priv = self.get_or_create_signing_key()
        old_id = get_key_id(old_priv.public_key())
        
        # Archive old key
        archive_path = self.archive_dir / f"key_{old_id}.pem"
        self._save_key(old_priv, archive_path)
        
        # Generate new key
        new_priv = ed25519.Ed25519PrivateKey.generate()
        self._save_key(new_priv, self.active_key_file)
        self._private_key = new_priv
        new_id = get_key_id(new_priv.public_key())
        return (old_id, new_id)

    def export_passphrase_backup(
        self,
        passphrase: str,
        time_cost: int = 3,
        memory_cost: int = 65536,
        parallelism: int = 4,
    ) -> bytes:
        """
        Export encrypted backup package using Argon2id-only (no PBKDF2) + AES-256-GCM.
        Embeds Argon2id parameters (time, memory, parallelism, salt) in the self-describing header.
        Enforces passphrase strength check (minimum 12 chars).
        """
        check_passphrase_strength(passphrase)
        if not HAS_ARGON2:
            raise RuntimeError("argon2-cffi is required for key backup export.")

        priv = self.get_or_create_signing_key()
        raw_pem = priv.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        salt = os.urandom(16)
        nonce = os.urandom(12)

        # Derive 32-byte key via Argon2id
        key = argon2_low.hash_secret_raw(
            secret=passphrase.encode("utf-8"),
            salt=salt,
            time_cost=time_cost,
            memory_cost=memory_cost,
            parallelism=parallelism,
            hash_len=32,
            type=argon2_low.Type.ID,
        )

        cipher = Cipher(algorithms.AES(key), modes.GCM(nonce), backend=default_backend())
        encryptor = cipher.encryptor()
        # Bind header metadata as AAD
        aad_header = struct.pack(">4sBHIB16s12s", b"AGK2", 1, time_cost, memory_cost, parallelism, salt, nonce)
        encryptor.authenticate_additional_data(aad_header)
        ciphertext = encryptor.update(raw_pem) + encryptor.finalize()
        tag = encryptor.tag

        # Final wire format: aad_header (36B) + tag (16B) + ciphertext
        return aad_header + tag + ciphertext

    def import_passphrase_backup(self, backup_data: bytes, passphrase: str) -> ed25519.Ed25519PrivateKey:
        """
        Import and decrypt an Argon2id + AES-256-GCM key backup file.
        Verifies header magic, parameters, and cryptographic authentication tag.
        Fails on wrong passphrase or any single-bit tampering.
        """
        if not HAS_ARGON2:
            raise RuntimeError("argon2-cffi is required for key backup import.")

        HEADER_LEN = 4 + 1 + 2 + 4 + 1 + 16 + 12 # 40 bytes
        TAG_LEN = 16
        if len(backup_data) < HEADER_LEN + TAG_LEN:
            raise ValueError("Corrupt backup file: payload smaller than minimum header size.")

        magic, version, time_cost, memory_cost, parallelism, salt, nonce = struct.unpack(
            ">4sBHIB16s12s", backup_data[:HEADER_LEN]
        )
        if magic != b"AGK2" or version != 1:
            raise ValueError(f"Unrecognized backup format: magic={magic!r}, version={version}")

        tag = backup_data[HEADER_LEN : HEADER_LEN + TAG_LEN]
        ciphertext = backup_data[HEADER_LEN + TAG_LEN :]

        # Derive key via Argon2id with parameters recorded in header
        key = argon2_low.hash_secret_raw(
            secret=passphrase.encode("utf-8"),
            salt=salt,
            time_cost=time_cost,
            memory_cost=memory_cost,
            parallelism=parallelism,
            hash_len=32,
            type=argon2_low.Type.ID,
        )

        cipher = Cipher(algorithms.AES(key), modes.GCM(nonce, tag), backend=default_backend())
        decryptor = cipher.decryptor()
        decryptor.authenticate_additional_data(backup_data[:HEADER_LEN])

        try:
            decrypted_pem = decryptor.update(ciphertext) + decryptor.finalize()
            key_obj = serialization.load_pem_private_key(
                decrypted_pem, password=None, backend=default_backend()
            )
            if not isinstance(key_obj, ed25519.Ed25519PrivateKey):
                raise ValueError("Restored key is not an Ed25519 private key.")
            return key_obj
        except InvalidTag:
            raise ValueError("Decryption failed: incorrect passphrase or tampered backup payload.")
        except Exception as e:
            raise ValueError(f"Key restoration failed: {e}")


GLOBAL_KEY_MGR = KeyManager()

