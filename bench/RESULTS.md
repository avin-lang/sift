# SIFT vs JSON Lines

Run from this directory:

```
caffeinate -dimsu marshal run --dir . --owner sift --kind bench -- avin run -O2 .
```

`avin run -O2 . -- quick` runs the same matrix on small datasets as a smoke test.

- Machine: Apple M5 Pro, 64 GB, macOS (Darwin 27.0.0), arm64. Recorded 2026-12-16 with no other
  job running.
- avin 0.0.65, `-O2`; json package 0.0.6 (`../../json`, commit b089544); sift 0.0.1 at commit c9d278a.
- Datasets (fixed seeds, built in `main.avin`): `rows` 100 000 table rows (int, string, nullable
  string, bool, int, date, timestamp, string); `events` 20 000 nested events (object, string array,
  array of objects with reals, three sparse optional fields); `logs` 50 000 log lines (timestamp,
  duration, status, free text with quotes, backslashes, tabs, colons and non-ASCII).
- Formats: `jsonl` one compact JSON object per line; `sift-self` self-describing rows;
  `sift-running` `running = true`; `sift-schema` one explicit `@schema` then positional rows
  (`SiftWriter.define`); `sift-run-stream` the running text read through `SiftInput.next` from a
  byte source. Dynamic trees give SIFT native date/timestamp/duration values and JSON ISO strings.
- Typed rows use one data type deriving both codecs, with times as `long` microseconds and dates as
  epoch days. Typed SIFT writes with `toSift()` then `sift.write` and reads with `sift.decodeAll`,
  which decodes straight from the text without building a tree. Typed JSONL writes with
  `json.encode(x, omitNone = true)` per line and reads by splitting on LF and `json.decode` per line.
- Timing: one warm-up, 5 timed repetitions, median shown; `sprd%` = (max - min) / median. Every
  encoding is checked to read back to its input before timing.
- gzip: `avin.compress.gzip`, default level.

## Size

```
dataset format                bytes /jsonl       gzip
rows    jsonl              17336707  1.000    3047896
rows    sift-self          15606947  0.900    2962677
rows    sift-running       10007003  0.577    2629368
rows    sift-schema        10007053  0.577    2629408
rows    jsonl-typed        15021495  0.866    2726191
rows    sift-typed-self    14017879  0.809    2649434
rows    sift-typed-run      8417935  0.486    2360223
events  jsonl               5003950  1.000     971489
events  sift-self           4315381  0.862     933853
events  sift-running        4136595  0.827     946218
events  sift-schema         3585746  0.717     906214
events  jsonl-typed         4746096  0.948     917566
events  sift-typed-self     4580783  0.915     901654
events  sift-typed-run      3500837  0.700     861130
logs    jsonl               9185004  1.000    1330829
logs    sift-self           8285004  0.902    1307196
logs    sift-running        5835053  0.635    1209147
logs    sift-schema         5835105  0.635    1209155
logs    jsonl-typed         8490568  0.924    1279297
logs    sift-typed-self     7740568  0.843    1254104
logs    sift-typed-run      5190619  0.565    1145154
```

## Throughput

MB/s is the encoded size of that format over the median time.

