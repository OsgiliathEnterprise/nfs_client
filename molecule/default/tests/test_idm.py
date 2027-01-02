import os
import testinfra.utils.ansible_runner
DOMAIN = os.environ.get("MOLECULE_DOMAIN", "nfsc.test")
testinfra_hosts = testinfra.utils.ansible_runner.AnsibleRunner(
    os.environ["MOLECULE_INVENTORY_FILE"]
).get_hosts("ipaservers")


def test_nfsclients_hostgroup_exists(host):
    with host.sudo():
        command = r"""echo '123ADMin' | \
        kinit admin > /dev/null && \
        ipa hostgroup-show nfsclients | \
        grep -c 'Host-group: nfsclients'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout


def test_consumer_is_member_of_nfsclients_hostgroup(host):
    with host.sudo():
        command = rf"""echo '123ADMin' | \
        kinit admin > /dev/null && \
        ipa hostgroup-find --hosts=consumer.{DOMAIN} | \
        grep -c 'nfsclients'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout


def test_consumer_automount_map_exists(host):
    with host.sudo():
        command = rf"""echo '123ADMin' | \
        kinit admin > /dev/null && \
        ipa automountmap-find default auto.consumer.{DOMAIN}.mntshared | \
        grep -c 'auto.consumer.{DOMAIN}.mntshared'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout


def test_auto_master_key_for_consumer_exists(host):
    with host.sudo():
        command = r"""echo '123ADMin' | \
        kinit admin > /dev/null && \
        ipa automountkey-find default auto.master /mnt/shared | \
        grep -c '/mnt/shared'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout
