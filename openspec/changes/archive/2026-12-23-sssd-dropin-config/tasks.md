# Tasks

## 1. Defaults and SSSD Drop-in Template

- [x] 1.1 Add `nfs_client_sssd_services` (`'nss, pam, ssh, sudo, autofs'`), `nfs_client_krb5_renewable_lifetime` (`'50d'`), and `nfs_client_krb5_renew_interval` (`3600`) to `defaults/main.yml` (design D2). Verify: `yamllint defaults/main.yml` passes.
- [x] 1.2 Create `templates/sssd-nfs-client.conf.j2` defining `[sssd]` (`services`) and `[domain/{{ company_domain }}]` (`krb5_renewable_lifetime`, `krb5_renew_interval`) with a trailing newline (design D1). Verify: template file exists and `ansible-lint` passes.

## 2. Single-Owner SSSD Drop-in Deployment

- [x] 2.1 Remove the `community.general.ini_file` task editing `/etc/sssd/sssd.conf` from `tasks/nfs-client-automount-conf.yml` (design D1). Verify: `grep -n "sssd.conf" tasks/nfs-client-automount-conf.yml` returns no matches and `yamllint tasks/nfs-client-automount-conf.yml` passes.
- [x] 2.2 Replace the `ansible.builtin.lineinfile` task in `tasks/nfs-client.yml` with a single `ansible.builtin.template` task deploying `templates/sssd-nfs-client.conf.j2` to `/etc/sssd/conf.d/50-nfs-client.conf` (`owner: root`, `group: sssd`, `mode: '0640'`, `become: true`, `notify: nfs_client | handler | reload-sssd`), and ensure `/etc/sssd/conf.d` is `root:sssd` with mode `0750` (design D1, D3). Verify: `grep -rn "sssd\.conf" tasks/` returns no matches, and `yamllint . && flake8 --exclude=.poetry,.tox && ansible-lint` pass with 0 failures/warnings.
- [x] 2.3 Update `molecule/default/tests/test_consumer.py` (shared via symlinks by `parallels` and `kvm`) to verify `/etc/sssd/conf.d/50-nfs-client.conf` contains `services.*=.*autofs`, `krb5_renewable_lifetime = 50d`, and `krb5_renew_interval = 3600`, has mode `0640`, and `sssctl config-check` exits 0 while `sssd` and `autofs` remain active. Verify: `flake8 molecule/` passes.

## 3. End-to-End Molecule Verification

- [x] 3.1 Run the full host-OS-matched Molecule cycle (`destroy` → `converge-monorepo` → `idempotence-monorepo` → `verify-monorepo` → `destroy` on `--scenario-name=parallels` on macOS). Verify: `converge-monorepo` deploys `/etc/sssd/conf.d/50-nfs-client.conf` and restarts `sssd`, `idempotence-monorepo` passes with `changed=0` (confirming no permission/group drift after SSSD restart), all testinfra checks including `sssctl config-check` and NFS autofs mount pass in `verify-monorepo`, and VMs are destroyed afterward.

## Workflow follow-up

- Archive `sssd-dropin-config` once implementation and verification are complete (`openspec archive`).
