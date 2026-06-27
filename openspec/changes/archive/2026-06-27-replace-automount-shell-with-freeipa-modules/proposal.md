## Why

The `nfs-client-automount-entry.yml` tasks use fragile `ansible.builtin.shell` commands that pipe `kinit` + `ipa` CLI calls delegated to the IPA server. These rely on manual `changed_when` string parsing, use `failed_when: False` to mask errors, and lack proper idempotency. The FreeIPA Ansible collection provides native, idempotent modules (`ipaautomountmap`, `ipaautomountkey`) that handle change detection, error handling, and authentication correctly.

## What Changes

- Replace 4 shell-based automount tasks in `tasks/nfs-client-automount-entry.yml` with native FreeIPA modules (`ipaautomountmap`, `ipaautomountkey`)
- Replace shell-based automount handlers in `handlers/main.yml` with `ipaclient_setup_automount` or proper service management
- Remove `delegate_to` pattern in favor of `ipaapi_context: server` for server-side module execution
- Eliminate manual `kinit` authentication in favor of module-built-in `ipaadmin_password`
- Remove fragile `changed_when` string matching and `failed_when: False` patterns

## Capabilities

### New Capabilities
- `freeipa-automount-modules`: Use `ipaautomountmap` and `ipaautomountkey` modules for idempotent automount configuration instead of shell commands

### Modified Capabilities

## Impact

- `tasks/nfs-client-automount-entry.yml` — 4 shell tasks replaced with FreeIPA module tasks
- `handlers/main.yml` — shell-based automount reload handlers replaced with proper module/service handlers
- Requires `freeipa.ansible_freeipa` collection (already a dependency via `community-collections`)
- No behavioral change — same automount maps and keys are created, just through proper Ansible modules
