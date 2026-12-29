# STRling shared JVM bridge

[Website](https://strling-lang.github.io/) · [Docs](https://strling-lang.github.io/docs/) · [Packages](https://strling-lang.github.io/packages/)

`io.github.strling-lang:strling-jvm:4.0.3` is the single semantic-free JVM bridge used by
the Java and Kotlin adapters. It maps the governed `strling.c-abi` v1 through
JNA and projects strict JSON values into immutable Java collections.

## Runtime contract

Load a native library by absolute path:

```java
try (NativeClient client = NativeClient.load(nativePath.toAbsolutePath())) {
    Object description = client.describe();
}
```

The bridge verifies ABI version 1 before executing requests, bounds request and
response sizes, rejects malformed UTF-8/JSON and duplicate keys, releases every
owned response through the same native descriptor, and distinguishes load,
ABI, transport, lifecycle, and canonical protocol errors. `NativeClient` is
immutable and reentrant. Closing it prevents later calls but does not promise
deterministic JVM native-library unload.

There is no current-directory, `PATH`, system-library, registry-download, or
network fallback. The certified artifacts contain no native classifier; the
caller supplies the platform library. P17-T04 executed Windows x86_64 only and
does not infer Linux, macOS, or alternate-architecture runtime support.

## Dependencies and release graph

The exact runtime graph is checked in at
[`tests/adapters/3.0/release-graph.json`](https://github.com/strling-lang/strling/blob/main/tests/adapters/3.0/release-graph.json).
JNA 5.19.1 uses its Apache-2.0 license branch. Jackson 2.18.11 is pinned after
live advisory remediation. Java and Kotlin share this bridge and may not carry
an alternate JNA/JNI/Panama or semantic route.

No package publication or native distribution is performed by the migration
certification.

## Build the native runtime and bridge

After preparing the governed toolchains and dependency caches with
`./strling setup all`, build from the repository root:

```text
python tooling/native_release_build.py --source-root . --target-dir bindings/interop/target
python tooling/jvm_adapter_package.py --install-product --skip-tests
```

The native helper uses locked dependencies and Rust 1.75. The resulting Windows
library is `bindings/interop/target/release/strling_interop.dll`; pass its absolute
path to `NativeClient.load`. The shared bridge helper installs the canonical JAR
bytes required by Kotlin's strict dependency verification. Its reviewed
source-build compiler identities cover JDK 11 and 21; the release build uses the
governed JDK 21 Windows x86_64 scope. Obtain the native sources from the exact Git
revision authenticated by the package provenance. Supplied native bytes remain
subject to release checksum and signature verification.

## Product compatibility

Fourth Edition packages require the exact 4.0.3 native product identity in
addition to ABI 1 and protocol 1.0.0. Dynamic loaders check the bounded binary
product marker before loading; installed CMake packages check their static
archive during configuration. Unmarked older kernels and mismatched product
versions fail closed. This package check does not authenticate arbitrary local
files; release checksums and signed evidence authenticate distribution bytes.
The compiler semantics and versioned ABI/protocol are unchanged.
