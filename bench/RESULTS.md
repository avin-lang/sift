# SIFT vs JSON Lines: baseline

Run from this directory:

```
caffeinate -dimsu marshal run --dir . --owner sift --kind bench --description baseline -- avin run -O2 .
```

`avin run -O2 . -- quick` runs the same matrix on small datasets (about 20 s) as a smoke test.

- Machine: Apple M5 Pro, 64 GB, macOS (Darwin 27.0.0), arm64
- avin 0.0.61, `-O2`; json package 0.0.5 (`../../json`, commit a777cf4); sift at commit 7c886c5
- Datasets (fixed seeds, built in `main.avin`): `rows` 100 000 table rows (int, string, nullable
  string, bool, int, date, timestamp, string); `events` 20 000 nested events (object, string array,
  array of objects with reals, three sparse optional fields); `logs` 50 000 log lines (timestamp,
  duration, status, free text with quotes, backslashes, tabs, colons and non-ASCII).
- Formats: `jsonl` one compact JSON object per line; `sift-self` self-describing rows;
  `sift-running` `running = true`; `sift-schema` one explicit `@schema` then positional rows
  (`SiftWriter.define`). Dynamic trees give SIFT native date/timestamp/duration values and JSON ISO
  strings. Typed rows use one data type deriving both codecs, with times as `long` microseconds and
  dates as epoch days; JSON typed is written with `omitNone = true`.
- Typed SIFT goes through the library's own path: `toSift()` then `sift.write`, and `sift.parse`
  then `fromSift`. JSONL reading splits on LF and parses each line.
- Timing: one warm-up, 5 timed repetitions, median shown; `sprd%` = (max - min) / median. Every
  encoding is checked to read back to its input before timing.
- gzip: `avin.compress.gzip`, default level.

## Size

```
dataset format                bytes /jsonl       gzip
rows    jsonl              17336707  1.000    3047896
rows    sift-self          15756771  0.909    2966989
rows    sift-running       10156827  0.586    2657137
rows    sift-schema        10156877  0.586    2657190
rows    jsonl-typed        15021495  0.866    2726191
rows    sift-typed-self    14167703  0.817    2656151
rows    sift-typed-run      8567759  0.494    2389090
events  jsonl               5003950  1.000     971489
events  sift-self           4318711  0.863     933977
events  sift-running        4139925  0.827     946342
events  sift-schema         3589076  0.717     906408
events  jsonl-typed         4746096  0.948     917566
events  sift-typed-self     4584113  0.916     901743
events  sift-typed-run      3504167  0.700     861325
logs    jsonl               9185004  1.000    1330829
logs    sift-self           8385004  0.913    1310430
logs    sift-running        5935053  0.646    1212059
logs    sift-schema         5935105  0.646    1212072
logs    jsonl-typed         8490568  0.924    1279297
logs    sift-typed-self     7840568  0.854    1256352
logs    sift-typed-run      5290619  0.576    1149150
```

## Throughput

MB/s is the encoded size of that format over the median time.

```
dataset op             format          median ms  sprd%     MB/s    krec/s
rows    write-dynamic  jsonl               188.9  151.6     87.5     529.3
rows    write-dynamic  sift-self          3215.5   10.3      4.7      31.1
rows    write-dynamic  sift-running       1375.2    3.1      7.0      72.7
rows    write-dynamic  sift-schema        1438.4    8.2      6.7      69.5
rows    read-dynamic   jsonl                64.7    2.5    255.6    1545.7
rows    read-dynamic   sift-self          1812.1   16.7      8.3      55.2
rows    read-dynamic   sift-running       1019.0   44.8      9.5      98.1
rows    read-dynamic   sift-schema        1000.8   31.3      9.7      99.9
rows    read-dynamic   sift-run-stream    1003.0   24.1      9.7      99.7
rows    write-typed    jsonl               184.8  134.1     77.5     541.0
rows    write-typed    sift-self          2970.3   19.2      4.5      33.7
rows    write-typed    sift-running       1105.0   23.1      7.4      90.5
rows    read-typed     jsonl               361.4   98.6     39.6     276.7
rows    read-typed     sift-self          1755.8   13.8      7.7      57.0
rows    read-typed     sift-running        697.5   52.2     11.7     143.4
events  write-dynamic  jsonl                74.9  438.7     63.7     267.2
events  write-dynamic  sift-self          1421.2   22.5      2.9      14.1
events  write-dynamic  sift-running       1259.5   19.9      3.1      15.9
events  write-dynamic  sift-schema        1041.6   13.9      3.3      19.2
events  read-dynamic   jsonl                28.8    5.0    166.0     695.6
events  read-dynamic   sift-self           783.1   35.6      5.3      25.5
events  read-dynamic   sift-running        796.9   41.0      5.0      25.1
events  read-dynamic   sift-schema         439.2   73.6      7.8      45.5
events  read-dynamic   sift-run-stream     719.0   32.1      5.5      27.8
events  write-typed    jsonl                88.1   18.5     51.3     226.9
events  write-typed    sift-self          1484.2   15.7      2.9      13.5
events  write-typed    sift-running        977.3    2.6      3.4      20.5
events  read-typed     jsonl               125.3  212.8     36.1     159.6
events  read-typed     sift-self           932.4   27.9      4.7      21.5
events  read-typed     sift-running        725.1   43.2      4.6      27.6
logs    write-dynamic  jsonl                82.8    5.3    105.8     604.1
logs    write-dynamic  sift-self          1411.2   14.6      5.7      35.4
logs    write-dynamic  sift-running        874.0   23.7      6.5      57.2
logs    write-dynamic  sift-schema         842.2   32.3      6.7      59.4
logs    read-dynamic   jsonl                36.4  691.7    240.9    1374.8
logs    read-dynamic   sift-self           853.7   37.7      9.4      58.6
logs    read-dynamic   sift-running        420.6   70.6     13.5     118.9
logs    read-dynamic   sift-schema         382.3   74.7     14.8     130.8
logs    read-dynamic   sift-run-stream     449.5   54.3     12.6     111.2
logs    write-typed    jsonl                90.6    4.7     89.3     551.6
logs    write-typed    sift-self          1321.9   19.4      5.7      37.8
logs    write-typed    sift-running        523.9   51.7      9.6      95.4
logs    read-typed     jsonl               167.0  144.8     48.5     299.4
logs    read-typed     sift-self           875.9   38.0      8.5      57.1
logs    read-typed     sift-running        328.8   93.7     15.3     152.1
```

## Reading

On size, running layout and explicit schema are 0.586 (rows) and 0.646 (logs) of JSONL; on
`events` running layout is 0.827, close to self-describing (0.863), because the sparse fields
change the field list and restart the layout, and an explicit schema with `_` for absent fields is
0.717. After gzip the gap narrows to 0.87-0.93 of JSONL gzip. On speed, this implementation is
slower than the json package in every cell: dynamic reads of the running layout run at 25-131
krec/s against 696-1546 krec/s for JSONL (about 11-16x), dynamic writes at 16-73 krec/s against
267-604 (about 7-17x), and typed reads of the running layout at 28-152 krec/s against 160-299
(about 2-6x). Spreads up to tens of percent on the slower cells and over 100% on some sub-100 ms
JSON cells mean single-digit-percent differences between runs are not significant.
