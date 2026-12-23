# Update Guide — Mordecai OS Raspberry Pi Edition

## Overview

Mordecai OS Raspberry Pi Edition supports in-place updates without destroying user data.
Updates preserve configuration, memory, and user files while replacing the Mordecai core
and system components.

## Update Methods

### Automatic Updates

Mordecai checks for updates on a schedule. When a new version is available, you'll see
a notification in the dashboard. Updates are downloaded from GitHub Releases and verified
with SHA-256 checksums.

### Manual Update

```bash
# Check for updates
sudo /usr/local/bin/mordecai-pi/update.sh verify

# Update to latest version
sudo /usr/local/bin/mordecai-pi/update.sh update latest

# Update to specific version
sudo /usr/local/bin/mordecai-pi/update.sh update v1.2.3
```

## Rollback

If an update causes issues, you can roll back to the previous version:

```bash
sudo /usr/local/bin/mordecai-pi/update.sh rollback
```

Rollback restores user data and configuration from the backup created before the update.

## What Is Preserved

During an update, the following are preserved:

- `/var/lib/mordecai/memory` — Persistent memory and configuration
- `/etc/mordecai-pi` — System configuration
- `/home/mordecai/.mordecai` — User-specific Mordecai data
- User accounts and passwords
- Wi-Fi and network configuration
- SSH keys and authorized keys

## What Is Replaced

- `/opt/mordecai/core` — Mordecai core package
- `/opt/mordecai/plugin` — Plugin infrastructure
- `/opt/mordecai/providers` — Provider adapters
- System services and scripts

## Recovery Image

If the system fails to boot after an update, use the recovery image:

1. Flash `mordecai-pi-recovery-<version>.img.xz` to a microSD card
2. Boot from the recovery card
3. Select "rollback" to restore the previous version
4. Or select "reinstall" to reinstall Mordecai core
