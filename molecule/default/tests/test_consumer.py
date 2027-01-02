import os
import uuid
import testinfra.utils.ansible_runner
DOMAIN = os.environ.get("MOLECULE_DOMAIN", "nfsc.test")
testinfra_hosts = testinfra.utils.ansible_runner.AnsibleRunner(
    os.environ["MOLECULE_INVENTORY_FILE"]
).get_hosts("consumer")


def _inventory_hosts(group):
    runner = testinfra.utils.ansible_runner.AnsibleRunner(
        os.environ["MOLECULE_INVENTORY_FILE"]
    )
    return runner.get_hosts(group)


def test_ceph_manager_runs_off_datastore(host):
    managers = set(_inventory_hosts("mgrs"))
    assert managers
    for group in ("mons", "osds", "mdss", "nfss"):
        assert not managers & set(_inventory_hosts(group))

    short_name = host.check_output("hostname -s").strip()
    with host.sudo():
        containers = host.check_output(
            "podman ps --format '{{.Names}}'"
        ).splitlines()
    assert f"ceph-mgr-{short_name}" in containers


def test_autofs_is_activated_in_sssd(host):
    with host.sudo():
        command = r"""cat /etc/sssd/conf.d/50-nfs-client.conf | \
        egrep -c 'services.*=.*autofs'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout


def test_autofs_service_is_active(host):
    with host.sudo():
        command = r"""systemctl is-active autofs"""
        cmd = host.run(command)
    assert 'active' in cmd.stdout


def test_sssd_krb5_renewal_lines_are_present(host):
    with host.sudo():
        command = r"""grep -c 'krb5_renewable_lifetime = 50d' \
            /etc/sssd/conf.d/50-nfs-client.conf && \
            grep -c 'krb5_renew_interval = 3600' \
            /etc/sssd/conf.d/50-nfs-client.conf"""
        cmd = host.run(command)
    assert '1' in cmd.stdout


def test_sssd_conf_mode_matches_service_expectation(host):
    # sssd.service ExecStartPre enforces `chmod -R g+r /etc/sssd`,
    # the steady-state mode is 0640. The role must target that same mode or it
    # reports changed on every run following an sssd restart.
    with host.sudo():
        cmd = host.run("stat -c '%a' /etc/sssd/conf.d/50-nfs-client.conf")
    assert '640' in cmd.stdout


def test_sssd_configuration_is_valid(host):
    with host.sudo():
        cmd = host.run("sssctl config-check")
    assert cmd.exit_status == 0, cmd.stderr


def test_sssd_service_is_active(host):
    with host.sudo():
        command = r"""systemctl is-active sssd"""
        cmd = host.run(command)
    assert 'active' in cmd.stdout


def test_mountpoint_directory_exists(host):
    with host.sudo():
        command = r"""test -d /mnt/shared && echo present"""
        cmd = host.run(command)
    assert 'present' in cmd.stdout


def test_nfs_is_mounted_through_autofs(host):
    with host.sudo():
        command = r"""
        echo '123ADMin' | \
        kinit admin > /dev/null && \
        mount | \
        grep -c 'on /mnt/shared type autofs'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout


def test_cephfs_pseudo_path_is_mounted(host):
    with host.sudo():
        cmd = host.run(
            "ls /mnt/shared/cephfs-test/ > /dev/null && "
            "findmnt -n -o SOURCE,OPTIONS --target /mnt/shared/cephfs-test/"
        )
    assert cmd.exit_status == 0
    assert f"datastore.{DOMAIN}:/cephfs-test" in cmd.stdout
    assert "sec=krb5p" in cmd.stdout


def test_cephfs_file_round_trip(host):
    path = f"/mnt/shared/cephfs-test/nfs-molecule-{uuid.uuid4().hex}"
    with host.sudo():
        mounted = host.run("ls /mnt/shared/cephfs-test/ > /dev/null")
        assert mounted.rc == 0, mounted.stderr
        mount = host.check_output(
            "findmnt -n -o SOURCE,OPTIONS --target /mnt/shared/cephfs-test"
        )
        assert f"datastore.{DOMAIN}:/cephfs-test" in mount
        assert "sec=krb5p" in mount
        payload = "ceph molecule NFS round trip"
        try:
            host.check_output(f"printf '%s' '{payload}' > {path}")
            assert host.check_output(f"cat {path}") == payload
        finally:
            host.run(f"rm -f {path}")
