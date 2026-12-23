# Design

## Context

See `proposal.md` for motivation and scope.

Currently, `tcharl.nfs_client` edits `/etc/sssd/sssd.conf` in two places:
- `tasks/nfs-client-automount-conf.yml` runs `community.general.ini_file` inside the `nfs_mountpoints` loop (`services = nss, pam, ssh, sudo, autofs`, `backup: yes`, `mode: "0640"`, no `notify`).
- `tasks/nfs-client.yml` runs `ansible.builtin.lineinfile` to insert `krb5_renewable_lifetime = 50d` and `krb5_renew_interval = 3600` under `[domain/{{ company_domain }}]` and notifies `nfs_client | handler | reload-sssd`.

Meanwhile, `handlers/main.yml` invokes `ipaclient_setup_automount` and `ipa-client-automount -U`, which rewrite `/etc/sssd/sssd.conf` via FreeIPA's `SSSDConfig`. SSSD on Fedora automatically merges `/etc/sssd/conf.d/*.conf` on top of `/etc/sssd/sssd.conf` (in lexicographical order) and `sssd.service`'s `ExecStartPre` runs `chmod -R g+r /etc/sssd`, making `0640` the steady-state mode for files under `/etc/sssd`.

## Goals / Non-Goals

**Goals:**
- Give SSSD configuration for `tcharl.nfs_client` a single, template-managed file (`/etc/sssd/conf.d/50-nfs-client.conf`) that never collides with FreeIPA's edits to `/etc/sssd/sssd.conf`.
- Notify `nfs_client | handler | reload-sssd` only when the drop-in file actually changes.
- Keep permissions aligned with `sssd.service` (`0640`) so restarting SSSD never causes permission drift on the next converge.
- Validate the merged SSSD configuration via `sssctl config-check` in testinfra.

**Non-Goals:**
- Templating `/etc/sssd/sssd.conf` itself (owned by `ipa-client-install` / `ipa-client-automount`).
- Modifying the `reload-automount` handler or `freeipa.ansible_freeipa` automount map/key tasks.
- Removing pre-existing `krb5_renewable_lifetime` / `krb5_renew_interval` lines from `/etc/sssd/sssd.conf` on legacy hosts (drop-in files under `/etc/sssd/conf.d/` take precedence over `/etc/sssd/sssd.conf`).

## Decisions

### D1: Deploy `/etc/sssd/conf.d/50-nfs-client.conf` via `ansible.builtin.template`
- **Choice**: Create `templates/sssd-nfs-client.conf.j2`:
  ```ini
  [sssd]
  services = {{ nfs_client_sssd_services }}

  [domain/{{ company_domain }}]
  krb5_renewable_lifetime = {{ nfs_client_krb5_renewable_lifetime }}
  krb5_renew_interval = {{ nfs_client_krb5_renew_interval }}
  ```
  Deploy it once in `tasks/nfs-client.yml` (after ensuring `/etc/sssd/conf.d` exists with `owner: root`, `group: sssd`, `mode: '0750'`, matching the Fedora 43 runtime state after SSSD restarts) using `ansible.builtin.template` with `owner: root`, `group: sssd`, `mode: '0640'`, and `notify: nfs_client | handler | reload-sssd`.
- **Rationale**: Follows the monorepo's `template:` practice (`ansible/roles/AGENTS.md`), completely decouples `tcharl.nfs_client` from FreeIPA's `SSSDConfig` writes to `/etc/sssd/sssd.conf`, eliminates `backup: yes` clutter, and runs once per host instead of once per `nfs_server` loop iteration.
- **Alternative considered**: Consolidating into a single `community.general.ini_file` task targeting `/etc/sssd/sssd.conf`. Rejected because `ipa-client-automount` still rewrites `/etc/sssd/sssd.conf` (formatting, `services` list, and mode), which can still cause a second-pass rewrite after `reload-automount` fires.

### D2: Parameterize drop-in values in `defaults/main.yml`
- **Choice**: Add defaults in `defaults/main.yml`:
  - `nfs_client_sssd_services: 'nss, pam, ssh, sudo, autofs'`
  - `nfs_client_krb5_renewable_lifetime: '50d'`
  - `nfs_client_krb5_renew_interval: 3600`
- **Rationale**: Preserves exact current behavior by default while allowing callers to include extra SSSD services (e.g. `ifp`, `pac`) if needed, since SSSD drop-ins override rather than append `[sssd] services`.

### D3: Target `mode: '0640'` on `/etc/sssd/conf.d/50-nfs-client.conf`
- **Choice**: Set `owner: root`, `group: sssd`, `mode: '0640'` on the template task and `owner: root`, `group: sssd`, `mode: '0750'` on `/etc/sssd/conf.d`. Fedora 43 verification showed that an SSSD restart leaves both paths `root:sssd` with these modes.
- **Rationale**: Targeting the runtime group prevents group drift after every SSSD restart. `sssd.service` runs `chmod -R g+r /etc/sssd` on start (already documented in `handlers/main.yml` and `test_consumer.py`); targeting `0600` would drift to `0640` on every SSSD restart.

## Risks / Trade-offs

- **[`[sssd] services` in a drop-in overrides rather than appends to `/etc/sssd/sssd.conf`]** → Defaulting `nfs_client_sssd_services` to `'nss, pam, ssh, sudo, autofs'` matches the exact value the role already enforces today, and exposing it in `defaults/main.yml` lets inventories add other SSSD responders if required.
- **[SSSD drop-in permission/group check on Fedora]** → Fedora 43 SSSD restarts leave `/etc/sssd/conf.d` and its drop-in files `root:sssd`; the role must target that group and mode `0640` to avoid idempotence drift. Mitigation: verify `sssctl config-check`, `systemctl is-active sssd`, and the `idempotence-monorepo` and `verify-monorepo` tox environments.
