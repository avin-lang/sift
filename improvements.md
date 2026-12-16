# SIFT improvements

These recommendations build on the v3 design proposal. The wire conventions still need review before a stable format is published.

## Recommended next steps

### 1. Freeze the lexical grammar

Review the [draft EBNF and token resolution rules](grammar.md) before freezing the wire syntax.

Publish a precise grammar for bare words, numeric ranges, dates, offsets, durations, escapes, comments, delimiters and whitespace. Specify how to distinguish a keyed record from a positional row beginning with a timestamp, quoted string or nested value. Define malformed literal handling and when quoting is mandatory.

Protect old data from reinterpretation. Add future specialized values through explicit tags unless a new wire revision deliberately changes token resolution. Test that quoted strings and previously valid bare strings keep their meanings across versions.

### 2. Define a stateless subset

See the [SIFT Lines proposal](stateless.md) for the wire rules, recovery behavior and acceptance tests.

Specify a profile in which every non-comment physical line is a complete, self-describing UTF-8 record. Allow nested collections and escaped newlines. Exclude multiline literals, implicit positional rows, schema references and constants that depend on earlier lines. A consumer should be able to start at any line, decode it independently and split a file for parallel processing.

### 3. Specify checkpoints and recovery

For stateful streams, consider an optional writer interval for repeating field names. Define what a restart needs to recover, including constants, named schemas, metadata and the active layout. A repeated keyed row alone cannot restore earlier definitions or a previously widened field type.

Specify how a reader verifies a logical record boundary after malformed input, particularly inside triple-quoted strings. Keep fail-fast behavior where the next boundary or directive state is uncertain. Test restarts at checkpoints against uninterrupted decoding.

### 4. Verify canonical serialization across implementations

The Avin writer implements [canonical serialization](serialization.md) for resolved records. Replay the [exact-byte examples](tests/canonical.avin) in a second implementation and compare output, including the final LF. Confirm that serializing canonical output again leaves every byte unchanged before freezing this profile.

### 5. Publish a language-independent conformance suite

Turn every proposal example into a fixture with expected typed values, schema transitions or errors. Include invalid input, ambiguous tokens, omission versus null, overflow, Unicode, multiline strings, chunk boundaries, resource limits and schema composition. Separate portable SIFT cases from Avin-specific tags and adapters. Run the fixtures against a second implementation before declaring the format stable.

### 6. Benchmark representative workloads

Compare self-describing, running and explicit SIFT streams with JSONL, CSV where applicable, and a binary format such as CBOR. Use homogeneous tables, sparse data, nested events and mixed logs. Include raw and compressed payloads, schema overhead and different checkpoint intervals.

Measure encoded size, read and write throughput, time to first record and peak memory. Report dataset generation, hardware, compiler flags, compression settings and repeatability. Keep performance claims provisional until measurements are available.

## Open design questions

- Should general unions such as `string|number|null` be supported, with `T?` as shorthand for `T|null`? Only nullable fields are implemented.
- How should schemas evolve during a stream, and how should unknown directives, tags and future versions be handled?
- Which extension tags should be portable across languages? Which should remain application conventions?
- Should multiline strings, schema composition and constants belong to the core format or optional profiles?

Prioritize a stable grammar, interoperability and measured performance before adding more syntax.
