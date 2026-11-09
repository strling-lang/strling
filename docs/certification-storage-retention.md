# Certification storage retention

Production and nonperformance-readiness controllers keep durable producer
objects outside their isolated compiler worktrees. They write a small
`storage-retirement.json` alongside those objects, bound to the exact source
SHA, purpose, controller PID and terminal state. A successful clean run becomes
ready for retirement review only after an independent read verifies every
exported object's size and SHA-256. An empty inventory does not qualify.
This sidecar supplies no certification authority and cannot authorize deletion.

The record lists exact ordinary Cargo `deps` and `incremental` leaves. A later
cleanup must freshly clear active owners/leases, source changes, required subject
and path references, hard links and exclusive access before deleting any file.
Failed runs retain diagnostics until their investigation closes. Protected
evidence, final libraries/packages, offline inputs and unique research never
inherit scratch eligibility from their parent directory. Retire an entire
registered worktree only through Git's supported lifecycle. Production success
uses a non-forced removal after evidence verification only when a separate
ignored-file inventory is empty. Ignored outputs or unique changes remain for
explicit leaf-level review. Nonperformance
readiness retains its review workspace and supplies the same retirement record.

Optional Cargo incremental state has an explicit zero-byte budget in these
no-reuse controllers (`CARGO_INCREMENTAL=0` overrides inherited settings).
Expensive active builds retain their ordinary intermediates until completion;
they cannot borrow another run's outputs. Before admission, both guest free
space and the Windows volume physically backing WSL must meet the existing
112 GiB contract. Stage boundaries check both against the existing emergency
reserve. Unknown backing mappings fail closed. No tool shuts down WSL, trims,
compacts, repairs or changes its disk format to satisfy admission.

Review retired scratch after terminal evidence verification rather than retain
complete build trees indefinitely. Keep reusable downloads/toolchains by exact
lock/checksum requirements and measured rebuild cost; never clear them merely
to satisfy a threshold. Periodic capacity review can use these small records
without re-scanning compiler payloads. All preserved historical evidence and
signed retention/custody contracts keep their original requirements.
