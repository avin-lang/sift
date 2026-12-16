# SIFT Lines

**Draft proposal for a stateless SIFT profile** · Suggested extension `.siftl`

Every data line is a complete, self-describing record. A reader can decode any line in isolation and get exactly the same record it would get by reading the entire stream.

```text
# Application log
time: 2026-12-15T09:00:00Z event: login user: Alice
time: 2026-12-15T09:00:01Z event: request status: 200 elapsed: 12ms
time: 2026-12-15T09:00:02Z event: error detail: "first line\nsecond line"
```

A worker can read the last line without seeing the comment or the preceding events. The decoded detail contains a newline, while the record occupies one physical line.

Use SIFT Lines for logs, message queues, indexed files and parallel imports. Repeating field names costs space. Full SIFT remains useful when compact positional rows and shared definitions matter more than independent access.

## Compatibility guarantee

Every valid SIFT Lines document must also be valid full SIFT. Given the same wire revision and resource limits, both readers must emit the same ordered sequence of typed records. This includes key types, field order, exact decimals, binary data and tags.

Full SIFT may infer a running schema from a keyed record. SIFT Lines never uses that inference. Each subsequent record supplies its own keys. For example, full SIFT accepts both lines below together. SIFT Lines rejects the second line, even when it immediately follows the first.

```text
id: 1 name: Alice
2 Bob
```

Select the profile through the reader configuration, file convention or surrounding protocol. There is no in-band header. A stream that begins with self-describing records can still switch to positional rows later, so its first line cannot establish the profile.

## Wire rules

SIFT Lines uses the [SIFT lexical grammar](grammar.md) with a restricted set of productions. It introduces no new tokens.

| Feature | SIFT Lines rule |
|---|---|
| Encoding and framing | Strict UTF-8. LF ends a physical line. Accept CRLF and a final complete line without LF. |
| Records | Require keyed fields or the empty record `{}`. Each line may have a different layout. |
| Blank lines and comments | Allow blank lines, comment-only lines and trailing comments. They emit no additional records. |
| Values | Allow native scalars, nested objects, arrays, typed scalar keys and explicit tags. Apply the same range and duplicate-key checks as full SIFT. |
| Strings | Allow bare and ordinary quoted strings, including escaped newlines. Reject triple-quoted strings even when both delimiters occur on one line. |
| Directives | Reject every directive, including `@schema`, `@use`, `@const`, `@meta` and `@version`. |
| References | Reject constant references anywhere, including keys, nested collections and tagged payloads. |
| Positional rows | Reject positional records and omission slots. A keyed field may contain an explicit null. |

These restrictions apply to tokens, not arbitrary character sequences. For example, `note: "$host"` is valid text, while `note: $host` is a forbidden reference. A tag such as `!money` remains data even when the reader has no application codec for it.

### EBNF subset

The following productions replace the corresponding rules in the full grammar for this profile. All other referenced productions retain their definitions. The restrictions apply recursively through `field`, `object`, `array` and `tagged`.

```ebnf
stream    = (line lf)* line ;
line      = gap (statement gap)? comment? ;
statement = keyed | empty-record ;
key       = scalar ;
value     = scalar | tagged | array | object ;
scalar    = quoted | binary | boolean | null
          | hex-integer | integer | decimal | duration | timestamp | date
          | real | bare-string ;
```

### Examples

| Physical line | Result |
|---|---|
| `id: 7 roles: [admin editor] prefs: {theme: dark}` | One nested record |
| `codes: {200: OK "200": text}` | Integer and string keys stay distinct |
| `price: !money "19.99 CAD" memo: null` | Tagged value and explicit null |
| `text: "a#b" # note` | The hash inside the string is data |
| `{}` | One empty record |
| `# batch two` | No record |
| `@schema id:int name:string` | Error, directive |
| `7 Alice` | Error, positional row |
| `items: [{host: $host}]` | Error, nested reference |
| `text: """hello"""` | Error, triple-quoted string |
| `items: [1 2` | Error on this line, even if the next line begins with a closing bracket |

## Reading and recovery

A reader can track byte offsets, physical line numbers and limits for diagnostics. Previously decoded records must never influence how it interprets a new line.

1. Frame the input on LF bytes before decoding each line as UTF-8. An LF byte cannot be part of a multibyte UTF-8 character.
2. Enforce the record byte limit while reading. On overflow, stop buffering. If recovery is requested, discard the rest of that line through its LF.
3. Decode and validate the entire line before emitting a record. Report an error with the physical line number and, where available, the byte position.
4. Stop on the first error by default. An opt-in recovery mode may report the bad line and resume at the next verified boundary. Never silently skip errors or reinterpret a suffix as a new record.

A broken connection or other I/O failure may leave the boundary unknown. Resume only once the transport or caller supplies a verified boundary. A deleted LF may merge records, so recovery cannot guarantee reconstruction of the original data.

For parallel reads, assign each worker a half-open byte range. A worker owns records whose first byte lies in its range. If the range starts inside a line, skip to the byte after the next LF. If it starts immediately after LF, keep that first line. Finish the last owned line even if it crosses the end of the range. Merge results by starting offset when order matters.

## Writing

Write every record with its keys and a terminating LF. Escape embedded newlines and carriage returns in ordinary strings. Never emit a directive, reference, positional shortcut or triple-quoted literal. Reject incompatible writer options before writing any bytes.

To convert full SIFT, decode it in order first. Resolve constants, apply schema defaults and expand positional rows into keyed records. Then write those records independently. This preserves record values. Comments, metadata, schema definitions and original literal spellings are outside the conversion guarantee.

## Proposed Avin API

These options are proposed additions. The current default writer already emits self-describing rows. The current full reader accepts stateful input, so successful parsing alone does not validate SIFT Lines.

```avin
val reader = sift.SiftReader(stateless = true)
val writer = sift.SiftWriter(stateless = true)
```

Offer the same profile on `SiftInput`, `parse` and `write`. Reject combinations with running output or legacy schema-name inference. Keep the existing typed codecs and resource limits. A call to `push` in this mode must resolve the supplied line immediately to a record, a blank/comment result or an error. It must never wait for a closing delimiter on another line.

## Acceptance tests

- Decode each valid fixture with both profiles and compare the complete typed record sequences.
- Decode every line separately, then concatenate the results and compare them with whole-stream decoding.
- Shuffle records with unrelated field names and types. Each record must retain its original meaning.
- Test every byte split of a stream containing multibyte text, CRLF, escaped newlines and an unterminated final line that is otherwise complete.
- Reject every directive, positional row, nested reference and triple-quoted literal. Verify that quoted lookalikes still decode as text.
- Place invalid UTF-8, an oversized line or a truncated collection between two valid records. Verify fail-fast behavior and explicit recovery separately.
- Partition a file at every byte offset. Reassemble the worker outputs in order and check for missing or duplicate records.
- Convert a full SIFT stream using named schemas, defaults and constants. Compare the decoded data before and after conversion.
