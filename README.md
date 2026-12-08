# 0/1 Knapsack Blitz: Fastest Solver Wins

[![0/1 Knapsack Blitz: Fastest Solver Wins](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![Rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/arayautis/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![Reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/arayautis/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

Entry for make.fun's **0/1 Knapsack Blitz: Fastest Solver Wins** bounty
($2, 3 paid places: 1st $1.20, 2nd $0.50, 3rd $0.30): solve batches of
exact 0/1 knapsack cases. This is a **speed** bounty: every entry that
passes all hidden tests is ranked by CPU time, so the solver below is
built for speed first — one fast path per case shape, no wasted work.

## How it runs

`main.py` (Python 3.13, stdlib only, no network) reads the batch from
`/input/<id>.in` — the only file in `/input` — and writes one answer per
case to `/output/<id>.out`. It does **not** read stdin and does **not**
print answers to stdout (both are ignored by the grader).

```sh
python3 main.py
```

## Adaptive strategy (one method per case, cheapest first)

Every case is guaranteed to meet at least one of four bounds, so the
solver picks per case instead of running one method for all:

1. **All items fit** — if the total weight of usable items is at most
   `W`, the answer is their total value. Pure O(n) scan, no DP. This
   covers the 3 × 15,000-item hidden cases outright.
2. **Small capacity, many items** — an optimum takes at most `W // w`
   items of weight `w`, so per weight only the `W // w` highest values
   can matter (exchange argument: swap any `k` items of weight `w` in
   an optimum for the `k` best of that weight — same weight, value no
   less). This collapses the N=20,000, W=60 hidden case from 20,000
   items to ~280 before the DP runs.
3. **DP over capacities** (`n × W ≤ 2,000,000`) — `dp[w]` = best value
   for weight at most `w`. Inner loop is a single list comprehension
   per item (`zip(dp[w:], dp)` with a walrus for the candidate value),
   no copied shifted list, no Python loop per cell — measured ~2.3×
   faster than a shifted-list + `map(max, …)` loop.
4. **DP over values** (`n × total value ≤ 2,000,000`) — `dp[v]` =
   minimum weight achieving value `v`, same single-comprehension
   inner loop. This covers the N=500, values 1–4 hidden cases.
5. **Meet-in-the-middle** (`n ≤ 30`) — enumerate both halves, Pareto-
   prune both subset lists, binary-search the best complement.
6. **Pareto-frontier DP** as an exact fallback (never expected to
   trigger under the guarantee).

Items heavier than `W` and items of value `0` are dropped first. Note:
item-level dominance pruning (drop an item that is heavier and no more
valuable than another) is deliberately **not** used — it is incorrect
in general: items (w=1, v=11) and (w=2, v=10) with W=3 have optimum 21
using both, but 11 after dropping the "dominated" one. Only Pareto
dominance between subset-sum *states* is used, which is safe.

## Local test results (this VM, Python 3.12.3; grader is ~4–5× slower)

Public examples (kit): **4/4 PASS** — ex1-brief 0.040 s, ex2-brief
0.040 s, ex3-edges 0.040 s, p1-practice (20 cases, N 80–120, W 500–800)
0.139–0.152 s (cap 1.6 s).

Correctness: **500/500** random small cases match brute force over all
subsets (incl. W=0, huge weights/values, all-equal items, tiny values);
all hand-made edge cases pass, including the dominance trap above;
pruning cross-checked on 60 cases vs unpruned DP and 20 cases vs the
Pareto reference — 0 mismatches.

Hidden-shape timings (end-to-end, incl. interpreter start + parsing):

| shape | time |
|---|---|
| 3 × 15,000 items, all fit | 0.120 s |
| N=20,000, W=4,000 (250 usable) | 0.115 s |
| N=20,000, W=60 | 0.071 s |
| N=150, W=8,000 (value ≈ weight+800) | 0.137 s |
| 2 × N=500, values 1–4 | 0.196 s |
| 1,500 small random cases | 0.057 s |
| MITM n=26 / 28 / 30 | 0.012 / 0.032 / 0.075 s |

Every shape is far below its 1–1.6 s cap even at 4–5× grader slowdown.
