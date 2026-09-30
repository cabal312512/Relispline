# Binary formats

CG04, CG05 and CGZ1 remain stable format identifiers after the Relispline rename. They describe formats, not current project branding. Files carry their own coordinates; no undistributed time dictionary is required.

## CG05

Little-endian unsigned integers and IEEE-754 binary64. Maximum raw length 64 MiB; 2–8 curves; distinct names of 1–128 Unicode characters and ≤512 UTF-8 bytes each.

The 20-byte header `<4sBBHIII` contains magic `CG05`, layout byte (0/1/2), curve count p, uint16 zero flags, uint32 original length n≥2, uint32 union count u (2..n), and uint32 metadata length. Next are p uint32 retained counts (2..u), then metadata: uint64 protected-pair mask (bit `a*8+b`, a<b), p finite nonnegative binary64 epsilons, and p names prefixed by uint16 UTF-8 length. Unused relation bits are zero.

`H = 20 + 4p + 8 + 8p + sum(2 + utf8_name_length)`.

| Layout | Record order | Payload bytes |
|---|---|---:|
| `common_fixed` (0) | u rows: uint32 index, float64 x, p float64 y | `(12+8p)u` |
| `independent_fixed` (1) | Per curve: index, x, y for every retained point | `20 sum(m_c)` |
| `shared_events_fixed` (2) | u rows: index, x, uint8 presence mask, y for set bits in ascending curve order | `13u + 8 sum(m_c)` |

Common counts all equal u. Every curve contains source indices 0 and n−1. Indices/times increase strictly; coordinates are finite. The same source index has the same time bits, and the full time union increases with index. Masks are nonzero and contain no bits above p. Declared counts and exact file size must agree; extra data is rejected. Encoding preserves coordinate bits, including negative zero.

Decoding checks declared sizes against available bytes before allocating and never allocates an n-sized array from an untrusted original length. Metadata has a separate p-dependent bound. Canonical re-encoding checks structure. Independent auditing still requires original input and caller-provided epsilon/R: metadata is not proof.

## CG04 compatibility

The historical point-experiment format is implemented in `relispline/many_codec.py`, with its original source also archived. Independent layout repeats uint32 index, float64 x and float64 y for each retained point. Common layout stores index/x once per shared row and then each y. Metadata differs from CG05, so comparisons use actual encoded lengths rather than payload approximations. `decode_bytes` dispatches CG04 to the compatibility decoder.

## CGZ1

`<4sI>` stores magic `CGZ1` and uint32 uncompressed length, followed by a standard zlib level-9 stream enclosing CG04 or CG05. Output is capped at 64 MiB. Incorrect length, unfinished streams, second streams and trailing data are rejected. All competing layouts and original-data references use this same transport. A raw shared-byte certificate never certifies a compressed file.
