# Aegis Recover Enterprise Features

This document describes the enterprise-grade features added to the Aegis Recover data recovery system.

## Enhanced Security

### Authentication & Authorization
- Token-based authentication between CLI and service
- Secure token storage with restricted permissions
- Session isolation and timeout enforcement
- Enterprise-grade access control

### Data Protection
- AES-256-GCM encryption for sensitive artifacts
- Digital signatures for session manifests
- Chain of custody tracking for compliance
- Audit logging for all security-relevant actions

## Advanced Monitoring & Metrics

### Prometheus Integration
- Comprehensive metrics collection
- Performance monitoring endpoints
- Resource utilization tracking
- Job success/failure rates

### Audit Logging
- Detailed audit trails for compliance
- JSON-formatted log entries
- Separate audit log files
- Configurable retention policies

## Enterprise Configuration

### Policy Management
- Centralized configuration management
- Role-based policy enforcement
- Compliance settings
- Performance tuning options

### Storage Management
- Quota enforcement
- Data retention policies
- Backup and recovery options
- Compression for efficient storage

## Installation & Deployment

### Enterprise Installer
```bash
# Install with enterprise features
python aegisrecover.py service install --enterprise

# Standard installation
python aegisrecover.py service install
```

### Directory Structure
```
~/.aegisrecover/
├── config/
│   └── aegisrecover.toml
├── logs/
│   ├── service.log
│   └── audit.log
├── sessions/
├── models/
├── artifacts/
└── backups/
```

## CLI Commands

### Enterprise Scan
```bash
# Standard scan
python aegisrecover.py scan --source /path/to/image

# Enterprise scan with enhanced features
python aegisrecover.py scan --source /path/to/image --enterprise
```

### Monitoring
```bash
# View system metrics
python aegisrecover.py monitor

# View audit logs
python aegisrecover.py audit-log --lines 20
python aegisrecover.py audit-log --follow
```

## Compliance Features

### Chain of Custody
- Detailed tracking of all operations
- Timestamped audit entries
- Operator identification
- Immutable log records

### Digital Signatures
- Ed25519 signatures for manifests
- Integrity verification
- Non-repudiation
- Compliance reporting

## Performance Enhancements

### Tuning Options
- Configurable worker pools
- Adjustable chunk sizes
- Concurrent scan limits
- Memory optimization

### Resource Management
- Storage quota enforcement
- Automatic cleanup policies
- Performance metrics
- Bottleneck identification

## Configuration Files

### Service Configuration (service_config.toml)
```toml
[security]
require_admin = true
auth_required = true
encryption_required = true
max_connections = 20
audit_logging = true

[performance]
max_workers = 8
chunk_size = 8192
max_concurrent_scans = 5

[storage]
quota_gb = 50
retention_days = 90
backup_enabled = true

[compliance]
enable_chain_of_custody = true
digital_signatures_required = true
```

### Application Configuration (aegisrecover.toml)
```toml
[general]
log_level = "INFO"

[ai]
model_path = "~/.aegisrecover/models"

[storage]
local_quota_gb = 50

[security]
sign_manifests = true
encrypt_artifacts = true
```

## API Endpoints

### Health & Monitoring
- `/health` - Service health check
- `/metrics` - Prometheus metrics
- `/devices` - Device enumeration

### Job Management
- `/start_scan` - Initiate scanning job
- `/job/{job_id}` - Job status
- `/job/{job_id}/cancel` - Cancel job

### Data Access
- `/session/{session_id}/manifest` - Session manifest

## Security Best Practices

1. **Token Management**
   - Store tokens securely
   - Rotate tokens regularly
   - Limit token scope

2. **Access Control**
   - Run service with minimal privileges
   - Restrict network access
   - Monitor authentication attempts

3. **Data Protection**
   - Enable encryption for sensitive data
   - Use digital signatures for integrity
   - Implement backup strategies

4. **Compliance**
   - Maintain audit logs
   - Follow retention policies
   - Regular compliance audits

## Troubleshooting

### Common Issues
1. **Service won't start**: Check port availability and permissions
2. **Authentication failures**: Verify token file permissions
3. **Storage quota exceeded**: Clean up old sessions or increase quota
4. **Performance issues**: Adjust worker pool size and chunk settings

### Log Locations
- Service logs: `~/.aegisrecover/logs/service.log`
- Audit logs: `~/.aegisrecover/logs/audit.log`

### Monitoring Commands
```bash
# Check service status
python aegisrecover.py service status

# View recent audit entries
python aegisrecover.py audit-log --lines 10

# Monitor system metrics
python aegisrecover.py monitor
```