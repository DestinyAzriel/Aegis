"""
Enterprise service installer module with enhanced security features
"""

import sys
import os
import secrets
from pathlib import Path
from src.security.auth import AuthManager
from src.util.logging_conf import setup_logging, get_logger

# Set up logging
setup_logging()
logger = get_logger(__name__)

def install_enterprise_service():
    """Install the AegisRecover enterprise service with enhanced security setup."""
    print("Installing AegisRecover Enterprise service...")
    logger.info("Starting enterprise service installation")
    
    # Create base directory structure
    base_dir = Path("~/.aegisrecover").expanduser()
    base_dir.mkdir(parents=True, exist_ok=True)
    
    # Create subdirectories
    dirs_to_create = [
        "logs",
        "sessions",
        "models",
        "artifacts",
        "config"
    ]
    
    for dir_name in dirs_to_create:
        (base_dir / dir_name).mkdir(exist_ok=True)
    
    # Generate authentication token
    auth_manager = AuthManager()
    token = auth_manager.generate_token()
    auth_manager.save_token(token)
    
    print(f"Authentication token saved to {auth_manager.token_file}")
    logger.info(f"Authentication token generated and saved")
    
    # Create default enterprise configuration
    config_content = """# Aegis Recover Enterprise Configuration

[general]
log_level = "INFO"
session_dir = "~/.aegisrecover/sessions"

[ai]
model_path = "~/.aegisrecover/models"
cache_enabled = true

[storage]
local_quota_gb = 50
cloud_enabled = false

[security]
sign_manifests = true
encrypt_artifacts = true
audit_logging = true

[compliance]
chain_of_custody = true
digital_signatures = true
"""
    
    config_file = base_dir / "config" / "aegisrecover.toml"
    with open(config_file, 'w') as f:
        f.write(config_content)
    
    print(f"Enterprise configuration saved to {config_file}")
    logger.info("Enterprise configuration created")
    
    # Set restrictive permissions on sensitive directories (Unix-like systems)
    if os.name != 'nt':
        os.chmod(base_dir, 0o700)  # Only owner can read/write/execute
        os.chmod(auth_manager.token_file, 0o600)  # Only owner can read/write
    
    print("Enterprise service installed successfully!")
    print("IMPORTANT: Keep your authentication token secure!")
    logger.info("Enterprise service installation completed successfully")
    
    # Print next steps
    print("\nNext steps:")
    print("1. Start the service: python run_service.py")
    print("2. Use enterprise features: aegisrecover.py scan --enterprise")
    print("3. Monitor system: aegisrecover.py monitor")
    print("4. View audit logs: aegisrecover.py audit-log")

def uninstall_enterprise_service():
    """Uninstall the AegisRecover enterprise service."""
    print("Uninstalling AegisRecover Enterprise service...")
    logger.info("Starting enterprise service uninstallation")
    
    # Remove token file
    auth_manager = AuthManager()
    if auth_manager.token_file.exists():
        auth_manager.token_file.unlink()
        print(f"Removed authentication token: {auth_manager.token_file}")
        logger.info("Authentication token removed")
    
    # Remove base directory (optional - user might want to keep data)
    base_dir = Path("~/.aegisrecover").expanduser()
    if base_dir.exists():
        response = input(f"Remove all data in {base_dir}? (y/N): ")
        if response.lower() == 'y':
            import shutil
            shutil.rmtree(base_dir)
            print(f"Removed {base_dir}")
            logger.info("Base directory removed")
        else:
            print(f"Keeping {base_dir} (contains sessions, artifacts, etc.)")
            logger.info("Base directory kept by user choice")
    
    print("Enterprise service uninstalled successfully!")
    logger.info("Enterprise service uninstallation completed")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "uninstall":
        uninstall_enterprise_service()
    else:
        install_enterprise_service()