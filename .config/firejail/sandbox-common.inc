# Only the trusted mount builder runs here. Load Firejail's seccomp BPF
# at the final exec boundary, after Bubblewrap has finished its mounts.
allow-bwrap
caps.drop all
nonewprivs
ipc-namespace
net none
private-tmp
deterministic-shutdown
deterministic-exit-code
