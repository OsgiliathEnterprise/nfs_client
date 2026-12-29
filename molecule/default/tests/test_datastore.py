import os
import testinfra.utils.ansible_runner
DOMAIN = os.environ.get("MOLECULE_DOMAIN", "nfsc.test")
testinfra_hosts = testinfra.utils.ansible_runner.AnsibleRunner(
    os.environ["MOLECULE_INVENTORY_FILE"]
).get_hosts("datastore")


def test_nfs_is_exported(host):
    with host.sudo():
        command = """exportfs | egrep -c '/var/nfs.*world'"""
        cmd = host.run(command)
    assert '1' in cmd.stdout


def test_nfs_keytab_is_configured(host):
    # Ambient admin tickets are not available, so this query authenticates
    # itself: an NFS service ticket is minted from the host keytab into a
    # throwaway cache, following the NFS server role's scratch-cache pattern,
    # and removed right after the query.
    service = f"nfs/datastore.{DOMAIN}"
    cache = "/tmp/testinfra-nfs-keytab-check.ccache"
    with host.sudo():
        command = (
            f"rm -f {cache}; "
            f"KRB5CCNAME={cache} kinit -k -t /etc/krb5.keytab {service} && "
            f"KRB5CCNAME={cache} ipa service-show {service}; "
            f"rc=$?; rm -f {cache}; exit $rc"
        )
        cmd = host.run(command)
    assert cmd.exit_status == 0
    assert "Keytab: True" in cmd.stdout


def test_nfs_server_is_running(host):
    with host.sudo():
        command = """service nfs-server status | grep -c 'active'"""
        cmd = host.run(command)
    assert int(cmd.stdout.rstrip()) >= 1
