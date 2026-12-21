# SIFT

**SIFT — Structured Interchange Format for Transmission** — is a lightweight, human-readable text format for exchanging data between servers and programs. It combines the compactness of CSV, the expressiveness of JSON and the streamability of JSON Lines. Its guiding principle is **optional structure, explicit semantics and minimal syntax**: sift out the clutter, preserve the data.

This repository holds the specification of SIFT v1 and its implementation in Avin.

## Progressive structure

A record can be self-describing, positional under an untyped schema, or positional under a typed schema, and one stream can move between these levels. The three streams below hold the same two records.

```text
id: 1 name: Alice active: true
id: 2 name: "Bob Smith" active: false
```

```text
@schema id name active
1 Alice true
2 "Bob Smith" false
```

```text
@schema id:int name:string active:bool
1 Alice true
2 "Bob Smith" false
```

Types are optional field by field, as in `@schema id:int name active:bool`. An untyped field keeps the type its token spells. A declared type validates a value and never silently converts it.

## Minimal syntax

Whitespace separates fields and array elements, with no commas. Quotes are needed only for strings that contain whitespace or delimiters or that would read as another kind of value. Arrays and nested objects use explicit brackets and braces.

```text
id: 1 roles: [admin editor] address: {city: Montreal country: Canada}
```

Each record is one line. The only exception is a triple-quoted multiline string, which keeps its line breaks as data.

```text
id: 1 message: """Server restarted successfully.
All services operational."""
```

## Native types

Beyond strings, integers, reals, booleans and null, SIFT writes common server-side values directly: dates, timestamps, exact decimals, binary data, durations and hexadecimal integers. Quoting a literal keeps it a string.

```text
date: 2026-12-14 time: 2026-12-14T19:00:00Z amount: 19.99d data: b64"SGVsbG8=" duration: 250ms address: 0xFF00
```

Maps keep the types of their keys, so `200` and `"200"` are different keys.

```text
status: {200: OK 404: "Not Found"}
```

Tags attach an application meaning to a value without new syntax. They are data, not constructors.

```text
price: !money "19.99 CAD" location: !point [45.50 -73.57]
```

## Schemas, constants and metadata

Named schemas let several record layouts share a stream. `@schema name = fields` declares one, `@use` selects it, and a bare `@schema` returns to self-describing records. A field may be nullable (`?`) or have a default (`=`), and `...name` expands an earlier schema's fields in order.

```text
@schema user = id:int name:string email:string? active:bool=true
@schema event = time:timestamp action:string
@use user
1 Alice null _
2 Bob "bob@example.com" false
@use event
2026-12-14T19:00:00Z login
@schema
event: shutdown reason: maintenance
```

```text
@schema base = id:int time:timestamp
@schema audit = ...base action:string
```

Constants give a value a name. Comments and directives carry information about the stream without being mistaken for records.

```text
# Application event log
@version 1
@meta source: server01
@const timeout 30s
@const host localhost
server: api timeout: $timeout host: $host
```

## Intended applications

- Streaming HTTP responses and server-to-server interchange
- Structured application logs and telemetry
- Interprocess communication and command pipelines
- Database import and export, and heterogeneous event streams

## Compared with other formats

- **JSON Lines.** Positional rows avoid repeating field names, and native literals keep dates, decimals, durations and binary data from collapsing into strings. In [the recorded benchmark](bench/RESULTS.md), SIFT with a running or explicit schema was 0.577 of the JSONL size on a table of 100 000 rows and 0.635 on 50 000 log lines, but only 0.717–0.827 on sparse nested events. After gzip the difference shrinks to 0.86–0.97 of JSONL gzip. In the same benchmark this Avin writer was faster than the Avin json package in every case (1.2–2.0x the records per second); reading a dynamic tree was slower (0.51–0.84x), and typed reads of a running layout ran at 0.80–1.11x of typed JSONL. In exchange for compactness, a positional row depends on earlier directives, so a reader cannot start at an arbitrary line the way it can with JSONL; [SIFT Lines](stateless.md) is a stateless profile for when that matters.
- **CSV.** Nested and heterogeneous records are first-class, values are typed, and quoting and escaping are specified once rather than per dialect.
- **YAML.** SIFT keeps optional quoting, comments, nested collections and rich scalar types, but has no indentation-sensitive grammar, anchors, aliases, merge keys or implicit type coercion. Explicit delimiters and fixed lexical rules keep a parser small, which suits incremental server-side decoding.

