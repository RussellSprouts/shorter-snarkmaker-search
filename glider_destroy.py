import sys

import heapq
import math
from multiprocessing import Pool
import os
from dataclasses import dataclass
import argparse
import pathlib

from components import pattern_components
from life_history import write_life_history
from arg_parser import range_str_to_list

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
argparser.add_argument(
    "--beam-width",
    type=int,
    default=32
)
argparser.add_argument(
    "--lane-exclusions",
    action=argparse.BooleanOptionalAction,
    default=False,
    help="If true, interpret 2 diagonal lines of 10+ cells as marking off boundaries for lanes to exclude.",
)
argparser.add_argument(
    "--to-block",
    action=argparse.BooleanOptionalAction,
    default=False,
    help="If true, try to reduce the pattern to a block instead of destroying it."
)
argparser.add_argument(
    "--block-lane-range",
    type=range_str_to_list,
    default=None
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

    search_depth, keep, pattern, so_far, lanes_to_exclude = args
    keep = lt.pattern(keep.rle_string)(keep.x, keep.y)
    pattern = lt.pattern(pattern.rle_string)(pattern.x, pattern.y)
    stable_results = []
    tested_digests = set()
    def minimize(pattern, so_far, depth):
        px, py, pw, ph = pattern.getrect()
        min_lane = py - px - ph
        max_lane = py - px + pw

        for i in range(min_lane - 8, max_lane + 9):
            if i in lanes_to_exclude:
                continue
            for parity in (511, 512):
                test = pattern + mk_glider(i, parity)
                result = test[1024]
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

def is_block(p):
    return p.population == 4 and p.getrect()[2] == 2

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


    lanes_to_exclude = set()
    markers_p = lt.pattern()
    if args.lane_exclusions:
        markers = []
        for c in pattern_components(p):
            x, y, w, h = c.getrect()
            if c.population == w == h and c.population >= 10:
                # it is a diagonal line
                p -= c
                markers_p += c
                markers.append(y - x)
                print(c.population, f"{x=} {y=} {x-y=} {w=} {h=}")

        if len(markers) % 2:
            raise Exception("Must have exactly 2 diagonal markers with --lane-exclusions. (At least 10 cells each)")
        markers.sort()
        for lane_low, lane_high in zip(markers[::2], markers[1::2]):
            lanes_to_exclude |= set(range(lane_low-2, lane_high+3))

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
        BEAM_WIDTH=args.beam_width
        best = score(p - keep)
        beam = [(best, (), SerializedPattern.from_pattern(p))]

        while best > 0 or args.to_block:
            stable_results = []

            pool_args = ((args.depth, keep_ser, result, so_far, lanes_to_exclude) for sc, so_far, result in beam)
            for i, sr in enumerate(pool.imap_unordered(explore, pool_args)):
                print(f"Processed beam {i=}")
                stable_results += sr

            stable_results.sort(key=lambda a: (a[0], len(a[1])))
            patterns = set()
            filtered_results = []
            for sc, so_far, result in stable_results:
                if result in patterns:
                    continue
                if args.to_block:
                    result_p = lt.pattern(result.rle_string)(result.x, result.y)
                    if result_p.population > 0:
                        patterns.add(result)
                        filtered_results.append((sc, so_far, result))
                    if not is_block(result_p):
                        continue
                    
                    if args.block_lane_range:
                        x, y, w, h = result_p.getrect()
                        block_lane = y - x
                        if block_lane not in args.block_lane_range:
                            continue
                        print(f"found a block at lane {block_lane}!!!")
                    pattern = p
                    for i, (lane, parity) in enumerate(so_far):
                        pattern = pattern + mk_glider(lane, 256*i + parity)
                    print("BEST!!!!!!!", sc, so_far, pattern.rle_string())
                    print(write_life_history(
                        red=markers_p,
                        green=pattern
                    ))
                    sys.exit(0)
                else:
                    patterns.add(result)
                    filtered_results.append((sc, so_far, result))

            beam = filtered_results[0:BEAM_WIDTH]
            best = filtered_results[0][0]

            for sc, so_far, result in beam[0:1]:
                pattern = p
                for i, (lane, parity) in enumerate(so_far):
                    pattern = pattern + mk_glider(lane, 256*i + parity)
                print("BEST!!!!!!!", sc, so_far, pattern.rle_string())
                print(write_life_history(
                    red=markers_p,
                    green=pattern
                ))

    print(len(stable_results))