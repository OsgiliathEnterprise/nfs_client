## Why

The `tcharl.nfs_client` role is not idempotent-verifiable and does not report changes truthfully. The `ipahostgroup` task (adding the host to the `nfsclients` group) is masked by blanket `failed_when: False` + `changed_when: False`, and because the `nfsclients` hostgroup is created nowhere in the monorepo, that task silently fails on every run — the membership is never actually established, and the role reports "ok". All four handlers (automount re-setup, autofs restart, `ipa-client-automount -U`, sssd restart) are state-changing yet suppressed with blanket `changed_when: false` (the `ipa-client-automount -U` one additionally masks its documented rc=3 "already configured" no-op with `failed_when: false`); the mountpoint `file` task and the `Handler | refresh automount` command still carry `failed_when: False`, violating the `freeipa-automount-modules` spec's "no `failed_when: False` anti-pattern" requirement; `tasks/prereq.yml` (installing `nfs-utils`/autofs) was dead code never included from `main.yml` (now re-activated: `main.yml` includes the `Prereq` tasks); and the molecule `idempotence` step is commented out in all three scenarios. The `parallels` and `kvm` scenarios share `default`'s thin testinfra coverage via `tests -> ../default/tests` symlinks (only 2 consumer checks + datastore-side checks; no autofs-active, no krb5 renewal lines, no IPA-side membership/map/key assertions), and the `default` scenario's platform list is broken (duplicate `datastore` platform, missing `consumer` platform), so the existing testinfra tests cannot run there.

## What Changes

- **Tests first**: extend the shared test directory `molecule/default/tests/` (referenced by the `parallels` and `kvm` scenarios via `tests -> ../default/tests` symlinks) with testinfra tests covering the client end-state: autofs service active, sssd autofs service enabled, sssd krb5 renewal lines, mountpoint directory present, `nfsclients` hostgroup exists and the client host is a member, automount map and `auto.master` key present on the IPA server, and the actual autofs mount.
- **Fix the `default` scenario**: replace the duplicate `datastore.osgiliath.test` platform with the missing `consumer.osgiliath.test` platform so the scenario matches its prepare/converge/tests.
- **Exact `changed_when`**: remove the blanket `changed_when: False` from the state-changing `ipahostgroup` membership task — the `freeipa.ansible_freeipa` modules are natively idempotent and report change accurately. Keep `changed_when: false` only where it is exact: the strictly read-only `hostname` lookup in `facts.yml`, and the notification-triggered "apply the change" handlers (whose execution is already conditional on a real change elsewhere; documented in design).
- **Fix the `nfsclients` hostgroup shortcut**: ensure the `nfsclients` hostgroup exists first (idempotent `ipahostgroup` with `state: present`), then add the host as a member; remove `failed_when: False` so a genuine failure (host not in IPA) is surfaced instead of silently no-op'ing.
- **Remove remaining `failed_when: False` anti-patterns**: the mountpoint `file` task in `tasks/nfs-client-automount-entry.yml` (module is idempotent; errors must surface) and the `Handler | refresh automount` command in `handlers/main.yml` (replaced by exact conditions: `failed_when: rc not in [0, 3]` + `changed_when: rc == 0` on the registered result, where rc 3 is the documented `CLIENT_ALREADY_CONFIGURED` no-op — aligns the role with the existing `freeipa-automount-modules` spec requirement).
- **`tasks/prereq.yml` wired into `main.yml`** (already re-activated: `Prereq` include before the client configuration) so `nfs-utils` (autofs) is guaranteed before the `autofs` systemd tasks; the `package` task is idempotent, so it does not affect the idempotence check.
- **Enable molecule `idempotence`**: uncomment `- idempotence` in the `test_sequence` of `molecule/{default,kvm,parallels}/molecule.yml` and iterate until a second converge reports zero changed tasks (tox envs `idempotence`/`idempotence-monorepo` already exist).

## Capabilities

### New Capabilities
- `idempotence`: The role's execution must be idempotent with accurate change reporting — re-running the role when system state already matches the desired state SHALL report no changes, each task's change status SHALL reflect whether it actually modified state (no blanket suppression on state-changing tasks, no `failed_when: False` masking), the `nfsclients` hostgroup membership SHALL actually be established (group ensured + host added, verified by tests), and the molecule suite SHALL enforce all of this with a passing `idempotence` step and testinfra tests of the client end-state.

### Modified Capabilities

## Impact

- `tasks/nfs-client.yml` — new idempotent hostgroup-ensure task; membership task loses `failed_when: False`/`changed_when: False` (module reports change accurately).
- `tasks/nfs-client-automount-entry.yml` — mountpoint `file` task loses `failed_when: False`.
- `handlers/main.yml` — `Handler | refresh automount` replaces `failed_when: false` with `failed_when: rc not in [0, 3]` + `changed_when: rc == 0` (rc 3 = `CLIENT_ALREADY_CONFIGURED` no-op); the other three handlers keep `changed_when: false` with documented rationale (notification-triggered apply steps).
- `tasks/main.yml` — include `prereq.yml` (nfs-utils install) before the client configuration (already re-activated; verified present in current `tasks/main.yml`).
- `molecule/default/molecule.yml` — platform fix (duplicate `datastore` → `consumer.osgiliath.test`).
- `molecule/{default,kvm,parallels}/molecule.yml` — enable the `idempotence` step in `test_sequence`.
- `molecule/default/tests/` — extended with testinfra tests of the client end-state; the `parallels` and `kvm` scenarios pick them up automatically through their `tests -> ../default/tests` symlinks.
- `tasks/facts.yml` — read-only `hostname` lookup keeps `changed_when: false` (exact); no behavior change.
