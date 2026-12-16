# SIFT lexical grammar

This document specifies the spelling and interpretation of SIFT v1 tokens. The record and directive productions supply the context needed to tokenize a stream. The [README](README.md) describes schema state, validation and Avin codecs.

## 1. Notation

This EBNF dialect uses adjacency for concatenation, `|` for alternatives, parentheses for grouping, and postfix `?`, `*` and `+` for optional, zero or more, and one or more. A semicolon ends a production. Single quotes enclose exact, case-sensitive text. Backslash has no special meaning inside a grammar literal. Character classes use ASCII ranges. Text enclosed by `? … ?` describes a character constraint. Whitespace between grammar symbols consumes no input.

## 2. Characters, boundaries and comments

Decode UTF-8 strictly. Compare Unicode scalar sequences as written, without case folding or normalization. The grammar does not consume a byte-order mark. An initial U+FEFF is data.

```ebnf
stream       = (line lf)* line ;
line         = gap (statement gap)? comment? ;
statement    = directive | keyed | positional | empty-record ;
empty-record = '{}' ;

lf           = ? U+000A ? ;
cr           = ? U+000D ? ;
tab          = ? U+0009 ? ;
separator    = ' ' | tab | cr ;
space        = separator+ ;
gap          = separator* ;
comment      = '#' comment-char* ;
comment-char = ? any Unicode scalar except LF ? ;

digit        = [0-9] ;
digits       = digit+ ;
letter       = [A-Za-z] ;
name         = (letter | '_') (letter | digit | '_' | '.' | '-')* ;
```

LF ends a logical record outside triple quotes. CRLF works because the CR is trailing whitespace. A lone CR separates tokens. Other Unicode whitespace is data. Empty input, blank lines, comment-only lines and a final line without LF are valid. A hash outside a string starts a comment even immediately after a token. A comment cannot postpone a missing closing bracket or brace to the next line.

## 3. Strings and bare words

```ebnf
quoted       = '"' (ordinary | escape)* '"' ;
ordinary     = ? any Unicode scalar except double quote, backslash and control ? ;
control      = ? U+0000 through U+0008, U+000A through U+001F, or U+007F ? ;
escape       = backslash ('"' | backslash | 'n' | 'r' | 't' | unicode) ;
unicode      = 'u{' hex-digit hex-digit? hex-digit? hex-digit? hex-digit? hex-digit? '}' ;
backslash    = ? U+005C ? ;
multiline    = '"""' raw-char* '"""' ;
raw-char     = ? any Unicode scalar except control other than CR and LF,
                 at a position where three double quotes do not begin ? ;

bare-word    = bare-char+ ;
bare-char    = ? any Unicode scalar except space, tab, CR, LF, ", #, comma, colon, [, ], {, }
                 and control ? ;
bare-string  = ? a bare-word classified as text by section 6 ? ;
```

At an opening quote, try the triple delimiter first. A multiline string ends at the first subsequent triple delimiter. Preserve all enclosed characters, including indentation, backslashes and the exact CR and LF characters. Ordinary escapes decode respectively to double quote, backslash, LF, CR and tab. Reject unknown escapes and unterminated strings. Use an ordinary string with escaped quotes to include three consecutive quotes.

The escape `\u{hex}` stands for the Unicode scalar value written as one to six hexadecimal digits in either case, so `"\u{41}"`, `"\u{e9}"` and `"\u{1F600}"` are `A`, `é` and `😀`. Reject empty braces, a missing brace, more than six digits, a surrogate code point (U+D800 through U+DFFF) and any value above U+10FFFF.

A control character — U+0000 through U+001F except tab, and U+007F — never appears raw in an ordinary quoted string. Spell LF, CR and tab as `\n`, `\r` and `\t`, and the others as `\u{hex}`. A raw tab is allowed. A multiline string has no escapes: it keeps raw LF, CR and tab, and rejects every other control character, so text containing one needs an ordinary string.

A control character other than tab, CR and LF is never part of a bare word, in key or value position: reject it rather than end the word there. Tab and CR stay separators and LF ends the record. Text containing a control character is written as an ordinary quoted string with the character escaped, such as `"a\u{1}b"`.

