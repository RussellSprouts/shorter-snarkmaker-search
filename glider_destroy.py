import sys

import heapq
import math
from multiprocessing import Pool
import os
from dataclasses import dataclass
import argparse
import pathlib

argparser = argparse.ArgumentParser(
    prog="glider_destroy.py", description="Delete objects using gliders"
)
argparser.add_argument(
    "--rle",
    help="The rle of the item to destroy using NW gliders"
)
argparser.add_argument(
    "--rle-file",
    type=pathlib.Path,
    help="The rle file of the item to destroy using NW gliders"
)
argparser.add_argument(
    "--keep",
    help="The rle of the parts of the item to keep"
)
argparser.add_argument(
    "--depth",
    type=int,
    default=2,
    help="Search depth per round"
)

@dataclass(frozen=True)
class SerializedPattern:
    x: int
    y: int
    rle_string: str

    def from_pattern(p):
        x, y, _, _ = p.getrect() or (0, 0, 0, 0)
        return SerializedPattern(x, y, p.rle_string())

def score(p):
    from components import pattern_components

    if p.population == 0:
        return 0
    xs = []
    ys = []
    comps = pattern_components(p)
    for c in comps:
        x, y, _, _ = c.getrect()
        xs.append(x)
        ys.append(y)

    s = 0
    cx = sum(xs) / len(xs)
    cy = sum(ys) / len(ys)
    for x, y in zip(xs, ys):
        s += math.sqrt((x - cx)**2 + (y - cy)**2)

    s = s / len(comps)

    return s + p.population

def explore(args):
    from lifetree import lt
    from gliders import mk_glider

    search_depth, keep, pattern, so_far = args
    keep = lt.pattern(keep.rle_string)(keep.x, keep.y)
    pattern = lt.pattern(pattern.rle_string)(pattern.x, pattern.y)
    stable_results = []
    tested_digests = set()
    def minimize(pattern, so_far, depth):
        px, py, pw, ph = pattern.getrect()
        min_lane = px - py - ph
        max_lane = px - py + pw

        for i in range(min_lane - 8, max_lane + 9):
            for parity in (511, 512):
                test = pattern + mk_glider(i, parity)
                result = test[512]
                if result == result[2]:
                    digest = result.digest() + result[1].digest() + len(so_far)
                    if digest in tested_digests:
                        continue

                    if keep.nonempty():
                        if (result & keep) != keep:
                            continue

                    tested_digests.add(digest)
                    new_so_far = so_far + ((i, parity),)
                    stable_results.append((score(result - keep), new_so_far, SerializedPattern.from_pattern(result)))
                    if depth > 0 and (result - keep).population > 0:
                        minimize(result, new_so_far, depth - 1)
    minimize(pattern, so_far, search_depth - 1)
    return stable_results


if __name__ == '__main__':
    args = argparser.parse_args()

    from lifetree import lt
    from gliders import mk_glider

    if args.rle_file:
        with open(args.rle_file) as f:
            rle = f.read()
    else:
        rle = args.rle

    p = lt.pattern(rle)

    keep = lt.pattern()
    keep_ser = SerializedPattern.from_pattern(keep)
    if args.keep:
        keep = lt.pattern(args.keep)
        m = p.match(keep)
        if m.population != 1:
            raise ValueError("Keep pattern should appear exactly once in the pattern")
        keep = m.convolve(keep)
        keep_ser = SerializedPattern.from_pattern(keep)

    with Pool(processes=os.cpu_count() - 1) as pool:
        BEAM_WIDTH=32
        best = score(p - keep)
        beam = [(best, (), SerializedPattern.from_pattern(p))]

        while best > 0:
            stable_results = []

            pool_args = ((args.depth, keep_ser, result, so_far) for sc, so_far, result in beam)
            for i, sr in enumerate(pool.imap_unordered(explore, pool_args)):
                print(f"Processed beam {i=}")
                stable_results += sr

            stable_results.sort(key=lambda a: (a[0], len(a[1])))
            patterns = set()
            filtered_results = []
            for sc, so_far, result in stable_results:
                if result in patterns:
                    continue
                patterns.add(result)
                filtered_results.append((sc, so_far, result))

            beam = filtered_results[0:BEAM_WIDTH]
            best = filtered_results[0][0]

            for sc, so_far, result in beam[0:1]:
                pattern = p
                for i, (lane, parity) in enumerate(so_far):
                    pattern = pattern + mk_glider(lane, 256*i + parity)
                print("BEST!!!!!!!", sc, so_far, pattern.rle_string())

    print(len(stable_results))