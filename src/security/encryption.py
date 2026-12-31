"""
Encryption utilities module
"""

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.exceptions import InvalidTag
import hashlib
import struct

HAS_ARGON2 = False
try:
    import argon2.low_level as argon2_low
    HAS_ARGON2 = True
except ImportError:
    pass
from cryptography.hazmat.primitives import hashes, hmac
from cryptography.hazmat.backends import default_backend
import os
import secrets
from typing import Tuple, Optional, Set


class EncryptionManager:
    """Manages encryption operations for data at rest."""
    
    def __init__(self):
        self.backend = default_backend()
    
    def generate_key_from_password(
        self, 
        password: str, 
        salt: Optional[bytes] = None,
        method: str = "argon2"
    ) -> Tuple[bytes, bytes]:
        """
        Generate encryption key from password.
        
        Args:
            password: Password string
            salt: Salt bytes (generated if None)
            method: KDF method ("argon2" or "pbkdf2")
            
        Returns:
            Tuple of (key, salt)
        """
        if salt is None:
            salt = os.urandom(16)
        
        password_bytes = password.encode('utf-8')
        
        # Use PBKDF2 for key derivation
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
            backend=self.backend
        )
        
        key = kdf.derive(password_bytes)
        return (key, salt)
    
    def encrypt_data(self, data: bytes, key: bytes) -> Tuple[bytes, bytes, bytes]:
        """
        Encrypt data using AES-256-GCM.
        
        Args:
            data: Data to encrypt
            key: Encryption key
            
        Returns:
            Tuple of (ciphertext, nonce, tag)
        """
        # Generate nonce
        nonce = os.urandom(12)
        
        # Create cipher
        cipher = Cipher(
            algorithms.AES(key),
            modes.GCM(nonce),
            backend=self.backend
        )
        
        # Encrypt data
        encryptor = cipher.encryptor()
        ciphertext = encryptor.update(data) + encryptor.finalize()
        
        return (ciphertext, nonce, encryptor.tag)
    
    def decrypt_data(
        self, 
        ciphertext: bytes, 
        nonce: bytes, 
        tag: bytes, 
        key: bytes
    ) -> bytes:
        """
        Decrypt data using AES-256-GCM.
        
        Args:
            ciphertext: Encrypted data
            nonce: Nonce used for encryption
            tag: Authentication tag
            key: Encryption key
            
        Returns:
            Decrypted data
        """
        # Create cipher
        cipher = Cipher(
            algorithms.AES(key),
            modes.GCM(nonce, tag),
            backend=self.backend
        )
        
        # Decrypt data
        decryptor = cipher.decryptor()
        plaintext = decryptor.update(ciphertext) + decryptor.finalize()
        
        return plaintext
    
    def generate_hmac(self, data: bytes, key: bytes) -> bytes:
        """
        Generate HMAC for data.
        
        Args:
            data: Data to sign
            key: HMAC key
            
        Returns:
            HMAC signature
        """
        h = hmac.HMAC(key, hashes.SHA256(), backend=self.backend)
        h.update(data)
        return h.finalize()
    
    def verify_hmac(self, data: bytes, signature: bytes, key: bytes) -> bool:
        """
        Verify HMAC for data.
        
        Args:
            data: Data to verify
            signature: HMAC signature
            key: HMAC key
            
        Returns:
            True if valid
        """
        try:
            h = hmac.HMAC(key, hashes.SHA256(), backend=self.backend)
            h.update(data)
            h.verify(signature)
            return True
        except Exception:
            return False
    
    def encrypt_file(self, file_path: str, key: bytes) -> str:
        """
        Encrypt a file using AES-256-GCM.
        
        Args:
            file_path: Path to file to encrypt
            key: Encryption key
            
        Returns:
            Path to encrypted file
        """
        # Read file data
        with open(file_path, 'rb') as f:
            data = f.read()
        
        # Encrypt data
        ciphertext, nonce, tag = self.encrypt_data(data, key)
        
        # Write encrypted data
        encrypted_path = file_path + ".encrypted"
        with open(encrypted_path, 'wb') as f:
            f.write(nonce)
            f.write(tag)
            f.write(ciphertext)
        
        return encrypted_path
    
    def decrypt_file(self, encrypted_path: str, key: bytes) -> str:
        """
        Decrypt a file using AES-256-GCM.
        
        Args:
            encrypted_path: Path to encrypted file
            key: Encryption key
            
        Returns:
            Path to decrypted file
        """
        # Read encrypted data
        with open(encrypted_path, 'rb') as f:
            nonce = f.read(12)
            tag = f.read(16)
            ciphertext = f.read()
        
        # Decrypt data
        plaintext = self.decrypt_data(ciphertext, nonce, tag, key)
        
        # Write decrypted data
        decrypted_path = encrypted_path.replace(".encrypted", "")
        with open(decrypted_path, 'wb') as f:
            f.write(plaintext)
        
        return decrypted_path


