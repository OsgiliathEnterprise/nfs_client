## ADDED Requirements

### Requirement: Automount map creation uses ipaautomountmap module
The role SHALL create automount maps using the `freeipa.ansible_freeipa.ipaautomountmap` module instead of shell-based `ipa automountmap-add` commands.

#### Scenario: Automount map is created idempotently
- **WHEN** the role runs for a new mountpoint
- **THEN** the `ipaautomountmap` module creates the map using auto-detected context and reports changed
- **AND** subsequent runs report no change when the map already exists

### Requirement: Automount key creation uses ipaautomountkey module
The role SHALL create automount keys using the `freeipa.ansible_freeipa.ipaautomountkey` module instead of shell-based `ipa automountkey-add` commands.

#### Scenario: Automount key for auto.master is created
- **WHEN** the role runs for a mountpoint
- **THEN** the `ipaautomountkey` module adds the key to `auto.master` pointing to the host-specific map
- **AND** the module handles idempotency correctly

#### Scenario: Secure automount key is created
- **WHEN** the role runs for a secure mountpoint
- **THEN** the `ipaautomountkey` module creates the key with `sec=krb5p` mount options
- **AND** the key uses `*` as the wildcard key

#### Scenario: Insecure automount key is created
- **WHEN** the role runs for an insecure mountpoint (`mountpoint.insecure` is true)
- **THEN** the `ipaautomountkey` module creates the key without `sec=krb5p` and uses the computed IP address as the key

### Requirement: Authentication uses module-native password parameter
The role SHALL pass `ipaadmin_password` to FreeIPA modules instead of using `kinit` with piped passwords in shell commands.

#### Scenario: Authentication works without kinit
- **WHEN** the role runs
- **THEN** no `kinit` commands are executed
- **AND** the `company_realm_password` variable is passed as `ipaadmin_password` to modules
- **AND** `no_log` is set to prevent password exposure

### Requirement: No delegate_to pattern for IPA operations
The role SHALL rely on auto-detected IPA context instead of `delegate_to`.

#### Scenario: Auto-detected context is used
- **WHEN** automount map and key tasks execute
- **THEN** tasks run on the managed host using the module's auto-detected context
- **AND** no `delegate_to` directives are present
- **AND** no explicit `ipaapi_context: server` is set (would fail on client hosts)

### Requirement: Handlers use proper modules instead of shell commands
The role SHALL replace shell-based automount reload handlers with proper Ansible modules.

#### Scenario: Automount reload handler uses ipaclient_setup_automount
- **WHEN** an automount key changes
- **THEN** the handler uses `freeipa.ansible_freeipa.ipaclient_setup_automount` or `ansible.builtin.service` for autofs restart
- **AND** no shell commands are used for automount reload

### Requirement: No failed_when False anti-pattern
The role SHALL not use `failed_when: False` to mask errors in automount tasks.

#### Scenario: Errors are properly reported
- **WHEN** an automount operation fails
- **THEN** the task fails and reports the error
- **AND** no `failed_when: False` is used on automount tasks
