# Fastest Run-Length Encoder

[![make.fun bounty](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![make.fun rank](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/yovmiar19/fastest-run-length-encoder/rank.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/leaderboard)
[![make.fun reward](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/yovmiar19/fastest-run-length-encoder/reward.svg)](https://make.fun/bounty/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

A run-length encoder for one line of lowercase letters (`aaabbc` becomes
`a3b2c1`), built for speed in pure Python 3 standard library.

`main.py` reads the only file in `/input/<id>.in` and writes the encoding
to `/output/<id>.out`. Instead of a per-letter Python loop, it views the
input as one big integer: a xor-shift marks where runs continue, a short
series of shifted ANDs counts each run's length (capped, with a
placeholder fixed up afterwards for runs of 10+), and one C-level
translate compacts the letter/digit pairs. Inputs dominated by very
long runs take a boundary-walking path instead.

## Run

```sh
python3 -P -s main.py
```
