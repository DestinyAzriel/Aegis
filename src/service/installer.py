"""
Service installer module with security features
"""

import sys
import os
import secrets
from pathlib import Path

def install_service(enterprise: bool = False):
    """Install the AegisRecover service with security setup."""
    if enterprise:
        print("Installing AegisRecover Enterprise service...")
        # Import and run enterprise installer
        from src.service.enterprise_installer import install_enterprise_service
        install_enterprise_service()
        return
    
    print("Installing AegisRecover service...")
    
    # Generate authentication token
    token = secrets.token_urlsafe(32)
    
    # Save token to user's home directory
    token_file = Path("~/.aegis_token").expanduser()
    token_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(token_file, 'w') as f:
        f.write(token)
    
    # Set restrictive permissions on token file (Unix-like systems)
    if os.name != 'nt':
        os.chmod(token_file, 0o600)
    
    print(f"Authentication token saved to {token_file}")
    
    # In a real implementation, this would:
    # 1. Register the service with the OS
    # 2. Set up proper permissions
    # 3. Configure auto-start
    # 4. Generate auth tokens
    
    print("Service installed successfully!")
    print("IMPORTANT: Keep your authentication token secure!")

def uninstall_service(enterprise: bool = False):
    """Uninstall the AegisRecover service."""
    if enterprise:
        print("Uninstalling AegisRecover Enterprise service...")
        # Import and run enterprise uninstaller
        from src.service.enterprise_installer import uninstall_enterprise_service
        uninstall_enterprise_service()
        return
    
    print("Uninstalling AegisRecover service...")
    
    # Remove token file
    token_file = Path("~/.aegis_token").expanduser()
    if token_file.exists():
        token_file.unlink()
        print(f"Removed authentication token from {token_file}")
    
    # In a real implementation, this would:
    # 1. Stop the service if running
    # 2. Unregister the service from the OS
    # 3. Clean up configuration files
    
    print("Service uninstalled successfully!")

def main():
    """Main entry point for service installation."""
    if len(sys.argv) < 2:
        print("Usage: python installer.py [install|uninstall]")
        sys.exit(1)
    
    action = sys.argv[1]
    
    if action == "install":
        install_service()
    elif action == "uninstall":
        uninstall_service()
    else:
        print(f"Unknown action: {action}")
        sys.exit(1)

if __name__ == "__main__":
    main()