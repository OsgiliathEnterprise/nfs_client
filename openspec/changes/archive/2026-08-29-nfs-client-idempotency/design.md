## Context

See proposal.md for motivation. The role's tasks live in `tasks/main.yml` (includes `facts.yml`, then `nfs-client.yml` when `nfs_mountpoints` is non-empty), `tasks/nfs-client.yml`, `tasks/nfs-client-automount-conf.yml`, `tasks/nfs-client-automount-entry.yml`, and `tasks/prereq.yml` (currently not included from anywhere). Handlers live in `handlers/main.yml`. Molecule scenarios are under `molecule/{default,kvm,parallels}/`.

Current change-reporting inventory:

- `tasks/facts.yml` — `hostname` command (strictly read-only) → `changed_when: false` (exact)
- `tasks/nfs-client.yml` — `ipahostgroup` membership task (state-changing) → blanket `changed_when: False` **and** `failed_when: False`; the `nfsclients` hostgroup is created nowhere in the monorepo, so this task fails silently on every run and the membership is never established
- `tasks/nfs-client-automount-entry.yml` — mountpoint `file` task (state-changing) → `failed_when: False` masking errors; the `freeipa.ansible_freeipa` module tasks (map + 3 keys) have no `changed_when` override (modules are natively idempotent)
- `handlers/main.yml` — 4 notification-triggered handlers (all state-changing) → blanket `changed_when: false`; `Handler | refresh automount` (`command: ipa-client-automount -U`) additionally carries `failed_when: false`
- `tasks/prereq.yml` — `package: nfs-utils` (idempotent) — was dead code (never included); **already re-activated**: `tasks/main.yml` now includes the `Prereq` tasks after `Facts` and before the client configuration
- `molecule/{default,kvm,parallels}/molecule.yml` — `- idempotence` commented out in all three `test_sequence`s
- `molecule/default/molecule.yml` — platform list is broken: `datastore.osgiliath.test` defined twice, `consumer.osgiliath.test` (targeted by prepare/converge/tests) missing
- `molecule/default/tests/` — shared test directory: both `molecule/parallels/tests` and `molecule/kvm/tests` are symlinks (`tests -> ../default/tests`), so all three scenarios verify the same (currently thin) consumer/datastore tests; they cannot run in `default` because of the platform bug

Module behavior (verified in `freeipa.ansible_freeipa` 1.17.0):

- `ipahostgroup` (`state: present`/`action: hostgroup` default) creates the group only if missing; with `action: member` it issues `hostgroup_add_member` only for hosts not already members → reports `changed` accurately and is idempotent. It fails ("No hostgroup …") if the group is missing, and fails (API error) if the host is not in the IPA directory — both currently masked by `failed_when: False`.
- `ipaautomountmap` / `ipaautomountkey` build commands only when the object is missing/different → accurate, idempotent.
- `ipaclient_setup_automount` always reports `changed=True` whenever `automount_location` is set (it unconditionally re-runs the client automount setup) → its own reporting is not usable; it only runs as a handler when an automount key task notified it.

## Goals / Non-Goals

**Goals**
- Every non-handler task's reported change status reflects whether it actually modified state; no blanket suppression on state-changing tasks, no `failed_when: false` masking anywhere.
- The `nfsclients` hostgroup membership is actually established and verified (group ensured + host added + testinfra assertions).
- A second converge against an already-configured host reports zero changed tasks; the molecule `idempotence` step is enabled in all scenarios and passes.
- The `parallels` scenario (macOS) and the `default` scenario both have testinfra coverage of the client end-state; the `default` scenario's platform list is consistent with its playbooks/tests.

