"""Fastest run-length encoder.

Reads the only file in /input/<id>.in (1..900000 lowercase letters plus a
line end) and writes the run-length encoding to /output/<id>.out, e.g.
aaabbc -> a3b2c1.  A run of length 1 is written with its "1".

Method (no per-letter or per-run Python loop on the hot path):

1. View the input as one little-endian integer X.  Byte i of X ^ (X >> 8)
   is data[i] ^ data[i+1], which is 0 exactly where a run continues.
   Translating that gives e, a byte string with e[i] = 1 where the run
   continues past i and e[i] = 0 at the last letter of every run.
2. If a sample of e shows very few runs (long runs dominate), walk the
   run boundaries with bytes.find instead; that is cheaper than the
   wide-integer work below when there are only a few thousand runs.
3. Otherwise view e as an integer E.  Byte i of E & (E >> 8) & ... &
   (E >> 8k) is 1 exactly where at least k+1 more letters follow in the
   same run, so summing those ANDs for k = 0..8 gives, in every byte,
   the length of the 1-streak starting there, capped at 9.  At a run
   start that is min(run_length - 1, 9).
4. A second integer S has byte 1 at every run start and 0 elsewhere
   (S * 49 is therefore "1" at every start, S * 255 is a 0xff mask).
   Adding the capped streak to S * 49 and masking gives the digit byte
   at every run start: '1'..'9' for runs up to 9, and ':' (the byte
   after '9') as a placeholder for runs of 10 or more.  No byte sum
   exceeds ':' so the integer addition never carries between bytes.
5. Interleave the masked letters and masked digits into a 2n buffer
   (non-zero only at run starts) and delete the zero bytes in one
   C-level translate, leaving letter/digit pairs in run order.
6. If any ':' placeholder exists, replace each one, in order, with the
   true decimal length of its run, found by scanning e for the
   9-or-more 1-streaks that mark runs of length 10+.
"""

import os

# Translate table: byte 0 -> 1, every other byte -> 0.  Used both to turn
# "xor is 0" into "run continues" and to turn e's previous byte into
# "this position starts a run".
_TO_ONE = b"\x01" + bytes(255)


def encode(data):
    n = len(data)
    if n == 0:
        return b""
    x = int.from_bytes(data, "little")
    e = (x ^ (x >> 8)).to_bytes(n, "little").translate(_TO_ONE)

    # Few-runs path: if the first sample has under one run per 24
    # letters, walking boundaries with find beats the integer pipeline.
    # The guard falls back to the pipeline if the sample misled us
    # (a long first run followed by dense short runs).
    sample = e[:8192]
    if sample.count(b"\x00") * 24 < len(sample):
        out = bytearray()
        pos = 0
        runs = 0
        while pos < n:
            end = e.find(b"\x00", pos)
            out.append(data[pos])
            out += str(end - pos + 1).encode()
            pos = end + 1
            runs += 1
            if runs > 40000 and pos < n // 2:
                break
        else:
            return bytes(out)

    big_e = int.from_bytes(e, "little")
    starts = int.from_bytes(b"\x01" + e[:-1].translate(_TO_ONE), "little")
    mask = starts * 255

    # raw byte i = length of the 1-streak in e starting at i, capped
    # at 9; at a run start that is min(run_length - 1, 9).
    raw = big_e
    streak = big_e
    shift = 8
    while streak and shift < 64:
        streak &= big_e >> shift
        raw += streak
        shift += 8
    # One more term: ':' placeholder digit for runs of length 10+.
    long_streak = streak & (big_e >> 64) if streak else 0
    raw += long_streak

    digits = ((starts * 49 + raw) & mask).to_bytes(n, "little")
    expanded = bytearray(2 * n)
    expanded[0::2] = (x & mask).to_bytes(n, "little")
    expanded[1::2] = digits
    out = bytes(expanded).translate(None, b"\x00")

    if not long_streak:
        return out

    # Replace each ':' placeholder with its run's true length, in order.
    lengths = []
    pos = 0
    needle = b"\x01" * 9
    while True:
        start = e.find(needle, pos)
        if start < 0:
            break
        end = e.find(b"\x00", start)
        lengths.append(str(end - start + 1).encode())
        pos = end
    pieces = []
    prev = 0
    for length in lengths:
        mark = out.find(b":", prev)
        pieces.append(out[prev:mark])
        pieces.append(length)
        prev = mark + 1
    pieces.append(out[prev:])
    return b"".join(pieces)


def main():
    name = os.listdir("/input")[0]
    with open("/input/" + name, "rb") as handle:
        data = handle.read().rstrip(b"\r\n")
    stem = name[:-3] if name.endswith(".in") else name
    os.makedirs("/output", exist_ok=True)
    with open("/output/" + stem + ".out", "wb") as handle:
        handle.write(encode(data))


if __name__ == "__main__":
    main()
