"""
Manifest signing module with compliance features
"""

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa, padding
from cryptography.hazmat.backends import default_backend
import json
from typing import Dict, Any, Optional, Tuple
import base64


from src.util.security import protect_secret_bytes, unprotect_secret_bytes, set_restricted_file_permissions

class ManifestSigner:
    """Signs and verifies session manifests for compliance."""
    
    def __init__(self):
        self.backend = default_backend()
    
    def generate_ed25519_keypair(self) -> Tuple[ed25519.Ed25519PrivateKey, ed25519.Ed25519PublicKey]:
        """
        Generate Ed25519 keypair.
        
        Returns:
            Tuple of (private_key, public_key)
        """
        private_key = ed25519.Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        return (private_key, public_key)
    
    def sign_manifest(
        self, 
        manifest: Dict[str, Any], 
        private_key: ed25519.Ed25519PrivateKey
    ) -> Tuple[str, str]:
        """
        Sign manifest using Ed25519.
        
        Args:
            manifest: Manifest dictionary
            private_key: Ed25519 private key
            
        Returns:
            Tuple of (base64-encoded signature, signer identifier)
        """
        # Create a copy of the manifest to avoid modifying the original
        manifest_copy = manifest.copy()
        
        # Calculate BLAKE3 hashes for artifacts
        hashes = []
        for artifact in manifest_copy.get("artifacts", []):
            if "hash_b3" in artifact:
                hashes.append(artifact["hash_b3"])
        manifest_copy["hashes"] = hashes
        
        # Serialize manifest to JSON
        manifest_json = json.dumps(manifest_copy, sort_keys=True, separators=(',', ':'))
        manifest_bytes = manifest_json.encode('utf-8')
        
        # Sign manifest
        signature = private_key.sign(manifest_bytes)
        
        # Return base64-encoded signature and signer identifier
        signature_b64 = base64.b64encode(signature).decode('utf-8')
        signer_id = "ed25519-key"
        
        return (signature_b64, signer_id)
    
    def verify_manifest(
        self, 
        manifest: Dict[str, Any], 
        signature: str, 
        public_key: ed25519.Ed25519PublicKey
    ) -> bool:
        """
        Verify manifest signature using Ed25519.
        
        Args:
            manifest: Manifest dictionary
            signature: Base64-encoded signature
            public_key: Ed25519 public key
            
        Returns:
            True if valid
        """
        try:
            # Create a copy and mirror the hashing structure used in sign_manifest
            manifest_copy = manifest.copy()
            hashes = []
            for artifact in manifest_copy.get("artifacts", []):
                if "hash_b3" in artifact:
                    hashes.append(artifact["hash_b3"])
            manifest_copy["hashes"] = hashes

            # Serialize manifest to JSON
            manifest_json = json.dumps(manifest_copy, sort_keys=True, separators=(',', ':'))
            manifest_bytes = manifest_json.encode('utf-8')
            
            # Decode signature
            signature_bytes = base64.b64decode(signature.encode('utf-8'))
            
            # Verify signature
            public_key.verify(signature_bytes, manifest_bytes)
            return True
        except Exception:
            return False
    
    def save_private_key(self, private_key: ed25519.Ed25519PrivateKey, filepath: str, password: Optional[str] = None):
        """
        Save Ed25519 private key to file with cryptographic protection.
        Uses DPAPI on Windows or user password if provided, and enforces strict ACLs.
        """
        enc_alg: serialization.KeySerializationEncryption
        if password:
            enc_alg = serialization.BestAvailableEncryption(password.encode('utf-8'))
        else:
            enc_alg = serialization.NoEncryption()
            
        pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=enc_alg
        )
        
        # If no password provided, encrypt PEM bytes via Windows DPAPI before writing
        if not password:
            payload = protect_secret_bytes(pem, description="AegisManifestEd25519Key")
        else:
            payload = pem
            
        with open(filepath, 'wb') as f:
            f.write(payload)
            
        set_restricted_file_permissions(filepath)
    
    def load_private_key(self, filepath: str, password: Optional[str] = None):
        """
        Load Ed25519 private key from file with automatic DPAPI decryption.
        """
        with open(filepath, 'rb') as f:
            data = f.read()
            
        # Attempt DPAPI unprotect if raw PEM header is not immediately visible
        if not data.startswith(b"-----BEGIN"):
            try:
                decrypted = unprotect_secret_bytes(data)
                if decrypted and decrypted.startswith(b"-----BEGIN"):
                    data = decrypted
            except Exception:
                pass
                
        pwd_bytes = password.encode('utf-8') if password else None
        key = serialization.load_pem_private_key(
            data,
            password=pwd_bytes,
            backend=self.backend
        )
        return key