# Canonical SIFT serialization

Canonical mode gives a sequence of resolved SIFT records one deterministic UTF-8 representation. Use it to compare data, produce reproducible files or compute content hashes. Ordinary writing remains the default.

## Example

Both inputs below produce the same bytes.

```text
@schema user = id:int name:string active:bool=true
@use user
0x01 "Alice" _
2 Bob false
```

```text
# Two users
name: Alice active: true id: 01
active:false id:2 name:"Bob"
```

Canonical output ends each record with a single LF, including the last one.

```text
active: true id: 1 name: Alice
active: false id: 2 name: Bob
```

## Avin API

```avin
import dev.avinlang.sift

main()
  val source = "z: 0x10 a: 12.500d"
  val text = sift.canonicalize(source).getOrElse(fail("invalid SIFT"))
  assertEq(text, "a: 12.5d z: 16\n")
  assertEq(sift.canonicalize(text).getOrElse(fail("invalid output")), text)
```

| Input | Operation |
|---|---|
| Full SIFT text | `sift.canonicalize(text)` |
| Resolved records | `sift.write(rows, canonical = true)` |
| One derived record | `sift.encode(record, canonical = true)` |
| Scalar or collection in a value envelope | `sift.codec[A]().encode(value, canonical = true)` |
| Incremental output | `sift.SiftWriter(canonical = true)` followed by `write(row)` or `send(sink, record)` |

These operations return a Result. Handle errors before consuming output. The text helper materializes the whole stream. For large inputs, read one resolved record at a time with `SiftInput.next()` and pass it to the canonical writer. Use the same resource limits on both sides. A compact input may expand beyond the output record limit.

## What counts as equivalent

Canonical mode treats object members as unordered, including members of nested objects and maps. Stream order, array order, scalar types, tag names and tagged payloads remain significant. This is a comparison rule for the serialized representation. Avin's `Value` equality remains sensitive to object field order, and canonical writing leaves the original tree unchanged.

Resolve directives in input order **before sorting**. In particular, positional values bind to their original field order. Expand constants and apply declared defaults. Omit comments, whitespace-only lines, metadata, schema declarations and other directives. Equivalent absolute instants, decimal values differing only in scale, and either sign of real zero share a representation.

Canonicalizing an empty or directive-only stream produces zero bytes. An empty record produces `{}` followed by LF. An absent field stays absent unless a schema supplies a default. It is distinct from an explicit null.

## Byte-level rules

1. Encode UTF-8 without a byte-order mark. Emit one self-describing record per line. Use LF only, with no leading or trailing spaces. Every output line must decode independently under the [SIFT Lines profile](stateless.md).
2. Separate a key and its value with a colon and one ASCII space. Separate fields and array elements with one ASCII space. Use no padding inside brackets or braces. Only an empty top-level record has outer braces.
3. Sort every object's keys using the order below. Reject duplicate typed keys and non-scalar keys. Recurse into arrays and tag payloads without changing element order.
4. Use the scalar spellings below. Apply the same spelling to a scalar in key or value position.

### Key order

Compare the ASCII kind names first, in this order.

```text
binary  bool  date  decimal  duration  int  null  real  string  timestamp
```

Within a kind, compare unsigned UTF-8 bytes lexicographically, with a shorter prefix first. For strings use the decoded text before quoting or escaping. For other kinds use the canonical token. This means integer key 10 precedes integer key 2. The string key "1" remains distinct from the integer key 1. No locale, case folding or Unicode normalization applies.

```text
m: {true: y 1d: d 10: a 2: b null: n 1.0: r "1": s}
```

### Scalar spelling

| Kind | Canonical form |
|---|---|
| Null and booleans | `null`, `true`, `false` |
| Integer | Base ten without a plus sign or redundant leading zeros. Hexadecimal input becomes decimal. |
| Real | Finite binary64 only. Both zeros become `0.0`. Use the real-number rule below. |
| Exact decimal | Plain decimal digits with suffix `d`. Drop trailing fractional zeros and a redundant decimal point. Preserve whole-number zeros. Zero becomes `0d`. |
| Date | Gregorian year-month-day with two-digit month and day. Pad years to at least four digits. Use a minus for negative years and a plus above 9999. |
| Timestamp | UTC date, uppercase `T`, two-digit hour, minute and second separated by colons, then `Z`, never a numeric offset. Before the Z, include fractional seconds only if nonzero, dropping trailing zeros from microseconds. |
| Duration | Signed decimal count of microseconds followed by `us`. |
| Binary | Standard padded Base64 inside `b64"..."`, with zero unused bits and no internal whitespace. |
| Tag | `!`, original name, one ASCII space, recursively serialized payload. |

For a nonzero real, start with the shortest significant decimal digits that round-trip to the same binary64 value. Compare fixed-point and normalized scientific spelling. Fixed-point uses a leading zero for magnitudes below one and appends `.0` to whole numbers. Scientific spelling has one digit before the optional fraction, lowercase `e`, and a signed decimal exponent without a plus sign or leading zeros. Choose fewer bytes, preferring fixed-point on a tie. Examples include `1.0`, `1e6` and `1e-6`. Integers, reals and exact decimals therefore remain distinguishable.

### String spelling

Use a bare word whenever the [lexical grammar](grammar.md) resolves it to the same text and it is safe in every record position. Quote empty strings, the standalone underscore, strings starting with `@`, `$` or `!`, and any text containing a character from U+0000 through U+001F or U+007F (including tab, CR and LF), space, double quote, hash, comma, colon, square brackets or braces. Quote any token that would become another type or a lexical error.

Use ordinary double quotes. Escape backslash, double quote, LF, CR and tab as `\\`, `\"`, `\n`, `\r` and `\t`. Escape every other character from U+0000 through U+001F, and U+007F, as `\u{hex}` with lowercase hexadecimal digits and no leading zeros: `\u{0}`, `\u{1b}`, `\u{7f}`. Copy other Unicode scalars unchanged, never as `\u{…}`. Canonical output therefore contains no raw control character except the LF that ends each record. Triple-quoted input becomes ordinary escaped text.

## Limits and verification

Canonical mode rejects running compression and attempts to emit directives. A checkpoint request is redundant because every row already carries its keys. The writer validates each output line against the configured limits. Reapplying canonical serialization to its output must produce identical bytes.

This profile operates on the SIFT value tree. A codec that encodes a set or structural map as an array must supply its own stable element order if it needs order-independent bytes. Application tags remain opaque. For example, two strings inside a custom money tag are not interpreted as equivalent currencies.

For signatures, agree on this profile and its revision before hashing. Include the final LF. Protect any meaningful metadata separately because it does not appear in the canonical bytes. The [test vectors](tests/canonical.avin) cover the Avin implementation. Cross-language agreement still needs independent verification.