**Quote a string** if it is empty, contains an excluded bare character, starts with `!` or `$`, or would resolve to a literal or an error. Quote an initial `@` at the start of a record and a standalone `_` in a positional slot. These rules apply equally to string keys. Quoting is always allowed for string values. A comma is never a separator.

## 4. Numbers and durations

```ebnf
sign         = '+' | '-' ;
integer      = sign? digits ;
hex-integer  = '0x' hex-digit+ ;
hex-digit    = [0-9A-Fa-f] ;
exponent     = ('e' | 'E') sign? digits ;
real         = sign? ((digits '.' digits? | '.' digits) exponent? | digits exponent) ;
decimal      = sign? digits ('.' digits)? 'd' ;
duration     = integer duration-unit ;
duration-unit = 'us' | 'ms' | 's' | 'm' | 'h' ;
```

| Token | Constraint |
|---|---|
| Integer | Signed 64-bit, −9223372036854775808 through 9223372036854775807. Leading zeros are decimal. |
| Hex integer | Nonnegative through `0x7FFFFFFFFFFFFFFF`. The prefix is lowercase and has no sign. |
| Real | Round to nearest IEEE 754 binary64, ties to even. Preserve signed zero. Reject overflow to infinity. Underflow may round to zero. |
| Decimal | Exact base-ten value with arbitrary precision within resource limits. The suffix is lowercase. Exponents are excluded. |
| Duration | Multiply by 1, 1000, 1000000, 60000000 or 3600000000 respectively. The resulting microseconds must fit a signed 64-bit integer. |

For example, `1`, `1.`, `1e0`, `1d` and `"1"` denote an integer, two reals, an exact decimal and a string. A schema's `number` accepts integers and reals without converting them. It excludes exact decimals.

## 5. Dates, timestamps and binary

```ebnf
two          = digit digit ;
four         = two two ;
year         = four | sign four digit* ;
date         = year '-' two '-' two ;
timestamp    = date 'T' clock offset ;
clock        = two ':' two (':' two fraction?)? ;
fraction     = '.' digits ;
offset       = 'Z' | sign two ':' two ;

binary       = 'b64' '"' base64 '"' ;
base64       = quartet* tail? ;
quartet      = b64-char b64-char b64-char b64-char ;
tail         = b64-char b64-char ('==' | b64-char '=') ;
b64-char     = letter | digit | '+' | '/' ;
```

- Use the proleptic Gregorian calendar with year zero. A signed year has 4–18 digits. Validate month lengths and leap years. A date must fit a signed 32-bit count of days from 1970-01-01.
- Hours run from 00 through 23, minutes and seconds from 00 through 59. Omitted seconds are zero. A fraction contains 1–6 digits and follows seconds. An offset is mandatory: exactly an uppercase `Z`, or a sign, two hour digits, a colon and two minute digits. Its magnitude cannot exceed 23:59. A zero offset is spelled `Z`, so `+00:00` and `-00:00` are errors, as are `+0530` and `+5:30`. Subtract the offset to obtain UTC. The result must fit signed 64-bit microseconds from the Unix epoch.
- The uppercase `T` joins the date and clock. A space would start a separate token. Examples include `2024-02-29T12:30Z` and `2024-02-29T12:30:45.123456-05:30`.
- Base64 uses the standard alphabet with required padding and zero unused bits. Empty `b64""` is valid. Whitespace, escapes and URL-safe substitutions are excluded.

## 6. Token resolution

```ebnf
scalar       = quoted | multiline | binary | boolean | null
             | hex-integer | integer | decimal | duration | timestamp | date
             | real | bare-string ;
boolean      = 'true' | 'false' ;
null         = 'null' ;
numeric-like = sign? digit (digit | '.' | 'e' | 'E' | sign)* ;
date-prefix  = sign? four digit* '-' two '-' two ;
```

Use the following priority. A token must match **in full**. Never split a word merely because its prefix is a valid literal.

