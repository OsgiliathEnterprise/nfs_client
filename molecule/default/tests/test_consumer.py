import os
import testinfra.utils.ansible_runner
DOMAIN = os.environ.get("MOLECULE_DOMAIN", "nfsc.test")
testinfra_hosts = testinfra.utils.ansible_runner.AnsibleRunner(
    os.environ["MOLECULE_INVENTORY_FILE"]
).get_hosts("consumer")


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
        command = r"""test -d /net && echo present"""
        cmd = host.run(command)
    assert 'present' in cmd.stdout


def test_nfs_is_mounted_through_autofs(host):
    with host.sudo():
        command = r"""
        echo '123ADMin' | \
        kinit admin > /dev/null && \
        mount | \
        grep -c 'on /net type autofs'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout
