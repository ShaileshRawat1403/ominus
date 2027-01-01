# OMINUS 0.11: sealed-compute-v1 (Linux x86_64 experiment)

The 0.10 Blood governance kernel remains unchanged. 0.11 adds two deliberately
small native Rust boundaries, without Cargo dependencies:

1. The owner-supervised broker passes one anonymous Unix SEQPACKET endpoint to
   a configured client. Linux SCM_CREDENTIALS on **each packet** binds it to
   the actual launched PID, UID and GID. A second process with the same UID
   and even a copy of the endpoint cannot impersonate the launched process.
   The supervisor retains the child PID until the channel closes. Separate
   principals are fixed by the owner and do not come from request content.
2. A trusted single-threaded preloader loads the runtime and inert workload
   bytes, verifies its inherited broker socket, closes unexpected descriptors,
   and installs a Linux seccomp-BPF default-deny, x86_64 allowlist using
   NO_NEW_PRIVS and TSYNC. Only then does it compile and run the workload.
   It accepts pipe or /dev/null stdio, not regular file, terminal or network
   socket stdio. Reads/writes are bounded to designated FDs; no filesystem
   open/create/delete/rename, file mapping, fork/exec, new sockets, descriptor
   duplication, or arbitrary process access. The broker receives whole
   bounded packets; it closes unexpected received rights and refuses malformed
   frames and wrong credentials. A session timeout terminates hung processes.

This is **scoped OS enforcement for a sealed computation worker**, not a
general-purpose agent sandbox. The owner must launch a trusted preloader
before untrusted computation; the broker alone authenticates IPC but does not
sandbox an arbitrary executable. Do not preload secrets or protected file
mappings, native plugins or user code; trust only the owner-configured pipe
peers, launcher, gateway and host adapter. An unsealed process with the same
OS identity can still access the owner store. Existing 0.10 direct SDK and
MCP adapters remain mediated. Separate OS identity deployment, larger file
capability profiles, authenticated external checkpoints, resource limits and
general agent/process trees remain future work. Do not grant unrelated
authority by treating the profile as an arbitrary sandbox.

The Linux test VM disallows new pathname Unix sockets and reports Landlock
ENOSYS. The anonymous local socketpair and seccomp filter were supported and
tested. This release does not change the VM's system configuration or create
system accounts. It fails closed if the chosen seal cannot install; there is
no downgrade to mediated execution.

## Build and run

Linux x86_64 with Python 3.10+ and a native Blood 0.10 binary at bin/ominus.

```sh
# Rust 1.85.1 used for the test build.
sh isolation/build.sh
python3 isolation/test_isolation.py
python3 isolation/run_demo.py ./isolated-demo
```

The demo creates only disposable owner directories and artifacts. The
acceptance suite uses separate processes and real Blood/MCP wire calls,
not generated status data. Actual proof:
- Same UID, wrong sender PID, deliberately given a copy of the endpoint:
  initialize and execute a preapproved operation refused. No artifact until
  the designated client executes it.
- Baseline unsealed same UID can open the disposable host identity file for
  append. After installing the profile, six direct probes are denied with
  EPERM (append, read, unlink, rename, fork, write to intentionally inherited
  non-IPC descriptor). File and inherited descriptor witness unchanged.
- MCP client requests publication, owner approval is required, exact
  approval leads to a real receipt. A different application records a
  local inventory artifact; post-commit acknowledgement loss is recovered
  via independent file digest and original host verification. Actual host
  invocation witness is one perform and one verify. Explicitly denied
  third principal produces no receipt.
- Required profile refuses a regular-file stdout before workload starts.

For a trusted owner, create the demo policy first:

```sh
python3 sdk/governance/demo.py ./owner-state
```

Then use the owner entry point as a subprocess with **pipe** stdin, stdout
and stderr. Example from Python, with the test's independent app workload:

```python
p = subprocess.Popen([
    sys.executable, "isolation/launch.py",
    "--data", "./owner-state", "--principal", "application",
    "--workload", "isolation/application_workload.py"
], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
   text=True)
p.stdin.write('{"action":"record","key":"unique-key","value":"Inventory +4"}\n')
p.stdin.flush()
result = json.loads(p.stdout.readline())
operation = result["structuredContent"]["id"]
p.stdin.write(json.dumps({"action":"commit","id":operation})+"\n")
p.stdin.flush()
print(p.stdout.readline())
p.stdin.close()
p.wait()
```

The workload can use the preloaded `channel` to make structured calls; no
owner methods are available. Do not pass credentials in workload arguments
or grant shell capabilities. The example is a narrow compute-only integration
profile, not a drop-in runner for arbitrary agents that need imports, files,
processes or network. The 0.10 MCP gateway remains the more general **mediated**
integration.

The independent evidence export records IPC and OS probe observations separately
from the existing hash-chained Blood decisions and receipts. IPC observations
are trusted local acceptance logs, not cryptographic remote attestation.
