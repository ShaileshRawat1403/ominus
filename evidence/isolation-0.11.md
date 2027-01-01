# Isolation 0.11 VM acceptance
Linux x86_64, kernel 6.18.64, Rust 1.85.1 verified official distribution.
Blood 0.10 native binary unchanged (756120 bytes). Rust broker and seal
built with rustc, no third-party runtime dependencies.
Landlock syscall query returned ENOSYS; new pathname Unix socket creation
was refused. Anonymous Unix socketpair credentials and seccomp filter worked.

Three end-to-end isolation tests pass:
1. Real sealed compute test: same UID direct open succeeds before sealing;
   after seccomp, six probes EPERM, protected file and inherited witness
   unchanged. Kernel per-packet sender credentials reject wrong PID.
   Real MCP caller and independent application invoke the same Blood kernel.
   Two actual receipts, one denied effect, recovered lost acknowledgement
   with independent host perform/verify witness (1 each).
2. Targeted test: wrong-PID process deliberately has the same endpoint and
   attempts initialize + execute an existing preapproved operation. Both
   packets refused, zero artifacts until designated client executes.
3. Required sealed profile rejects regular-file stdout before workload
   execution. No downgrade.

Separate IPC observation, kernel access probe result, and Blood journal/effect
settlement truth. This is scoped to the launched sealed compute process,
not arbitrary agents, distinct OS identities, or universal containment.
