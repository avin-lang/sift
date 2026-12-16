# SIFT for Avin

Reader and writer for the SIFT design proposal v3. Built and tested with Avin 0.0.54 using the standard library. Run `avin test` here. A sibling application can add `sift { path = "../sift" }` inside the dependencies block of its avin.hocon.

## Typed records

```avin
import sift
import sift.SiftEncoder
import sift.SiftDecoder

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
| bool, byte, i1, i8, i16, int, long, i128, i256, BigInt, real, BigDecimal | Native values with checked integer conversion. Integers outside signed 64-bit range use `!bigint "digits"`. |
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

The tag conventions above are library choices using SIFT v3's extension mechanism. Other readers can preserve them as data. A typed schema validates the wire kind, so use an untyped column for a field that can switch between native and tagged forms.

### Explicit codecs

`sift.encode` and `sift.decode` operate on records. Use `sift.codec[A]()` for a single value, including a scalar or collection. Its encode and decode methods wrap the payload in a record with one field named `value`. Its pack and unpack functions operate directly on the Value tree.

For example, this codec reads and writes a vector of pairs whose first element is a signed 13-bit integer.

```avin
val c = sift.pairCodec(sift.integerCodec[i13](), sift.codec[string]()).vector()
val pairs: Vector[(i13, string)] = [(i13.MinValue, "min"), (i13.MaxValue, "max")]
assert(c.decode(c.encode(pairs).getOrElse(fail("encode"))) == Ok(pairs))
```

Use `sift.signed` and `sift.asSigned[N]` for any signed integer width, or `sift.pair` and `sift.asPair[A, B]` for a pair of supported types. For a validated domain type, call `codec.transform(project, restore)`. For a union or other application-specific representation, pass two functions to `sift.Codec[A](pack, unpack)`. See tests/types.avin for examples. For automatic derivation on an enclosing record, implement SiftEncoder and SiftDecoder on a named wrapper around the unsupported field.

Codecs preserve data values. They do not reconstruct shared object identity, cyclic graphs, executable closures or live resources. The streaming APIs and whole-text APIs expect finite records.

## Streams

- `sift.parse(text)` returns a vector of records. `sift.write(rows)` returns self-describing text. Both return Result. A parse error inside a record starts with `line L, column C:`, the column counting bytes from 1; a record-level error such as an oversized record names the line only. Objects preserve source order and typed keys. Use `row.get("name")` for string fields.
- `sift.SiftInput(source)` accepts an avin.io.Reader. Call `next()` or `nextAs[User]()` until Ok(None). UTF-8 decoding is strict. The caller owns the source. A read, UTF-8, framing or parse error stops the pull reader. Subsequent calls return the first error without reading more bytes. If only the typed conversion fails, the complete record has already been consumed and the next read can proceed.
- For line-based applications, pass each physical line without LF to `sift.SiftReader().push(line)` on the same instance. Ok(None) means a directive, comment, blank line or unfinished record. Call `finish()` at EOF. Inspect `metadata` and `schema` on the reader. An oversized record discards its pending fragments. Resume after an error only if the caller can establish the next logical record boundary and knows the directive state. No automatic resynchronization is attempted.
- A `sift.SiftWriter()` returns one LF-terminated string per successful call to `version()`, `metadata(obj)`, `constant(name, value)`, `define(fields, name)`, `use(name)` or `write(obj)`. Append them in order. Omit the name to activate an anonymous schema. An empty anonymous definition clears it. `writeInto(out, row)` appends the line to an avin StringWriter instead. Use `send(sink, user)` to write a typed record to an avin.io.ByteWriter. The writer refuses any line its reader would refuse: limits, duplicate or structural keys, non-finite reals and values that do not fit an explicit schema. When a sink rejects a send, the writer restores its previous schema. A sink may already have written part of the line. Restore a known record boundary before retrying.
- Pass `sift.Limits(...)` to the reader or writer to set recordBytes (1048576), depth (64), fields per object or schema (1024), definitions per category (256), binaryBytes per value (786432), and expandedValues per record (100000). References and defaults count toward expansion. Input streams buffer one logical record plus read-ahead. Whole-text helpers materialize the stream.

## Decisions for open points in v3

```text
@version 1
@schema user = id:int name:string email:string? active:bool=true
@use user
1 "Sam Lee" null _
@schema
event: logout
```

- The document revision is v3. The only supported wire version directive is the proposal's optional `@version 1`. The latest @meta object replaces the previous one. Constants are stream-scoped, defined once before use, and resolved immediately. Tags carry data only.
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

Inspect `reader.running` and `reader.schema` after each record. Use `sift.write(rows, running = true)` or `sift.SiftWriter(running = true)` for compact output. The default still writes self-describing rows. A change in field names or order, or a value that does not fit its inferred field, starts a new layout with a self-describing row. To repeat field names, call `writer.write(row, checkpoint = true)`. A sole empty map value is written with its field name to distinguish it from an empty record.

### Named schemas and migration

A standalone `=` separates the name from the field list. Spaces or tabs are required on both sides. A default uses an attached `=` without spaces.

| Declaration | Effect |
|---|---|
| `@schema user = id name:string` | Register the layout named user. Leave the active layout unchanged. |
| `@use user` | Activate the previously registered layout. |
| `@schema user id:int` | Activate two fields immediately. The first field is named user. |
| `@schema user=guest id:int` | Activate two fields with guest as the default for user. |
| `@schema event = ...user action:string` | Register a layout that expands user in declaration order. |
| `@schema` | Return to self-describing records. |

This changes the v3 proposal's ambiguous named declaration syntax. Migrate old declarations by inserting a standalone equals sign after the name. For existing streams that depend on the old heuristic, use `sift.parse(text, legacyNames = true)`, `sift.SiftReader(legacyNames = true)` or `sift.SiftInput(source, legacyNames = true)`. Use this option only for old input. It can interpret an untyped first field followed by a typed field or spread as a name. The earlier writer's explicit `@schema @user ...` and `@schema @- ...` forms remain readable in both modes.

Named layouts require at least one field. Duplicate definitions, fields and equal typed keys are errors.

### Values and quoting

- Types are null, number, int, real, bool, string, decimal, date, timestamp, duration, binary, array, map and tag. Aliases are float, datetime and object. Untyped fields allow any value. A typed field requires `?` to accept null. Bare `_` or a missing trailing position requires a default. Quote a literal underscore. Empty objects use `{}`.
- Integers are signed 64-bit, including positive 0x literals within range. Real values must be finite. Exact decimals use d. Durations use integer us, ms, s, m or h. Timestamps require an offset and support microseconds. Standard padded base64 represents bytes.
- Quote strings containing colons. Ordinary strings support escaped double quotes, backslashes, LF, CR and tab. Triple quotes preserve the enclosed text until the next triple quote. Use ordinary escaping to include that delimiter. A hash outside quotes starts a comment.
- Writing preserves data semantics. Comments, schema layout, reference spelling, numeric base, time zone offset and original quoting are not retained by parse/write. For deterministic bytes, use `sift.canonicalize(text)` or `sift.write(rows, canonical = true)`. See [Canonical SIFT serialization](serialization.md) for the exact rules and examples.

## Testing

Run `avin test -O0` and `avin test -O2` for the full suite. The generated cases use fixed seeds so a failing case can be reproduced. Stream tests cover byte splits, partial reads, invalid encodings, limits and failed writes.

For a narrower diagnostic, run `python3 tools/branch_probe.py`. It instruments a disposable copy of the library, calls each test and lists unobserved true or false outcomes with source locations. It samples single-line statement conditions without pattern bindings. It does not measure match arms, individual short-circuit operands, inline expressions or overall statement coverage. Run the regular suite as well.
