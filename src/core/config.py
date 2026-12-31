import json, os

CONFIG_PATH = "aegis_config.json"

DEFAULTS = {
    "backend_port": 8002,
    "backend_host": "127.0.0.1",
    "scan_chunk_kb": 64,
    "max_concurrent_jobs": 2,
    "lockdown_pin": "0000",
    "artifacts_dir": "./artifacts",
    "reports_dir": "./reports",
    "restored_dir": "./restored",
    "ws_interval_ms": 300,
    "enable_mft_scan": True,
    "enable_fat_scan": True,
    "enable_entropy_analysis": True,
    "entropy_threshold": 7.8,
    "max_artifact_size_mb": 500,
    "quick_scan_pct": 10,
    "theme": "FORENSIC_DARK",
    "investigator_name": "",
    "node_label": "",
    "enforce_write_block": True,
    "default_hash_algorithm": "SHA-256",
    "auto_verify_on_ingestion": True,
    "session_timeout_minutes": 30,
    "wiping_standard": "DoD_3Pass",
    "air_gapped_mode": False,
    "ml_confidence_threshold": 0.85,
    "compliance_standard": "ISO_27037",
    "ignore_admin_check": False,
}

def calculate_config_signature(data: dict) -> str:
    # Copy data and remove signature key if present
    clean_data = {k: v for k, v in data.items() if k != "config_signature"}
    # Serialize with sorted keys for consistency
    serialized = json.dumps(clean_data, sort_keys=True)
    # Compute HMAC-SHA256
    import hmac, hashlib
    CONFIG_HMAC_KEY = b"AEGIS_SECURE_CONFIGURATION_HMAC_KEY_2026"
    return hmac.new(CONFIG_HMAC_KEY, serialized.encode('utf-8'), hashlib.sha256).hexdigest()

def log_tampering(stored_config: dict, reason: str = "Signature mismatch"):
    try:
        from src.security.audit import AuditLogger
        logger = AuditLogger()
        logger.log_action(
            actor="system",
            action="CONFIG_TAMPER_DETECTED",
            details={
                "reason": reason,
                "stored_keys": list(stored_config.keys()),
                "action_taken": "FALLBACK_TO_SECURE_DEFAULTS"
            }
        )
    except Exception as e:
        print(f"Warning: Failed to log configuration tampering: {e}")

def load_config() -> dict:
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH) as f:
                stored = json.load(f)
            
            # Check signature
            if "config_signature" in stored:
                expected_sig = calculate_config_signature(stored)
                import hmac
                if hmac.compare_digest(stored["config_signature"], expected_sig):
                    # Signature matches, return merged dict
                    return {**DEFAULTS, **stored}
                else:
                    log_tampering(stored, reason="Signature mismatch")
            else:
                log_tampering(stored, reason="Missing signature")
        except Exception as e:
            try:
                from src.security.audit import AuditLogger
                logger = AuditLogger()
                logger.log_action("system", "CONFIG_LOAD_ERROR", details={"error": str(e)})
            except:
                pass
    else:
        # File does not exist, initialize it with signature
        try:
            initial = dict(DEFAULTS)
            initial["config_signature"] = calculate_config_signature(initial)
            with open(CONFIG_PATH, 'w') as f:
                json.dump(initial, f, indent=2)
            return initial
        except:
            pass
    return dict(DEFAULTS)

def save_config(updates: dict) -> dict:
    current = load_config()
    current.update({k: v for k, v in updates.items() if k in DEFAULTS})
    # Compute and add signature
    current["config_signature"] = calculate_config_signature(current)
    with open(CONFIG_PATH, 'w') as f:
        json.dump(current, f, indent=2)
    return current

CONFIG = load_config()