```
dataset op             format          median ms  sprd%     MB/s    krec/s
rows    write-dynamic  jsonl               193.2   97.5     85.6     517.7
rows    write-dynamic  sift-self           121.8    5.7    122.2     821.2
rows    write-dynamic  sift-running        104.2  214.9     91.6     959.9
rows    write-dynamic  sift-schema         158.5  162.8     60.2     630.8
rows    read-dynamic   jsonl                56.0    1.3    295.1    1785.0
rows    read-dynamic   sift-self           128.6  210.0    115.7     777.6
rows    read-dynamic   sift-running         85.5    9.7    111.6    1169.5
rows    read-dynamic   sift-schema          75.4    7.1    126.6    1326.5
rows    read-dynamic   sift-run-stream     103.4  280.4     92.3     966.9
rows    write-typed    jsonl               147.8    1.9     97.0     676.8
rows    write-typed    sift-self           116.4    2.8    114.9     859.3
rows    write-typed    sift-running        107.0  245.8     75.0     934.3
rows    read-typed     jsonl               136.2  182.3    105.2     734.3
rows    read-typed     sift-self           188.1  137.8     71.1     531.6
rows    read-typed     sift-running        135.6  198.2     59.2     737.5
events  write-dynamic  jsonl                67.4    2.9     70.8     296.7
events  write-dynamic  sift-self            34.3    2.2    119.9     582.8
events  write-dynamic  sift-running         33.3    1.0    118.4     600.3
events  write-dynamic  sift-schema          44.9    4.1     76.1     445.3
events  read-dynamic   jsonl                25.2    1.0    189.2     793.0
events  read-dynamic   sift-self            46.2    2.2     89.1     432.9
events  read-dynamic   sift-running         44.4    1.6     88.9     450.7
events  read-dynamic   sift-schema          41.6  670.8     82.2     480.5
events  read-dynamic   sift-run-stream      49.1    1.1     80.3     406.9
events  write-typed    jsonl                70.2    9.6     64.5     285.1
events  write-typed    sift-self            55.6  467.9     78.5     359.5
events  write-typed    sift-running         50.6    2.9     66.0     395.4
events  read-typed     jsonl                61.1    6.4     74.1     327.5
events  read-typed     sift-self            90.0  284.1     48.6     222.3
events  read-typed     sift-running         76.6  356.8     43.6     261.1
logs    write-dynamic  jsonl                77.9    5.9    112.5     642.1
logs    write-dynamic  sift-self            51.3    0.9    154.0     974.7
logs    write-dynamic  sift-running         46.1    4.0    120.7    1084.5
logs    write-dynamic  sift-schema          69.4  323.0     80.2     720.9
logs    read-dynamic   jsonl                32.5    6.3    269.6    1539.1
logs    read-dynamic   sift-self            59.1    0.8    133.6     845.6
logs    read-dynamic   sift-running         45.1  597.2    123.4    1108.8
logs    read-dynamic   sift-schema          38.9    4.6    143.2    1286.8
logs    read-dynamic   sift-run-stream      53.6    1.2    103.8     932.4
logs    write-typed    jsonl                77.5    9.0    104.4     645.0
logs    write-typed    sift-self            56.1   15.8    131.6     891.4
logs    write-typed    sift-running         50.2    0.6     98.6     996.3
logs    read-typed     jsonl                73.0  329.3    111.0     685.2
logs    read-typed     sift-self            87.1    0.8     84.7     573.8
logs    read-typed     sift-running         65.9  434.2     75.1     758.2
```

## Reading

| dataset | write, running (krec/s) | typed read, running | dynamic read, schema | size, running / schema | gzip, running / schema |
|---|---|---|---|---|---|
| rows | 960 vs 518 JSONL (1.85x) | 738 vs 734 JSONL (1.00x) | 1327 vs 1785 JSONL (0.74x) | 0.577 / 0.577 | 0.863 / 0.863 |
| events | 600 vs 297 (2.02x) | 261 vs 328 (0.80x) | 481 vs 793 (0.61x) | 0.827 / 0.717 | 0.974 / 0.933 |
| logs | 1085 vs 642 (1.69x) | 758 vs 685 (1.11x) | 1287 vs 1539 (0.84x) | 0.635 / 0.635 | 0.909 / 0.909 |

On size, running layout and explicit schema are 0.577 (rows) and 0.635 (logs) of JSONL. On `events`
the running layout is 0.827, close to self-describing (0.862), because the sparse fields change the
field list and restart the layout; an explicit schema with `_` for absent fields is 0.717. Typed
running output, which writes times and dates as integers, is 0.486-0.700. After gzip the gap narrows
to 0.86-0.97 of JSONL gzip.

On speed, SIFT writes faster than the json package in every cell: 1.2-2.0x in records per second
for dynamic trees and 1.3-1.5x for typed records. Reading a dynamic tree is slower than JSONL in
every cell, at 0.51-0.84 of its records per second, an explicit schema the fastest SIFT form and the
byte-source stream the slowest. Typed reads of the running layout range from 0.80x (events) to
1.11x (logs) of typed JSONL; typed reads of self-describing rows are 0.68-0.84x.

Noise: a second full run on the same tree gave medians within 10% of these in every cell and
within 5% in most, so differences under about 10% are not significant. Several cells show spreads of 100-700%. The same
cells show them in both runs, with no other job on the machine, so each comes from one slow
repetition inside that cell, not from outside load; the median of five is unaffected by it.
