# Architecture Documentation

## System Overview

Aegis Recover v2.0 follows a modular, service-oriented architecture designed for both security and extensibility. The system is divided into several key components:

1. **CLI Interface** - User-facing command-line interface
2. **Core Library** - Shared functionality between CLI and service
3. **Privileged Service** - Background service for system-level operations
4. **AI/ML Components** - Machine learning models for fragment classification and reconstruction
5. **Storage Layer** - Local and optional cloud storage for artifacts

## Component Interaction

```
+----------------------+   IPC (HTTP/GRPC / NamedPipe)   +----------------------+
|    AegisRecoverCLI   | <------------------------------> |  AegisRecoverService |
|  (User-facing CLI)   |                                  |  (Privileged core)   |
+----------------------+                                  +----------------------+
           |                                                       |
           |                                                       |
           v                                                       v
  +-------------------+                                   +-------------------+
  |  Local Core (lib) |                                   |  Worker Services  |
  |  (core modules)   |                                   |  (ML, reassembler)|
  +-------------------+                                   +-------------------+
           |                                                       |
           v                                                       v
     File System / Image                                      MinIO / Postgres
        (image-first)                                            (optional)
```

## Module Responsibilities

### CLI Module
- Parse user commands and arguments
- Determine execution mode (compliant vs privileged)
- Interface with service when needed

### Core Module
- Device and image discovery
- Safe file reading and chunking
- Fragment extraction
- Signature matching
- Reconstruction orchestration

### AI Module
- Feature extraction from file fragments
- Classification of file types
- Reconstruction of fragmented files

### Service Module
- Privileged operations (raw device access)
- Background job processing
- Secure IPC communication

### Security Module
- Authentication between CLI and service
- Encryption of sensitive artifacts
- Manifest signing for compliance

### Storage Module
- Local artifact storage
- Optional cloud storage integration
- Storage management and quotas

## Data Flow

1. **Discovery Phase**: CLI discovers images/devices, service provides additional info in privileged mode
2. **Scanning Phase**: Core modules read and chunk data, extract fragments
3. **Classification Phase**: AI models classify fragments
4. **Reconstruction Phase**: Fragments are assembled into candidate files
5. **Repair Phase**: Format-specific repairers fix reconstructed files
6. **Storage Phase**: Artifacts are stored with metadata and audit logs
7. **Reporting Phase**: Session manifests are generated and signed

## Security Model

- **Compliant Mode**: Read-only operations on disk images, no raw device access
- **Privileged Mode**: Full system access through background service
- **Authentication**: Token-based authentication between CLI and service
- **Encryption**: AES-256-GCM for sensitive artifacts
- **Signing**: Ed25519/RSA signatures for session manifests