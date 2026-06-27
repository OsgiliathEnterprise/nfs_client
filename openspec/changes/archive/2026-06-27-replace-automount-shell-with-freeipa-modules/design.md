## Context

The `tcharl.nfs_client` role configures NFS automount entries on FreeIPA-managed clients. Currently, `tasks/nfs-client-automount-entry.yml` uses 4 `ansible.builtin.shell` tasks that run `kinit` + `ipa` CLI commands delegated to the IPA server host. The handlers in `handlers/main.yml` use shell commands to run `ipa-client-automount` for reload. These shell tasks use `failed_when: False` and manual `changed_when` string parsing, which is fragile and non-idiomatic.

The `freeipa.ansible_freeipa` collection (available at `community-collections/ansible_collections/freeipa/ansible_freeipa`) provides native modules: `ipaautomountmap`, `ipaautomountkey`, and `ipaautomountlocation`. These modules support `ipaapi_context: server` to execute on the IPA server without `delegate_to`.

## Goals / Non-Goals

**Goals:**
- Replace all shell-based `ipa` CLI commands with native FreeIPA Ansible modules
- Achieve proper idempotency without manual `changed_when` parsing
- Remove `failed_when: False` anti-pattern
- Eliminate `delegate_to` in favor of `ipaapi_context: server`
- Replace shell-based automount reload handlers with proper module/service handlers

**Non-Goals:**
- Changing the automount configuration logic (same maps, keys, mount options)
- Modifying the mountpoint data structure or role variables
- Changing the sssd autofs configuration in `nfs-client-automount-conf.yml`

## Decisions

**D1: Omit `ipaapi_context` (auto-detect) instead of `delegate_to`**
The FreeIPA modules auto-detect the execution context (`server` vs `client`) when `ipaapi_context` is omitted. On IPA client hosts, this resolves to `client` context. Explicitly setting `ipaapi_context: server` fails on client hosts because the `ipaserver` Python package is unavailable. By omitting the parameter entirely, the modules work correctly on enrolled client hosts without `delegate_to`.

**Alternative considered:** Keep `delegate_to` with the modules — this would work but adds unnecessary delegation overhead.

**D2: Use `ipaadmin_password` for authentication**
The modules accept `ipaadmin_password` directly, replacing the `kinit` + password piping pattern. The `company_realm_password` variable maps to this parameter.

**D3: Replace handler shell commands with `ipaclient_setup_automount` module**
The `ipaclient_setup_automount` module handles the client-side automount configuration that the shell handlers currently do (`ipa-client-automount --uninstall`, `ipa-client-automount -U`).

**D4: Keep the `nfs_client_host` naming convention for automount maps**
The current map naming (`auto.<host>.<mountpoint>`) will be preserved to avoid breaking existing IPA configurations.

## Risks / Trade-offs

**R1: Auto-detected context may differ across environments** → Modules auto-detect `client` context on enrolled hosts. Verified working — no explicit `ipaapi_context` needed.

**R2: Behavior difference between `ipa` CLI and Python modules** → The modules use the same ipalib library, so behavior should be identical. The modules are more reliable for change detection.

**R3: Existing automount entries may need migration** → The modules are idempotent and will detect existing entries. No migration needed — running the new tasks will reconcile with existing state.

**R4: `ipaadmin_password` exposure** → Password is already passed via `company_realm_password` in shell commands. No change in security posture. Use `no_log` to keep secrets out of output.
