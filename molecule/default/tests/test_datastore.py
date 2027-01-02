import json
import os
import testinfra.utils.ansible_runner

DOMAIN = os.environ.get("MOLECULE_DOMAIN", "nfsc.test")
REALM = DOMAIN.upper()
testinfra_hosts = testinfra.utils.ansible_runner.AnsibleRunner(
    os.environ["MOLECULE_INVENTORY_FILE"]
).get_hosts("datastore")


def _node_name(host):
    return host.check_output("hostname -s")


def test_nfs_gateway_is_running(host):
    with host.sudo():
        service = host.service(f"ceph-nfs@{_node_name(host)}")
    assert service.is_running


def test_nfs_export_uses_cephfs_pseudo_path(host):
    with host.sudo():
        cmd = host.run("cat /etc/ganesha/export.d/cephfs-test.conf")
    assert cmd.exit_status == 0
    assert 'Pseudo = "/cephfs-test";' in cmd.stdout
    assert "Name = CEPH;" in cmd.stdout
    assert "SecType = krb5p;" in cmd.stdout


def test_nfs_keytab_is_configured(host):
    service = f"nfs/datastore.{DOMAIN}"
    with host.sudo():
        cmd = host.run("klist -k /etc/krb5.keytab")
    assert cmd.exit_status == 0
    assert f"{service}@{REALM}" in cmd.stdout


def test_nfs_gateway_listens_on_2049(host):
    with host.sudo():
        cmd = host.run("ss -ltn | grep -c ':2049'")
    assert int(cmd.stdout.rstrip()) >= 1


def _ceph_json(host, *arguments):
    node = host.check_output("hostname -s").strip()
    command = "podman exec ceph-mon-{} ceph {} -f json".format(
        node, " ".join(arguments)
    )
    with host.sudo():
        return json.loads(host.check_output(command))


def test_ceph_cluster_health(host):
    status = _ceph_json(host, "status")
    assert len(status["quorum"]) == 1
    assert status["mgrmap"]["available"]

    osds = _ceph_json(host, "osd", "stat")
    assert osds["num_osds"] == 1
    assert osds["num_up_osds"] == 1
    assert osds["num_in_osds"] == 1

    pgstat = _ceph_json(host, "pg", "stat")["pg_summary"]
    pg_states = {
        state["name"]: state["num"]
        for state in pgstat["num_pg_by_state"]
    }
    assert pgstat["num_pgs"] == pg_states.get("active+clean", 0)

    filesystems = _ceph_json(host, "fs", "dump")["filesystems"]
    assert any(
        daemon["state"] == "up:active"
        for filesystem in filesystems
        for daemon in filesystem["mdsmap"]["info"].values()
    )