**Non-Goals**
- Changing what the role configures (sssd config, automount maps/keys, autofs, mountpoint directory) — end-state stays identical; only change-reporting, conditionality, and test coverage improve.
- Modifying `freeipa.ansible_freeipa` collection modules (out of scope; upstream).
- Running the `default` scenario end-to-end on this host (macOS → `parallels` only, per monorepo rules); `default` is fixed by inspection and lint only.
- Rewriting the molecule `prepare` playbooks (they provision IPA/server roles, not this role's converge).

## Decisions

### Decision 1: Classify each `changed_when` as read-only vs state-changing
Keep `changed_when: false` **only** for strictly read-only tasks (`facts.yml` `hostname` lookup). Remove the blanket `changed_when: False` from the `ipahostgroup` membership task and rely on the module's native, accurate change reporting (verified: member-add is a no-op when the host is already a member).

- *Alternative considered:* keep `changed_when: False` and make the task idempotent some other way. Rejected — the module already reports change accurately; the blanket flag is pure masking.

### Decision 2: Ensure the `nfsclients` hostgroup, then add the member; drop all masking
Add a preceding `ipahostgroup` task (`state: present`, default `action: hostgroup`, `name: nfsclients`) so the group exists before the membership task runs. Remove `failed_when: False` and `changed_when: False` from the membership task. A genuinely missing host or auth error now fails the role loudly.

Verified against the module source (`freeipa.ansible_freeipa.ipahostgroup`, argument spec): `name` is **required** (list of target group names), and with `action: member` + `state: present` it is the *target* group — if not found the module fails with "No hostgroup '<name>'" (which is why the ensure task must run first). The hosts to add are passed via `host:`; the `hostgroup:` parameter means something else entirely (nested hostgroups as members). The original task was doubly wrong: it omitted the required `name` and put the target group in `hostgroup:` — so it failed with "missing required arguments: name" on **every** run, masked by `failed_when: False`. Membership is diffed against existing `member_host` entries (`gen_add_del_lists`), so a re-run with the host already a member reports `changed=false` natively.

- *Alternative considered:* gate the membership task on a group-existence check (e.g. `ipa hostgroup-find` command). Rejected — an extra read task plus a shell command, when the module can ensure the group idempotently in one call.
- *Alternative considered:* keep `failed_when: False` for tolerance when the host is not yet IPA-joined. Rejected — silent no-ops are the exact defect being fixed; in every current consumer of this role (molecule scenarios, orchestration prepares) the host is joined before the role runs, so loud failures are safe and informative.

### Decision 3: Keep `changed_when: false` on the three non-command handlers; exact rc-based conditions on the automount refresh handler
The four handlers (`ipaclient_setup_automount`, `service autofs restarted`, `command ipa-client-automount -U`, `systemd sssd restarted`) only execute when a notifying task reported a change. Their purpose is to apply that change; the change is already accounted by the notifying task. On a no-op re-run no notification fires, so the handlers do not execute and report nothing — this is what makes the molecule idempotence check pass. `changed_when: false` on the three non-command handlers (`reload-automount`, `refresh autofs`, `restart sssd`) is therefore accurate "apply-the-change" semantics, not a shortcut; document this rationale in a comment in `handlers/main.yml`.

`Handler | refresh automount` is special: `ipa-client-automount -U` exits non-zero (rc=3) with "An automount location is already configured" when the automount location is already configured — verified from the running consumer (`ipalib/install/client.py:83 CLIENT_ALREADY_CONFIGURED = 3`, `ipaclient/install/ipa_client_automount.py` `sys.exit(CLIENT_ALREADY_CONFIGURED)`), and observed in the converge run (rc=3, `stdout: "An automount location is already configured"`). Removing `failed_when: false` outright would therefore break the handler in the already-configured state. Exact semantics instead:

```yaml
- name: Handler | refresh automount
  ansible.builtin.command: ipa-client-automount -U
  become: true
  register: automount_refresh
  failed_when: automount_refresh.rc not in [0, 3]
  changed_when: automount_refresh.rc == 0
```

- rc 0 = location configured/updated → `changed`, not failed
- rc 3 = `CLIENT_ALREADY_CONFIGURED` → neither changed nor failed (legitimate no-op)
- any other rc → failed (genuine errors surface)

- *Alternative considered:* let the handlers report changed (the `ipaclient_setup_automount` module unconditionally reports `changed=True`). Rejected — double-counting: the notifying key task already reported the change, and the module's always-true flag is itself inaccurate (it re-runs setup unconditionally).
- *Alternative considered:* keep blanket `failed_when: false` on the refresh handler. Rejected — masks genuine failures (the exact defect being fixed).
- *Alternative considered:* gate each handler on a pre-check (e.g. skip restart if config unchanged). Rejected — handlers are already gated by notification; extra pre-check tasks would add non-idempotent reads per run.

### Decision 4: Remove `failed_when: False` from the mountpoint `file` task
The `file` module is idempotent and fails on real errors (permissions, read-only fs); masking hid those. No `changed_when` needed — the module reports accurately.

- *Alternative considered:* keep `failed_when: False` for tolerance on non-root mounts. Rejected — the task already runs with `become: true`; silent failures are worse than loud ones.

### Decision 5: `prereq.yml` wired into `main.yml` (already re-activated)
The `Prereq` include (install `nfs-utils`) has already been re-activated in `tasks/main.yml`, placed after `Facts` and before the `nfs-client.yml` include — i.e. before any `autofs` `systemd` task. The `package` module is idempotent (reports changed only when installing), so this does not affect the idempotence check; it guarantees the `autofs` unit exists for the `systemd` tasks. This change's task is to verify placement and idempotent behavior, not to wire it.

- *Alternative considered:* delete `prereq.yml` as dead code. Rejected — the role's `systemd: autofs started` task requires the unit; the file exists for exactly this purpose and the include was simply missing (now restored).

### Decision 6: Extend the shared `molecule/default/tests/` directory; fix `default` platforms
Both `molecule/parallels/tests` and `molecule/kvm/tests` are symlinks to `../default/tests`, so `molecule/default/tests/` is the single source of truth for all three scenarios. Extend it in place: add consumer end-state tests (`autofs` active via `systemctl is-active autofs`, sssd `services` includes `autofs`, sssd `krb5_renewable_lifetime`/`krb5_renew_interval` lines present, `/net` directory exists, the NFS share mounted through autofs — the last one already exists) and a new `test_idm.py` asserting IPA-server-side state (run on `idm.osgiliath.test`, where `sudo ipa` needs no ticket): `nfsclients` hostgroup exists, the consumer host is listed as a member, the host-specific automount map exists, and the `auto.master` key `/net` exists. Fix `molecule/default/molecule.yml` by replacing the duplicate `datastore.osgiliath.test` platform with `consumer.osgiliath.test` (the platform its prepare/converge/tests target); keep persistent-storage args on the (single) `datastore` platform.

- *Alternative considered:* per-scenario test copies. Rejected — the existing convention is the shared symlinked directory; copies would diverge.
- *Alternative considered:* assert IPA-side state from the consumer client (e.g. `kinit admin` + `ipa` on the client). Rejected — client-side `ipa` needs a ticket; asserting on the `idm` host as root is simpler and ticket-free (matches the existing datastore-test convention of running `ipa` under sudo).

### Decision 7: Enable the molecule `idempotence` step in all scenarios
Uncomment `- idempotence` in `molecule/{default,kvm,parallels}/molecule.yml` `test_sequence`. Tox envs `idempotence`/`idempotence-monorepo` already exist and call `molecule idempotence`. Molecule re-runs the converge playbook and fails if any task reports changed; with Decisions 1–5 in place, the second run has zero changed tasks and no handler fires.

- *Alternative considered:* enable only in `parallels` (the runnable scenario on this host). Rejected — all three scenarios share the same converge; leaving two disabled hides regressions (same rationale as the sibling `freeipa-server-idempotency` change).

## Risks / Trade-offs

- [Removing `failed_when: False` from the membership task fails the role in environments where the host is not IPA-joined] → Mitigation: every current caller (molecule prepares, orchestration prepares) joins the host first; a loud failure is the intended behavior for the (previously silent) misconfiguration case.
- [Ensuring the `nfsclients` group creates a group an operator did not expect] → Mitigation: the group is the role's documented convention (the membership task already referenced it); creation is idempotent and harmless if it already exists.
- [Wiring `prereq.yml` installs `nfs-utils` on every host the role runs on, including hosts where `nfs_mountpoints` is empty] → Mitigation: `nfs-utils`/autofs is a safe, small prerequisite for an NFS client role; the `package` task is idempotent.
- [`default` scenario cannot be executed on macOS, so its platform fix is unverified by a run] → Mitigation: the fix is a one-platform rename aligned with the scenario's own playbooks; `molecule syntax`/lint still applies; flag it as verified-by-inspection only.
- [The `ipaclient_setup_automount` handler always re-runs setup when notified, so a key change triggers a full client automount re-setup] → Accepted: pre-existing behavior, only the masking is removed; not changed in this change.
- [Idempotence run surfaces spurious changes from prepare-provisioned state (e.g. sssd.conf touched by another role between runs)] → Mitigation: `molecule idempotence` re-runs only the converge playbook (this role's tasks), and all of those are idempotent; iterate if the run surfaces anything unexpected.

## Migration Plan

No data migration. Changes are confined to `tasks/`, `handlers/`, `molecule/`, and `openspec/`. Rollback = revert the affected files. The configured end-state is unchanged (membership is now actually established, which is a fix, not a behavior regression); the only observable differences are accurate `changed` reporting, loud failures instead of silent no-ops, the `nfs-utils` prerequisite, and a passing `idempotence` check.

## Open Questions

- None blocking. If the molecule `idempotence` run surfaces an unexpected changed task (e.g. a `set_fact`-adjacent freeipa quirk), resolve it empirically during implementation without changing the spec: prefer making the underlying task genuinely idempotent over adding suppression.