Schemas remain optional, so a producer can start with self-describing records and adopt stronger contracts later.

## Specification

- [Lexical grammar](grammar.md): tokens, strings and escapes, numbers, dates, timestamps, binary, token resolution and record context.
- [Canonical serialization](serialization.md): one deterministic byte sequence for a sequence of records.
- [SIFT Lines](stateless.md): a stateless profile in which every line is a complete record.
- The sections below specify stream state: versions, metadata, constants, running and named schemas, and values.

## Stream state

```text
@version 1
@schema user = id:int name:string email:string? active:bool=true
@use user
1 "Sam Lee" null _
@schema
event: logout
```

- This is SIFT v1. The optional `@version 1` directive declares it; any other version is an error. The latest `@meta` object replaces the previous one. Constants are stream-scoped, defined once before use, and resolved immediately. Tags carry data only.

### Running schemas

A self-describing record with string keys is both data and a layout for later positional records. The reader infers field order and types automatically.

```text
id:1 name: "Alice Smith" email: null
2 bob null
3 Carol "carol@example.com"
4 Daniel null
```

The first row establishes `id:number name:string email:null`. The third row widens email to `string?`. A null appearing after a concrete value also makes that field nullable. No other type change is implicit. Integers and reals share `number` while retaining their original value types. Exact decimals remain separate. Inferred arrays, maps and tags validate the outer kind only. Positional records must supply every field. A rejected record leaves the previous schema intact.

A new self-describing record replaces the inferred layout. An empty record `{}` or a record with non-string keys clears it. Comments, metadata and named declarations leave it intact. An explicit anonymous schema or `@use` selects strict positional validation until another directive changes the layout. Explicit `x:null` accepts only null. A bare `@schema` clears either kind of layout.

### Named schemas

A standalone `=` separates the name from the field list. Spaces or tabs are required on both sides. A default uses an attached `=` without spaces.

| Declaration | Effect |
|---|---|
| `@schema user = id name:string` | Register the layout named user. Leave the active layout unchanged. |
| `@use user` | Activate the previously registered layout. |
| `@schema user id:int` | Activate two fields immediately. The first field is named user. |
| `@schema user=guest id:int` | Activate two fields with guest as the default for user. |
| `@schema event = ...user action:string` | Register a layout that expands user in declaration order. |
| `@schema` | Return to self-describing records. |

Named layouts require at least one field. Duplicate definitions, fields and equal typed keys are errors. A field name never starts with `@`.

### Values and quoting

- Types are null, number, int, real, bool, string, decimal, date, timestamp, duration, binary, array, map and tag, each with exactly that one spelling. Untyped fields allow any value. A typed field requires `?` to accept null. Bare `_` or a missing trailing position requires a default. Quote a literal underscore. Empty objects use `{}`.
- Integers are signed 64-bit, including positive 0x literals within range. Real values must be finite. Exact decimals use d. Durations use integer us, ms, s, m or h. Timestamps support microseconds and require an offset that is exactly `Z` or `±HH:MM`, such as `2024-02-29T12:30-05:00`; a zero offset is spelled `Z`, so `+00:00`, `-00:00` and `+0530` are errors. Standard padded base64 represents bytes.
- Quote strings containing colons. Ordinary strings support the escapes `\"`, `\\`, `\n`, `\r`, `\t` and `\u{hex}`, which names any Unicode scalar value with one to six hex digits, as in `"caf\u{e9} \u{1F600}"`. A control character other than tab (U+0000–U+001F and U+007F) must be escaped in an ordinary string. Triple quotes preserve the enclosed text, including raw LF, CR and tab, until the next triple quote; other control characters are errors there. Use ordinary escaping to include that delimiter. A hash outside quotes starts a comment.
- Writing preserves data semantics. Comments, schema layout, reference spelling, numeric base, time zone offset and original quoting are not retained by parse/write. The writer spells control characters as `\n`, `\r`, `\t` or `\u{hex}` and never writes one raw. For deterministic bytes, use `sift.canonicalize(text)` or `sift.write(rows, canonical = true)`. See [Canonical SIFT serialization](serialization.md) for the exact rules and examples.

# The Avin library

