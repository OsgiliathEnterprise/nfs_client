testinfra_hosts = ["idm.osgiliath.test"]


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
        command = r"""echo '123ADMin' | \
        kinit admin > /dev/null && \
        ipa hostgroup-find --hosts=consumer.osgiliath.test | \
        grep -c 'nfsclients'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout


def test_consumer_automount_map_exists(host):
    with host.sudo():
        command = r"""echo '123ADMin' | \
        kinit admin > /dev/null && \
        ipa automountmap-find default auto.consumer.osgiliath.test.net | \
        grep -c 'auto.consumer.osgiliath.test.net'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout


def test_auto_master_key_for_consumer_exists(host):
    with host.sudo():
        command = r"""echo '123ADMin' | \
        kinit admin > /dev/null && \
        ipa automountkey-find default auto.master /net | \
        grep -c '/net'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout
