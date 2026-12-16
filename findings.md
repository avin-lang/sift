# Avin findings

Tested with Avin 0.0.54 on macOS. No confirmed compiler defect was needed to explain the issues below.

## Real parsing loses the reason for failure

`"1e9999".toRealOption()` and `"hello".toRealOption()` both return None. This is awkward for a format where an unquoted word can be a string. The first reader treated overflow as text. The reader now checks numeric syntax separately and returns an error for a numeric token that failed conversion. A diagnostic conversion distinguishing invalid syntax from overflow would simplify this. The boundary test covers this case. The Avin runtime implementation in `runtime/avin/rt/text.sysl` maps both failures and non-finite results to NaN. The string library maps NaN to None, so a successful `toRealOption()` cannot reach the SIFT reader’s non-finite guard with this runtime.

## Duration conversion needs a checked path

Avin represents Duration in signed long microseconds. The standard duration constructors trap when scaling overflows, which would terminate a reader on untrusted input. The literal reader checks the count against long.MinValue and long.MaxValue divided by the positive unit scale before multiplying. The malformed-input test includes 9223372036854775807h. A checked constructor returning Option or Result would remove this manual range check.

## Time precision

Instant, Duration and the timestamp parser work at microsecond precision. The reader rejects a seventh fractional timestamp digit instead of rounding it. The writer renders durations in integer microseconds. Higher precision would need a separate wire representation if a future SIFT revision requires it.

The schema naming, omission and version choices are open questions in the SIFT proposal. They are documented in README.md separately from these Avin API limitations.

## Third-party implementations for tuples and integers

Avin 0.0.54 rejected a generic implementation of SiftEncoder and SiftDecoder for (A, B). The diagnostic reserves implementations covering every tuple of an arity for the core library. The generics specification also reserves blanket implementations for all Integer widths for the core library. Both restrictions prevent deriving codecs for every such field in a third-party library.

The library supplies pairCodec and integerCodec for explicit composition, direct implementations for common widths, and signed/asSigned for arbitrary widths. A named wrapper can use these helpers inside a derived record. See the i13, i257 and pair tests in tests/types.avin.

## Union fields

Avin's union specification disallows naming a union in an impl. An untagged union can also contain branches with the same wire representation. The explicit Codec constructor lets an application supply both directions and choose how to distinguish those branches. The union test preserves the distinction between 1 and the string "1".

## Array specialization

A generic Array[A] implementation overlaps a separate Array[byte] implementation when byte has a codec. Avin also rejects type arguments in an Array pattern. The library dispatches through static encodeArray and decodeArray methods on the element codec. Their defaults implement ordinary arrays and byte overrides them for native SIFT binary.

## Period formatting

Period(2, 3).toString() produces human-readable text such as "2mo 3d". The parser expects ISO text such as "P2M3D". Period.toIsoString supplies that form. This was a SIFT integration mistake, and the fix uses the existing Avin API.

## Stale test executable after a source edit during compilation

During an Avin 0.0.54 unoptimized test build, sift/reader.avin changed to clear buffered fragments on oversized input. The build produced an executable with the old behavior. Running `avin test -O0` again after the edit reused it and failed both multiline overflow tests. Running with a fresh AVIN_CACHE passed all 204 tests. The stale and fresh sift-tests-O0.key files had the same first-line key, `13937c1c28c465eb43d6396927af9ed6`, despite the different executables. Only the stale executable contained the old standalone error text.

This suggests a cache race. The exact compiler cause has not been isolated. To investigate, change a source file after a long build has read it but before the executable is cached, then compare a repeated build against a clean one. The workaround was to retire the stale cached executable and verify against a clean build. Avoid editing the build inputs during verification.
