# AegisRecover: Forensic-Grade Data Recovery System

## Overview
AegisRecover is a forensic-grade data recovery platform designed for Windows environments. Built with a CLI-first, image-default, service-capable architecture and strict read-only media enforcement, it provides verifiable evidence collection and file carving for digital forensics examiners and everyday users.

## Key Features
- **Deterministic Forensic Carving**: Rule-based byte stream matching against 40 magic signatures (36 format types) with 21 structured carved signatures and independent decoder verification.
- **Structural File Repair**: Deep format-aware repair engines for corrupted JPEG, PNG, ZIP/OOXML, PDF, SQLite, MP3, MP4, and RIFF/WAV files.
- **Sacred Source Media**: Strict read-only physical access enforced at a single choke point (`ReadOnlyMedia`) with continuous AST verification.
- **Cryptographic Audit Chain**: Append-only SHA-256 hash chains, Ed25519-signed checkpoints, and standalone verifiable manifests.
- **Worker Process Confinement**: Untrusted parsers and decoders run inside restricted Windows Job Objects with memory and process execution caps.
- **Machine Learning Hints**: Experimental block-type classification (ONNX model and heuristic fallback) providing probabilistic content hints.

## Technical Architecture
- **Core Engine**: Deterministic signature scanning, cluster coalescing, and bifragment reassembly.
- **Structural Repairers**: Format-specific repair pipelines restoring damaged headers, tables, and footers.
- **ML Component**: 89-dimensional statistical feature extraction and ONNX block classifier.
- **Security & Confinement**: Token privilege reduction, Job Object resource containment, and AES-256-GCM encrypted evidence vault.
- **Privileged Core Service**: Windows service architecture mediating raw disk acquisition for unelevated clients.
- **Dual User Presentation**: Simple Mode for consumer recovery; Expert Mode for forensic examiners.

## Installation
1. Clone the repository:
   ```bash
   git clone https://github.com/DestinyAzriel/Aegis-Al-first-data-recovery-system.git
   cd Aegis-Al-first-data-recovery-system
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Install Node.js dependencies for the desktop app:
   ```bash
   cd frontend
   npm install
   ```

## Usage
### Command Line Interface
```bash
# Install service
python aegisrecover.py service install

# Discover available drives
python aegisrecover.py discover --folder ./images

# Scan a source
python aegisrecover.py scan --source \\.\PhysicalDrive0 --mode deep

# Recover files
python aegisrecover.py recover --session s-0001

# Generate report
python aegisrecover.py report --session s-0001 --format json
```

### Desktop Application
```bash
# Build and run the desktop app
cd frontend
npm run build:win
# Then run the installer from dist-electron/
```

## Forensic Capabilities
- Metadata analysis and extraction
- Deleted file recovery
- Disk image creation
- Legally admissible reporting
- Chain of custody documentation

## License
Copyright (c) 2025 Aegis Software Solutions

This software is proprietary and confidential. Unauthorized copying, distribution, or modification is strictly prohibited.

For licensing inquiries, contact:
Destiny Mwafulirwa
Email: destinymwafulirwa@gmail.com

## Support
For technical support and professional services, please contact Aegis Software Solutions at the email address above.