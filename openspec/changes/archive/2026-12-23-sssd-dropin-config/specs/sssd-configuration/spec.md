# Spec Delta

## Purpose

Defines how the NFS client role configures SSSD for `autofs` integration and Kerberos ticket auto-renewal via a single role-owned drop-in file under `/etc/sssd/conf.d/`, preserving FreeIPA's exclusive ownership of `/etc/sssd/sssd.conf` and preventing multi-writer idempotence drift.

## ADDED Requirements

### Requirement: Single-owner SSSD drop-in configuration
The role SHALL configure SSSD `autofs` service activation and Kerberos ticket auto-renewal (`krb5_renewable_lifetime` and `krb5_renew_interval` under `[domain/<company_domain>]`) exclusively through a single drop-in file under `/etc/sssd/conf.d/` and SHALL NOT edit `/etc/sssd/sssd.conf` directly.

#### Scenario: First converge deploys the SSSD drop-in file
- **WHEN** the role converges on an enrolled client host without `/etc/sssd/conf.d/50-nfs-client.conf`
- **THEN** `/etc/sssd/conf.d/50-nfs-client.conf` SHALL be created with `[sssd]` `services` including `autofs` and `[domain/<company_domain>]` Kerberos renewal settings, `/etc/sssd/sssd.conf` SHALL remain unmodified by role tasks, and the SSSD restart handler SHALL be notified

#### Scenario: Steady-state converge makes no SSSD changes
- **WHEN** the role converges a second time on a host where `/etc/sssd/conf.d/50-nfs-client.conf` already matches the desired content and permissions
- **THEN** the drop-in task SHALL report unchanged and SHALL NOT notify the SSSD restart handler

### Requirement: Drop-in permissions match SSSD runtime state
The SSSD drop-in file SHALL be deployed with ownership and permissions (`root:sssd`, mode `0640`) compatible with `sssd.service`'s runtime ownership and `ExecStartPre` (`chmod -R g+r /etc/sssd`) so restarting SSSD does not introduce permission or group drift on subsequent runs.

#### Scenario: SSSD restart preserves drop-in permissions
- **WHEN** the SSSD service restarts after the drop-in file is installed
- **THEN** `/etc/sssd/conf.d/50-nfs-client.conf` SHALL remain mode `0640` and a subsequent role converge SHALL report zero changes

### Requirement: Merged SSSD configuration is valid and active
After convergence, the effective SSSD configuration (combining `/etc/sssd/sssd.conf` and `/etc/sssd/conf.d/50-nfs-client.conf`) SHALL pass SSSD's configuration validation and SSSD SHALL remain active with `autofs` enabled.

#### Scenario: SSSD validates merged configuration cleanly
- **WHEN** `sssctl config-check` runs on the converged client host
- **THEN** it SHALL exit with code 0 and `sssd` and `autofs` services SHALL be active
