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
5. Interleave the masked letters and masked digits, leaving
   letter/digit pairs in run order.  When the sample shows runs are
   the minority, delete the zero bytes from each masked string first
   (two C-level translates) and interleave only the 2 * runs compact
   bytes; when runs are dense, interleave into a 2n buffer first and
   delete zeros once, avoiding the extra translate pass.
6. If any ':' placeholder exists, replace each one, in order, with the
   true decimal length of its run.  Lengths come from the 9-or-more
   1-streaks in e that mark runs of length 10+: a find scan visiting
   only long runs, or, when exact counts show at least a quarter of
   all runs are long, one split of e on its zero bytes (cheaper per
   long run than two finds).  The placeholders are then spliced out
   with a single split on ':' and a slice-interleave of the pieces.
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
    if n == 1:
        return data + b"1"
    x = int.from_bytes(data, "little")
    e = (x ^ (x >> 8)).to_bytes(n, "little").translate(_TO_ONE)

    # Few-runs path: if the first sample has under one run per 24
    # letters, walking boundaries with find beats the integer pipeline.
    # The guard falls back to the pipeline if the sample misled us
    # (a long first run followed by dense short runs).  sample_runs is
    # reused below to pick the interleave and long-run strategies.
    sample = e[:8192]
    sample_runs = sample.count(b"\x00")
    if sample_runs * 24 < len(sample):
        out = bytearray()
        pos = 0
        runs = 0
        find = e.find
        while pos < n:
            end = find(b"\x00", pos)
            out.append(data[pos])
            out += b"%d" % (end - pos + 1)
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
    if sample_runs * 2 < len(sample):
        # Runs are the minority: compact each masked string to one byte
        # per run first, then interleave the short results instead of
        # striding through and re-scanning a mostly-zero 2n buffer.
        letters = (x & mask).to_bytes(n, "little").translate(None, b"\x00")
        compact_digits = digits.translate(None, b"\x00")
        expanded = bytearray(2 * len(letters))
        expanded[0::2] = letters
        expanded[1::2] = compact_digits
        out = bytes(expanded)
    else:
        expanded = bytearray(2 * n)
        expanded[0::2] = (x & mask).to_bytes(n, "little")
        expanded[1::2] = digits
        out = bytes(expanded).translate(None, b"\x00")

    if not long_streak:
        return out

    # Replace each ':' placeholder with its run's true length, in order.
    # A run of length L >= 10 is a 1-streak of length L - 1 >= 9 in e,
    # terminated by a zero byte.  When the sample hints long runs are
    # common, confirm with exact C-level counts (':' placeholders in
    # out, run-ending zeros in e): if at least a quarter of runs are
    # long, splitting e once beats two finds per long run; otherwise
    # the find scan, which visits only long runs, stays cheaper.
    needle = b"\x01" * 9
    if sample.count(needle) * 4 >= sample_runs and (
        out.count(b":") * 4 >= e.count(b"\x00")
    ):
        lengths = [b"%d" % (len(streak) + 1) for streak in e.split(b"\x00")
                   if len(streak) >= 9]
    else:
        lengths = []
        pos = 0
        find = e.find
        while True:
            start = find(needle, pos)
            if start < 0:
                break
            end = find(b"\x00", start)
            lengths.append(b"%d" % (end - start + 1))
            pos = end
    # ':' occurs only as a placeholder (letters are lowercase, other
    # digits are '1'..'9'), so one split gives every piece around the
    # placeholders; slice-assign the true lengths between them.
    pieces = [None] * (2 * len(lengths) + 1)
    pieces[0::2] = out.split(b":")
    pieces[1::2] = lengths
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
