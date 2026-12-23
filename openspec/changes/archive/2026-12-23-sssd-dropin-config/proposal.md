# Proposal

## Why

`/etc/sssd/sssd.conf` is currently edited by three different writers during a `tcharl.nfs_client` run: `community.general.ini_file` inside the `nfs-client-automount-conf.yml` loop, `ansible.builtin.lineinfile` in `tasks/nfs-client.yml`, and FreeIPA's `ipa-client-automount` (`SSSDConfig`) in the `reload-automount` handler. Because those writers fight over formatting, `services` ordering, and file mode, `/etc/sssd/sssd.conf` is rewritten during convergence and causes idempotence drift even when the desired values are already in place.

## What Changes

- Remove the `community.general.ini_file` task editing `/etc/sssd/sssd.conf` from `tasks/nfs-client-automount-conf.yml` and the `ansible.builtin.lineinfile` task editing `/etc/sssd/sssd.conf` from `tasks/nfs-client.yml`.
- Leave `/etc/sssd/sssd.conf` exclusively owned by FreeIPA (`ipa-client-install` / `ipa-client-automount`).
- Deploy a single templated SSSD drop-in file (`/etc/sssd/conf.d/50-nfs-client.conf`, rendered from `templates/sssd-nfs-client.conf.j2`) owned solely by `tcharl.nfs_client`, configuring `[sssd]` (`services`) and `[domain/{{ company_domain }}]` (`krb5_renewable_lifetime`, `krb5_renew_interval`) with `mode: "0640"`, notifying `nfs_client | handler | reload-sssd` only on actual drift.
- Update `molecule/default/tests/test_consumer.py` (shared via symlinks by `parallels` and `kvm`) to verify the drop-in file, its `0640` mode, `sssctl config-check`, and active `sssd` / `autofs` state.

## Capabilities

### New Capabilities
- `sssd-configuration`: Manages SSSD `autofs` service activation and Kerberos ticket auto-renewal through a single role-owned drop-in file under `/etc/sssd/conf.d/`, without modifying `/etc/sssd/sssd.conf` directly.

### Modified Capabilities
<!-- None — existing `idempotence` requirements remain valid and are strengthened by eliminating `/etc/sssd/sssd.conf` multi-writer drift. -->

## Impact

- `templates/sssd-nfs-client.conf.j2`: New Jinja2 template for `/etc/sssd/conf.d/50-nfs-client.conf`.
- `tasks/nfs-client-automount-conf.yml`: Removes the per-mountpoint `ini_file` edit to `/etc/sssd/sssd.conf`.
- `tasks/nfs-client.yml`: Replaces the `lineinfile` edit to `/etc/sssd/sssd.conf` with a single `ansible.builtin.template` task deploying `/etc/sssd/conf.d/50-nfs-client.conf` (and ensuring `/etc/sssd/conf.d` exists) with `notify: nfs_client | handler | reload-sssd`.
- `defaults/main.yml`: Optionally exposes configurable defaults for SSSD drop-in settings (`nfs_client_sssd_services`, `nfs_client_krb5_renewable_lifetime`, `nfs_client_krb5_renew_interval`) with the existing values preserved as defaults.
- `molecule/default/tests/test_consumer.py`: Updates SSSD configuration assertions to check `/etc/sssd/conf.d/50-nfs-client.conf` and `sssctl config-check`.
