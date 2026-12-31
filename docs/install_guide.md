# Installation Guide

## Prerequisites

- Python 3.10 or higher
- Windows 10/11 or Linux (Ubuntu 20.04+/CentOS 8+)
- Administrative privileges for privileged mode installation

## Quick Installation

```bash
# Clone the repository
git clone https://github.com/your-org/aegis-recover.git
cd aegis-recover

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install the package
pip install .
```

## Compliant Mode Setup

Compliant mode works without administrative privileges and operates only on disk images:

```bash
# Test compliant mode
aegisrecover discover --folder ./test-images
```

## Privileged Mode Setup

To enable privileged operations (raw device access), install the background service:

### Windows

```bash
# Install service (requires admin)
aegisrecover service-install

# Start service
net start AegisRecoverService

# Verify service is running
aegisrecover service-status
```

### Linux (Coming Soon)

```bash
# Install service (requires sudo)
sudo aegisrecover service-install

# Start service
sudo systemctl start aegisrecover

# Verify service is running
aegisrecover service-status
```

## Configuration

Create a configuration file at `~/.aegisrecover/config.toml`:

```toml
[general]
log_level = "INFO"
session_dir = "~/.aegisrecover/sessions"

[ai]
model_path = "~/.aegisrecover/models"
cache_enabled = true

[storage]
local_quota_gb = 10
cloud_enabled = false

[security]
sign_manifests = true
encrypt_artifacts = true
</`

## Verification

Test your installation:

```bash
# Check version
aegisrecover --version

# List available commands
aegisrecover --help

# Test compliant mode
aegisrecover discover --folder .

# Check if service is available (privileged mode)
aegisrecover service-status
```

## Troubleshooting

### Common Issues

1. **Permission Denied**: Ensure you're running in compliant mode or have installed the service
2. **Model Not Found**: Download AI models to the configured model path
3. **Service Not Responding**: Check service status and logs

### Windows-Specific Issues

- Make sure Windows Defender or other antivirus isn't blocking the service
- Run PowerShell as Administrator when installing the service