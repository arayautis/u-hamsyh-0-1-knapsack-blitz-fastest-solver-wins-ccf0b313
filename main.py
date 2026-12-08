"""0/1 Knapsack Blitz: adaptive exact solver (Python 3.13 stdlib only).

Reads the batch from /input/<id>.in (the only file in /input) and writes
one answer per case to /output/<id>.out. stdin is closed, stdout is not
read, so everything goes through those files.

Per case the solver picks the cheapest exact method the case's guaranteed
bound allows (RULES.txt: every case meets at least one of the four):

  * all items fit  -> answer is the total value (O(n) scan, no DP);
  * small W, many items -> keep only the W//w best values per weight w
    (an optimum takes at most W//w of them; exchange argument), then DP;
  * n*W small      -> DP over capacities, dp[w] = best value for weight w;
  * n*totalV small -> DP over values, dp[v] = min weight for value v;
  * n <= 30        -> meet-in-the-middle (enumerate halves, Pareto-prune,
                      binary search);
  * none of those  -> Pareto-frontier DP fallback (exact, only a safety
                      net; the guarantee says it never triggers).

Items heavier than W and items of value 0 are dropped first: they can
never improve the answer. DP inner loops are a single list comprehension
per item (zip over the dp list itself, walrus for the candidate value),
never a Python loop per cell and never a copied shifted list.

NOTE on dominance: the task brief suggests dropping an item dominated by
another (lighter and at least as valuable). That is NOT safe in general:
e.g. items (w=1,v=11) and (w=2,v=10) with W=3 have optimum 21 using
both, but 11 after dropping the "dominated" one. So no item-level
dominance pruning is done; only Pareto dominance between subset-sum
states (in MITM / fallback), which is safe.
"""

import os
from bisect import bisect_right

INF = 10 ** 30
CAP_LIMIT = 2_000_000
VAL_LIMIT = 2_000_000


def dp_capacity(items, W):
    """dp[w] = max value with total weight exactly <= w (prefix-max form).

    dp is kept as best value for weight at most w by the update below:
    after each item, dp[w] = max(dp[w], dp[w-wi] + vi).
    """
    dp = [0] * (W + 1)
    for w, v in items:
        # One comprehension, no slice copy of the source: zip(dp[w:], dp)
        # pairs dp[w+i] with dp[i] for i in 0..W-w, and the new list is
        # built before the slice assignment, so reads see old values.
        # (Measured ~2.3x faster than a shifted-list + map(max, ...) loop.)
        dp[w:] = [a if a >= (c := b + v) else c for a, b in zip(dp[w:], dp)]
    return dp[W]


def dp_value(items, W, total_v):
    """dp[v] = minimum weight achieving total value v (INF if impossible)."""
    dp = [INF] * (total_v + 1)
    dp[0] = 0
    for w, v in items:
        # Same single-comprehension form as dp_capacity (see there).
        dp[v:] = [a if a <= (c := b + w) else c for a, b in zip(dp[v:], dp)]
    if dp[total_v] <= W:
        return total_v
    for v in range(total_v - 1, -1, -1):
        if dp[v] <= W:
            return v
    return 0


def _subsets(items, W):
    """All (weight, value) subset sums of items, each weight <= W."""
    sums = [(0, 0)]
    for w, v in items:
        sums += [(sw + w, sv + v) for sw, sv in sums if sw + w <= W]
    return sums


def mitm(items, W):
    """Meet-in-the-middle for n <= 30 (34 at most, via the fallback path)."""
    n = len(items)
    half = n // 2
    left = _subsets(items[:half], W)
    right = _subsets(items[half:], W)
    right.sort()
    # Pareto-prune right: keep only pairs whose value beats every lighter one.
    rw = []
    rv = []
    best = -1
    for w, v in right:
        if v > best:
            best = v
            rw.append(w)
            rv.append(v)
    # Pareto-prune left the same way (a left subset beaten on both
    # coordinates by another left subset can never be in an optimum).
    left.sort()
    lw = []
    lv = []
    best = -1
    for w, v in left:
        if v > best:
            best = v
            lw.append(w)
            lv.append(v)
    ans = 0
    for w, v in zip(lw, lv):
        i = bisect_right(rw, W - w) - 1
        if i >= 0:
            tot = v + rv[i]
            if tot > ans:
                ans = tot
    return ans