1. Recognize comments and structural punctuation outside strings. At a value boundary, recognize `b64"` before a word, triple quotes before ordinary quotes, and `!` and `$` as tag and reference prefixes. Apply the contextual rules in section 7 for `@`, `_`, `:` and `=`.
2. Read the longest candidate up to a delimiter. In a date-time candidate, retain the internal clock and offset colons. In key position, a colon after a complete timestamp separates the key from its value.
3. Resolve exact keywords, hexadecimal integers, decimal integers, exact decimals, durations, timestamps, dates and reals in that order. Reject a recognized literal that fails its range or format checks. Never retry an overflowing integer as a real.
4. Reject a remaining candidate beginning with `0x` or matching `date-prefix` at its start. Reject a remaining full match of `numeric-like`. Reject stray colons in a value. These rules catch malformed literals such as `0xGG`, `2024-02-30`, `1e+` and `1.2.3`.
5. Every remaining bare word is text. Examples include `True`, `nullify`, `123abc`, `1_000`, `0.5s` and `NaN`. A typed field can subsequently reject that text.

## 7. Record and directive context

```ebnf
keyed        = field (space field)* ;
field        = key gap ':' gap value ;
key          = scalar | reference ;
positional   = slot (space slot)* ;
slot         = '_' | value ;
value        = scalar | reference | tagged | array | object ;
reference    = '$' name ;
tagged       = '!' name space value ;
array        = '[' gap (value (space value)* gap)? ']' ;
object       = '{' gap (keyed gap)? '}' ;

directive    = schema | use | constant | metadata | version ;
schema       = '@schema' (space (name space '=' space)? columns)? ;
columns      = column (space column)* ;
column       = '...' name | name (':' type)? '?'? ('=' value)? ;
type         = 'null' | 'number' | 'int' | 'real' | 'decimal' | 'string'
             | 'bool' | 'date' | 'timestamp' | 'duration' | 'binary'
             | 'array' | 'map' | 'tag' ;
use          = '@use' space name ;
constant     = '@const' space name space value ;
metadata     = '@meta' (space keyed)? ;
version      = '@version' space '1' ;
```

The parser uses stream state to resolve alternatives that overlap.

1. At the first non-separator character, `@` begins a directive. Unknown directives are errors. Elsewhere `@` can occur in text, as in `alice@example.org`.
2. With an explicit layout, consume positional slots. Otherwise a standalone `{}` is an empty record. With no layout, require a keyed record or the empty record.
3. With a running layout, scan one possible scalar key or reference and skip the following gap. A separating colon selects a keyed record. Otherwise parse a positional row. A leading array, object or tag starts a positional value. Never search the whole line for a colon.
4. In a positional slot only, an entire bare `_` means omission. A quoted `"_"` is text. A reference used as a key must resolve to a scalar. Reject duplicate keys by typed value after resolving references.
5. In schema declarations, a standalone `=` surrounded by separators introduces a named layout. An attached `=` starts a field default. A bare `@schema` clears the active layout. Each type has exactly one spelling; any other type name is an error.

| Input with a running layout | Interpretation |
|---|---|
| `id:1 name:Alice` | Keyed record establishing a fresh layout |
| `2 "Bob Smith"` | Two positional values |
| `"a:b" 7` | Positional string and integer |
| `"a:b": 7` | Keyed record with one string key |
| `2024-02-29T12:30Z login` | Positional timestamp and string |
| `2024-02-29T12:30Z: login` | Keyed record with a timestamp key |
| `{id: 2} true` | Positional object and boolean |
| `[1 2] false` | Positional array and boolean |

Positional examples assume compatible fields. Grammar alone cannot validate previously declared names, missing fields, inferred types or defaults.

## 8. Versions and compatibility

This grammar is SIFT v1, the version `@version 1` declares. A compatible reader must preserve both the type and value of existing tokens. Introduce new specialized values with explicit tags such as `!uuid "…"`. Reclassifying a valid bare string requires a new wire version. Keep quoted strings as strings even when their contents resemble future literals.

Before changing the grammar, replay a fixed corpus of bare and quoted tokens against the old and new readers. Compare resolved types and values, include malformed inputs with expected errors, and test the record examples above after compatible running layouts. The [grammar tests](tests/grammar.avin), [scanner tests](tests/scanner.avin), [string tests](tests/strings.avin), [running schema tests](tests/running.avin) and [boundary tests](tests/boundaries.avin) hold those cases for the Avin implementation.