class PrivacyVault:
    """
    AES-256-GCM Vault for Privacy Mode in recovery pipeline.
    
    Derives master key via Argon2id (or PBKDF2 fallback),
    generates isolated per-file keys via HKDF-SHA256,
    guarantees unique 96-bit nonces, and binds ciphertext
    to artifact metadata using GCM Additional Authenticated Data (AAD).
    """

    def __init__(self, passphrase: str, salt: Optional[bytes] = None):
        self.salt = salt or os.urandom(16)
        self.backend = default_backend()
        self._used_nonces: Set[bytes] = set()
        self.master_key = self._derive_master_key(passphrase, self.salt)

    def _derive_master_key(self, passphrase: str, salt: bytes) -> bytes:
        pwd_bytes = passphrase.encode("utf-8")
        if HAS_ARGON2:
            try:
                # Argon2id: time_cost=3, memory_cost=64MB, parallelism=4, hash_len=32
                return argon2_low.hash_secret_raw(
                    secret=pwd_bytes,
                    salt=salt,
                    time_cost=3,
                    memory_cost=65536,
                    parallelism=4,
                    hash_len=32,
                    type=argon2_low.Type.ID,
                )
            except Exception:
                pass
        
        # PBKDF2 fallback (100,000 rounds)
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
            backend=self.backend,
        )
        return kdf.derive(pwd_bytes)

    def _derive_file_key(self, artifact_id: str) -> bytes:
        """Derive isolated per-file 32-byte key via HKDF-SHA256."""
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=artifact_id.encode("utf-8"),
            info=b"AegisRecoverPrivacyVaultFileKey",
            backend=self.backend,
        )
        return hkdf.derive(self.master_key)

    def _generate_unique_nonce(self) -> bytes:
        """Generate unique 96-bit (12-byte) nonce and assert no collision."""
        while True:
            nonce = os.urandom(12)
            if nonce not in self._used_nonces:
                self._used_nonces.add(nonce)
                return nonce

    def encrypt_artifact(self, artifact_id: str, relative_path: str, data: bytes) -> bytes:
        """
        Encrypt artifact bytes returning self-contained vault package.
        AAD = f"{artifact_id}:{relative_path}:{sha256}"
        """
        file_key = self._derive_file_key(artifact_id)
        nonce = self._generate_unique_nonce()
        sha256_hex = hashlib.sha256(data).hexdigest()
        aad = f"{artifact_id}:{relative_path}:{sha256_hex}".encode("utf-8")

        cipher = Cipher(algorithms.AES(file_key), modes.GCM(nonce), backend=self.backend)
        encryptor = cipher.encryptor()
        encryptor.authenticate_additional_data(aad)
        ciphertext = encryptor.update(data) + encryptor.finalize()
        tag = encryptor.tag

        # Binary format:
        # 4B Magic b"AGVT" + 1B version 0x01 + 16B salt + 12B nonce + 16B tag + 2B AAD len + AAD + ciphertext
        return (
            b"AGVT\x01"
            + self.salt
            + nonce
            + tag
            + struct.pack(">H", len(aad))
            + aad
            + ciphertext
        )

    def decrypt_artifact(self, vault_data: bytes, artifact_id: str, relative_path: str) -> bytes:
        """
        Decrypt artifact bytes, authenticating metadata and ciphertext.
        Raises InvalidTag or ValueError on corruption, wrong password, or tampered metadata.
        """
        if len(vault_data) < 51 or not vault_data.startswith(b"AGVT\x01"):
            raise ValueError("Invalid Aegis Vault container format.")

        offset = 5
        salt = vault_data[offset:offset + 16]
        offset += 16
        nonce = vault_data[offset:offset + 12]
        offset += 12
        tag = vault_data[offset:offset + 16]
        offset += 16
        aad_len = struct.unpack(">H", vault_data[offset:offset + 2])[0]
        offset += 2
        aad = vault_data[offset:offset + aad_len]
        offset += aad_len
        ciphertext = vault_data[offset:]

        # Verify AAD prefix matches artifact_id and relative_path
        expected_prefix = f"{artifact_id}:{relative_path}:".encode("utf-8")
        if not aad.startswith(expected_prefix):
            raise ValueError(f"Associated metadata mismatch: expected {expected_prefix}, got {aad}")

        # Derive key using this vault's salt and artifact_id
        file_key = self._derive_file_key(artifact_id)

        cipher = Cipher(algorithms.AES(file_key), modes.GCM(nonce, tag), backend=self.backend)
        decryptor = cipher.decryptor()
        decryptor.authenticate_additional_data(aad)
        plaintext = decryptor.update(ciphertext) + decryptor.finalize()
        return plaintext