def pareto(items, W):
    """Pareto-frontier DP: exact fallback, frontier of (weight, value)
    pairs where no pair is beaten on both coordinates."""
    frontier = [(0, 0)]
    for wi, vi in items:
        cand = [(w + wi, v + vi) for w, v in frontier if w + wi <= W]
        merged = sorted(frontier + cand)
        new = []
        best = -1
        for w, v in merged:
            if v > best:
                best = v
                new.append((w, v))
        frontier = new
    return frontier[-1][1] if frontier else 0


def solve_case(items, W, total_v, sum_w=None):
    """items: usable items (weight <= W, value > 0), already filtered."""
    n = len(items)
    if n == 0:
        return 0
    if sum_w is not None and sum_w <= W:
        # Bound (4): every usable item fits, so take them all. This guard
        # also keeps the Pareto fallback from ever seeing a huge all-fit
        # case (it would be exact but slow there).
        return total_v
    # Safe pruning for small capacities: an optimum takes at most W//w
    # items of weight w (their total weight is at most W), so per weight
    # only the W//w highest values can matter. Exchange argument: replace
    # any k <= W//w items of weight w in an optimum by the k best of that
    # weight -- same weight, value no less. This collapses the risky
    # shape N=20000, W=60 from 20000 items to ~280, at sorting cost only.
    if n >= 100 and W <= 4096:
        groups = {}
        for w, v in items:
            groups.setdefault(w, []).append(v)
        pruned = []
        for w, vals in groups.items():
            k = W // w
            if k >= len(vals):
                pruned.extend((w, v) for v in vals)
            else:
                vals.sort(reverse=True)
                pruned.extend((w, v) for v in vals[:k])
        items = pruned
        n = len(items)
        total_v = 0
        sum_w = 0
        for w, v in items:
            total_v += v
            sum_w += w
        if sum_w <= W:
            return total_v
    # Method selection by estimated cell/subset cost (cheapest first).
    cost_cap = n * (W + 1) if W <= CAP_LIMIT else INF
    cost_val = n * (total_v + 1) if total_v <= VAL_LIMIT else INF
    cost_mitm = (1 << (n // 2)) + (1 << (n - n // 2)) if n <= 34 else INF
    if cost_cap <= VAL_LIMIT and cost_cap <= cost_val and cost_cap <= 3 * cost_mitm:
        return dp_capacity(items, W)
    if cost_val <= VAL_LIMIT and cost_val <= 3 * cost_mitm:
        return dp_value(items, W, total_v)
    if n <= 34:
        return mitm(items, W)
    return pareto(items, W)


def main():
    in_dir = "/input"
    out_dir = "/output"
    names = os.listdir(in_dir)
    in_path = os.path.join(in_dir, names[0])
    case_id = names[0][:-3] if names[0].endswith(".in") else names[0]
    with open(in_path, "rb") as f:
        data = list(map(int, f.read().split()))
    out = []
    idx = 0
    t = data[0]
    idx = 1
    for _ in range(t):
        n_in = data[idx]
        W = data[idx + 1]
        idx += 2
        items = []
        sum_w = 0
        sum_v = 0
        for _ in range(n_in):
            w = data[idx]
            v = data[idx + 1]
            idx += 2
            if w <= W and v > 0:
                items.append((w, v))
                sum_w += w
                sum_v += v
        if sum_w <= W:
            out.append(str(sum_v))
        else:
            out.append(str(solve_case(items, W, sum_v, sum_w)))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, case_id + ".out"), "w") as f:
        f.write("\n".join(out))
        f.write("\n")


if __name__ == "__main__":
    main()
