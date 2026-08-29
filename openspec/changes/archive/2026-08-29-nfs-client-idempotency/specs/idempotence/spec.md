## Purpose

Defines that the NFS client role converges idempotently and reports changes truthfully: re-running it against an already-configured client host makes no changes, every task's change status reflects whether it actually modified system state, the `nfsclients` hostgroup membership is actually established (not silently skipped), and the molecule suite enforces all of this with a passing `idempotence` step and testinfra tests of the client end-state.

## ADDED Requirements

### Requirement: Idempotent re-execution
Running the role when the target host's state already matches the desired state SHALL report zero changed tasks; no task SHALL be reported as changed on a run that makes no effective modification to the system.

#### Scenario: Second converge on an already-configured client
- **WHEN** the role is converged a second time against a client host whose `nfsclients` membership, sssd configuration, automount map, automount keys, autofs service state, and mountpoint directory are already in the desired state
- **THEN** the run reports zero changed tasks

#### Scenario: First converge performs setup
- **WHEN** the role is converged for the first time on a client host whose desired state is not yet in place
- **THEN** the tasks that establish the missing state (hostgroup, membership, sssd config lines, automount map/keys, autofs service, mountpoint directory) report changed, and a subsequent re-run reports no changes

### Requirement: Accurate change reporting
Each task's reported change status SHALL reflect whether it actually modified system state in this run. A blanket `changed_when: false` SHALL NOT be used on any non-handler task capable of modifying state; such suppression SHALL be permitted only for tasks that are strictly read-only (no side effects). Handlers that apply a change already notified by another task SHALL be allowed to report no change of their own, since their execution is conditional on that notified change and they do not execute on a no-op re-run. The `Handler | refresh automount` handler SHALL report changed only when `ipa-client-automount -U` exits with rc 0 (location configured or updated) and SHALL report no change on rc 3 (already configured).

#### Scenario: Automount refresh handler reports changed only when it changed state
- **WHEN** `Handler | refresh automount` runs `ipa-client-automount -U` and the location is already configured (rc 3)
- **THEN** it is reported as not changed, whereas a run that configures the location (rc 0) is reported as changed

#### Scenario: Read-only task reports no change
- **WHEN** the strictly read-only hostname lookup runs
- **THEN** it is reported as not changed, which is accurate because the task has no side effects

#### Scenario: Hostgroup membership task reports changed only when it modifies state
- **WHEN** the task that adds the client host to the `nfsclients` hostgroup runs and the host is not yet a member
- **THEN** it is reported as changed, and on a subsequent run where the host is already a member it is reported as not changed

#### Scenario: Native module change reporting is not masked
- **WHEN** a `freeipa.ansible_freeipa` module task (hostgroup ensure, membership, automount map, automount keys) runs and the module determines no modification is needed
- **THEN** the task is reported as not changed using the module's own change reporting, with no blanket `changed_when` override

### Requirement: Hostgroup membership actually established
The `nfsclients` hostgroup SHALL exist on the IPA server before the client host is added to it, and the add-membership operation SHALL NOT mask its own failures; a missing host or authentication problem SHALL fail the role rather than be silently reported as ok.

#### Scenario: Hostgroup missing on first run
- **WHEN** the role runs and the `nfsclients` hostgroup does not exist yet
- **THEN** the hostgroup is created and the run reports the change

#### Scenario: Host already a member
- **WHEN** the role runs and the client host is already a member of the `nfsclients` hostgroup
- **THEN** the membership task performs no modification and reports no change

#### Scenario: Membership failure surfaces
- **WHEN** the client host is not known to the IPA directory (or authentication fails) during the membership task
- **THEN** the role fails with the underlying error instead of reporting ok

### Requirement: No failed_when False anti-pattern
No task or handler in the role SHALL use `failed_when: false` to mask errors; a failing command or module SHALL fail the role so the error is visible. The `Handler | refresh automount` handler SHALL treat exit codes 0 and 3 of `ipa-client-automount -U` as success — rc 3 is the documented `CLIENT_ALREADY_CONFIGURED` no-op ("An automount location is already configured") — and SHALL fail on any other exit code.

#### Scenario: Mountpoint directory creation fails
- **WHEN** the task creating the mountpoint directory fails (e.g. permission error)
- **THEN** the role fails with the underlying error

#### Scenario: Automount location already configured
- **WHEN** the `Handler | refresh automount` handler runs `ipa-client-automount -U` and the automount location is already configured
- **THEN** the command exits with rc 3 and the handler reports success without change

#### Scenario: Automount cache refresh fails
- **WHEN** the handler refreshing the local automount cache (`ipa-client-automount -U`) exits with an error other than rc 0 or rc 3
- **THEN** the failure is reported instead of being masked

### Requirement: Autofs prerequisite installed
The role SHALL ensure the `nfs-utils` package (providing `autofs`) is installed on the client host before managing the `autofs` service, so the service-management tasks operate on a unit that exists.

#### Scenario: autofs not yet installed
- **WHEN** the role runs on a host without `nfs-utils` installed
- **THEN** the package is installed and reported as changed

#### Scenario: autofs already installed
- **WHEN** the role runs on a host where `nfs-utils` is already installed
- **THEN** no installation occurs and no change is reported

### Requirement: Client end-state test coverage
The molecule test suite SHALL include testinfra tests asserting the client end-state: the `autofs` service is active, sssd is configured for the `autofs` service, the sssd kerberos renewal lines are present, the mountpoint directory exists, the client host is a member of the `nfsclients` hostgroup, the host-specific automount map and the `auto.master` key exist on the IPA server, and the NFS share is actually mounted through autofs. These tests SHALL live in the shared `molecule/default/tests/` directory, which the `parallels` and `kvm` scenarios reference through their `tests` symlinks, so every scenario verifies the same end-state.

#### Scenario: Client end-state verified on the consumer host
- **WHEN** the molecule verify step runs after a successful converge
- **THEN** the testinfra tests confirm autofs is active, sssd autofs and kerberos renewal configuration is present, and the NFS share is mounted through autofs on the consumer host

#### Scenario: IPA-side automount state verified
- **WHEN** the molecule verify step runs after a successful converge
- **THEN** the testinfra tests confirm the `nfsclients` hostgroup exists, the consumer host is its member, and the host-specific automount map and `auto.master` key exist on the IPA server

#### Scenario: Default scenario platforms consistent with its tests
- **WHEN** the `default` molecule scenario is created
- **THEN** its platforms include the `consumer.osgiliath.test` host targeted by its prepare, converge, and tests, with no duplicate platform names

### Requirement: Molecule idempotence enforcement
The molecule test suite SHALL include an `idempotence` step in the test sequence of every scenario (`default`, `kvm`, `parallels`), and that step SHALL pass by confirming a second converge reports zero changed tasks.

#### Scenario: Idempotence step present and passing
- **WHEN** `molecule test` is run for any scenario (`default`, `kvm`, or `parallels`)
- **THEN** the `idempotence` step executes and passes, with the second converge reporting no changes
