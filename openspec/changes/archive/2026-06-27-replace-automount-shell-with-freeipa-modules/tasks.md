## 1. Replace automount map creation task

- [x] 1.1 Replace the `ipa automountmap-add` shell task in `tasks/nfs-client-automount-entry.yml` with `freeipa.ansible_freeipa.ipaautomountmap` using auto-detected context and `ipaadmin_password: "{{ company_realm_password }}"`
- [x] 1.2 Remove `kinit` command, `changed_when` string parsing, and `failed_when: False` from the automount map task
- [x] 1.3 Verify the task preserves existing conditions (`mountpoint.local` defined, not `csi_mount`)

## 2. Replace automount key tasks

- [x] 2.1 Replace the `auto.master` automountkey shell task with `freeipa.ansible_freeipa.ipaautomountkey` for the `auto.master` map
- [x] 2.2 Replace the secure mountpoint automountkey shell task with `freeipa.ansible_freeipa.ipaautomountkey` with `sec=krb5p` mount options
- [x] 2.3 Replace the insecure mountpoint automountkey shell task with `freeipa.ansible_freeipa.ipaautomountkey` without `sec=krb5p`
- [x] 2.4 Remove all `kinit` commands, `changed_when`, `failed_when: False`, and `delegate_to` from key tasks
- [x] 2.5 Verify all three key tasks preserve their respective `when` conditions and `notify` handlers

## 3. Replace shell-based handlers

- [x] 3.1 Replace the `reload-automount` handler shell command with `freeipa.ansible_freeipa.ipaclient_setup_automount` or equivalent module-based approach
- [x] 3.2 Replace the `refresh automount` handler shell command with a proper module
- [x] 3.3 Keep the `refresh autofs` service handler (already uses `ansible.builtin.service`)
- [x] 3.4 Verify all handlers still listen on `nfs_client | handler | reload-automount`

## 4. Clean up and verify

- [x] 4.1 Remove `delegate_to`, `become: true`, `kinit`, `changed_when` parsing from automount tasks
- [x] 4.2 Run `ansible-lint` to verify no lint errors
- [x] 4.3 Verify molecule tests pass or update test expectations if needed