Requires Avin 0.0.81 or later and nothing beyond its standard library. Run the tests as described under [Testing](#testing). Add the package to a project and import it:

```text
avin add github.com/avin-lang/sift
```

```avin
import dev.avinlang.sift
```

## Typed records

```avin
import dev.avinlang.sift
import dev.avinlang.sift.SiftEncoder
import dev.avinlang.sift.SiftDecoder

data User(id: int, name: string, roles: Vector[string], email: Option[string]) derives SiftEncoder, SiftDecoder

main()
  val user = User(7, "Sam Lee", ["admin", "editor"], None)
  val text = sift.encode(user).getOrElse(fail("encode failed"))
  val copy = sift.decode[User](text).getOrElse(fail("decode failed"))
  println(copy.name)
```

The example prints `Sam Lee`. Both functions return a `Result` with a string error. Use a match or propagate with `?` to keep the diagnostic. Encoding writes one record with a final LF. Decoding requires exactly one data record, allowing directives and comments.

Derive either trait independently on data types and classes. Generic and recursive fields use their own codecs. Unknown fields are ignored. Derived decoders reject duplicate input field names, multiple active fields claiming the same wire name, and ambiguous variant labels. Omitted fields do not claim names. Missing fields use their declared defaults or the type's `whenMissing()` implementation. An absent option defaults to None.

- `@SiftTag("kind")` selects a sum type's discriminator field. The default is `type`. Reserve that key for the variant label.
- `@SiftKey("wire_name")` renames a field or variant.
- `@SiftOmit` skips a field when writing and ignores it on input. Supply a default or a type that can handle missing values.

### Built-in codecs

| Avin type | Wire representation |
|---|---|
| bool, byte, every integer width (i1 to i256, int, long), BigInt, real, BigDecimal | Native values with checked integer conversion. Integers outside signed 64-bit range use `!bigint "digits"`. |
| Tuples of 2 to 6 elements | An array of exactly that many items |
| char, string | String, with exactly one Unicode scalar for char |
| Date, Instant, Duration | Native date, UTC timestamp or integer microseconds |
| Time, DateTime, Zoned, Period, Uuid | String payloads tagged `!time`, `!datetime`, `!zoned`, `!period`, `!uuid` |
| unit, Option | Null for unit and None. Some normally writes its payload. `!some` escapes null or an existing `!some` tag, preserving nested options. |
| Either, Result | `!left` or `!right`, and `!ok` or `!err`, followed by the payload |
| Array[byte] | Base64 binary |
| Other Array, Seq, ArraySeq, Vector, List, Queue, Deque, Buffer | Arrays in iteration order |
| Set, HashSet, TreeSet, OrderedSet, SeqSet | Arrays rebuilt with the destination set's uniqueness and ordering rules |
| Map, HashMap, TreeMap, OrderedMap, SeqMap | Native map when all keys are scalar. Structural or tagged keys use `!entries [[key value] ...]`. Duplicate decoded keys are errors. |
| Value | The dynamic tree, including application tags |

The tag conventions above are library choices using SIFT's tag mechanism. Other readers can preserve them as data. A typed schema validates the wire kind, so use an untyped column for a field that can switch between native and tagged forms.

### Explicit codecs

`sift.encode` and `sift.decode` operate on records. Use `sift.codec[A]()` for a single value, including a scalar or collection. Its encode and decode methods wrap the payload in a record with one field named `value`. Its pack and unpack functions operate directly on the Value tree.

Every integer width, `i1` to `i256` and any between, has an encoder and decoder of its own, as does every tuple of two to six elements whose elements have them; a tuple is an array of exactly that many items. For example, this codec reads and writes a vector of pairs whose first element is a signed 13-bit integer.

```avin
val c = sift.codec[Vector[(i13, string)]]()
val pairs: Vector[(i13, string)] = [(i13.MinValue, "min"), (i13.MaxValue, "max")]
assert(c.decode(c.encode(pairs).getOrElse(fail("encode"))) == Ok(pairs))
```

For a union or other application-specific representation, pass two functions to `sift.Codec[A](pack, unpack)`. `codec.transform(project, restore)` gives a `Codec[B]` that packs a `B` as `project` turns it into an `A` and unpacks it through `restore`, which can refuse the value; use it to read and write a validated value on its own. A `Codec` is not an encoder or decoder: derivation never consults one, so a derived record cannot have a field read through a codec's `transform`. To give such a field a representation, implement SiftEncoder and SiftDecoder on its type, or on a named wrapper around it; a decoder can read the underlying value with `A.decode(r)` and refuse it with an `Err`. See tests/types.avin for examples.

Codecs preserve data values. They do not reconstruct shared object identity, cyclic graphs, executable closures or live resources. The streaming APIs and whole-text APIs expect finite records.

## Streams

- `sift.parse(text)` returns a vector of records. `sift.write(rows)` returns self-describing text. Both return Result. A parse error inside a record starts with `line L, column C:`, the column counting bytes from 1; a record-level error such as an oversized record names the line only. Objects preserve source order and typed keys. Use `row.get("name")` for string fields.
- `sift.decodeAll[User](text, limits)` decodes every record of a text straight to `User`, without building a tree for it, under the same directives, layouts and limits as `parse`. A record that is not a `User` is an error at the line and column where the decoder found it out; an error in the text wins over a decoding error and is reported exactly as `parse` reports it. On a `SiftReader`, `readAllAs[User](text)` does the same from the reader's current directive and layout state, and `pushAs[User](line)` is `push` decoding the record a line completes.
- `sift.fromValue[User](value)` decodes a Value tree already in memory, such as a field of a parsed record, a constant or a tree built by hand. Nothing in a tree counts against limits.
- A custom `SiftDecoder` implements `static decode(r: SiftPull) -> Result[Self, string]`, reading exactly one value from the pull reader: `value()` takes it whole as a tree, `skip()` reads past it, `isNull()` and `peekTag()` look at it without reading, `tag()` reads its tag and makes the payload the next value, `beginObject()` then `nextField()` (a string key) or `nextKey()` (the key as the next value) walks an object's entries, and `beginArray()` then `nextItem()` walks an array's items. A pull reader enforces every limit the parser enforces.
- `sift.SiftInput(source)` accepts an avin.io.Reader. Call `next()` or `nextAs[User]()` until Ok(None). UTF-8 decoding is strict. The caller owns the source. A read, UTF-8, framing or parse error stops the pull reader. Subsequent calls return the first error without reading more bytes. If only the typed conversion fails, the error names the line and column as `pushAs` does, the complete record has already been consumed and the next read can proceed.
- For line-based applications, pass each physical line without LF to `sift.SiftReader().push(line)` on the same instance. Ok(None) means a directive, comment, blank line or unfinished record. Call `finish()` at EOF. Inspect `metadata` and `schema` on the reader. An oversized record discards its pending fragments. Resume after an error only if the caller can establish the next logical record boundary and knows the directive state. No automatic resynchronization is attempted.
- A `sift.SiftWriter()` returns one LF-terminated string per successful call to `version()`, `metadata(obj)`, `constant(name, value)`, `define(fields, name)`, `use(name)` or `write(obj)`. Append them in order. Omit the name to activate an anonymous schema. An empty anonymous definition clears it. `writeInto(out, row)` appends the line to an avin StringWriter instead. Use `send(sink, user)` to write a typed record to an avin.io.ByteWriter. The writer refuses any line its reader would refuse: limits, duplicate or structural keys, non-finite reals and values that do not fit an explicit schema. When a sink rejects a send, the writer restores its previous schema. A sink may already have written part of the line. Restore a known record boundary before retrying.
- Pass `sift.Limits(...)` to the reader or writer to set recordBytes (1048576), depth (64), fields per object or schema (1024), definitions per category (256), binaryBytes per value (786432), and expandedValues per record (100000). References and defaults count toward expansion. Input streams buffer one logical record plus read-ahead. Whole-text helpers materialize the stream.

### Running output

Inspect `reader.running` and `reader.schema` after each record. Use `sift.write(rows, running = true)` or `sift.SiftWriter(running = true)` for compact output. The default still writes self-describing rows. A change in field names or order, or a value that does not fit its inferred field, starts a new layout with a self-describing row. To repeat field names, call `writer.write(row, checkpoint = true)`. A sole empty map value is written with its field name to distinguish it from an empty record.

## Testing

Run `avin test -O0` and `avin test -O2` for the full suite. [tests/examples.avin](tests/examples.avin) checks every example in this README and in grammar.md. The generated cases use fixed seeds so a failing case can be reproduced. Stream tests cover byte splits, partial reads, invalid encodings, limits and failed writes.

For a narrower diagnostic, run `python3 tools/branch_probe.py`. It instruments a disposable copy of the library, calls each test and lists unobserved true or false outcomes with source locations. It samples single-line statement conditions without pattern bindings. It does not measure match arms, individual short-circuit operands, inline expressions or overall statement coverage. Run the regular suite as well.

## License

ISC. See [LICENSE](LICENSE).
