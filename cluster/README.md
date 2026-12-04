# SimForge Slurm cluster (lab)

| VM | IP | Role |
| --- | --- | --- |
| web | 192.168.56.10 | App server (d3VIEW role), NFS client |
| slurm-ctl | 192.168.56.11 | slurmctld, NFS server (/shared) |
| slurm-node1 | 192.168.56.21 | slurmd, 2 CPU, 1.5 GB |
| slurm-node2 | 192.168.56.22 | slurmd, 2 CPU, 1.5 GB |

Slurm 22.05.11 (EPEL), munge 0.5.13, Rocky Linux 9.9.

## Build steps
1. Clone `web`, then on each clone: set hostname, static IP (nmcli), new machine-id, new SSH host keys, disable Docker.
2. `/etc/hosts` with all four names on every VM.
3. firewalld: `--zone=trusted --add-source=192.168.56.0/24` on cluster VMs.
4. Fixed service users on all Slurm VMs: munge 900, slurm 901 (before installing packages).
5. `dnf install epel-release`, enable CRB; install munge + slurm (+ slurmctld/slurmdbd on ctl, slurmd on nodes).
6. One munge key (1024 random bytes), identical on all nodes, munge:munge 0400. Test: `munge -n | ssh <node> unmunge`.
7. `slurm/slurm.conf` identical on all nodes; `systemctl enable --now slurmctld` (ctl) / `slurmd` (nodes).
8. NFS: `nfs/shared.exports` on slurm-ctl; clients mount `slurm-ctl:/shared /shared nfs defaults,_netdev,nfsvers=4.2 0 0`.
9. chronyd enabled everywhere (munge credentials expire after ~5 min).
10. Shared software: solver in `/shared/apps/heat2d`, Python venv in `/shared/apps/venv`.

## MPI settings used in job scripts
`OMPI_MCA_pml=ob1`, `OMPI_MCA_btl=self,vader,tcp`, `OMPI_MCA_btl_tcp_if_include=enp0s8`, `OMPI_MCA_oob_tcp_if_include=enp0s8`
(otherwise Open MPI auto-selects libfabric/PSM3 on the NAT interface and multi-node jobs abort).

## Lessons
- Jobs without `--mem` took a whole node's memory: added `DefMemPerCPU=500`.
- Node "not responding" after munge stopped: socket missing in slurmd.log; start munge, restart slurmd.
