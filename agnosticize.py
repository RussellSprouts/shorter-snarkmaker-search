"""Processes a slow salvo to find equivalent 
"""

import itertools
import collections
import math
import sys
import re
import argparse
import pathlib
from dataclasses import dataclass
import heapq
import functools
from collections import defaultdict, namedtuple

from probability import relative_probability
from gliders import extract_recipe_lanes, mk_glider
from lifetree import lt

argparser = argparse.ArgumentParser(
    prog="compile_p120_optimal.py", description="Compile slow salvos to the p120 arm"
)
argparser.add_argument(
    "salvo",
    type=pathlib.Path,
    help="The rle file for the slow salvo."
)
argparser.add_argument(
    "--period",
    type=int,
    default=120
)
argparser.add_argument(
    "--toolkit-file",
    type=pathlib.Path,
    default=pathlib.Path("recipes/sc90b5p120-gliders.txt")
)
argparser.add_argument(
    "--min-follow",
    type=int,
    default=90
)
argparser.add_argument(
    "--direction",
    type=str,
    choices = ["SW", "NE"],
    default = 'SW'
)
argparser.add_argument(
    "--color",
    type=int,
    choices = [0, 1],
    default=1
)
argparser.add_argument(
    "--parity",
    type=int,
    choices=[0, 1],
    default=0
)
argparser.add_argument(
    "--optimize",
    type=str,
    choices=["time", "population"],
    default="time",
)
argparser.add_argument(
    "--beam-width",
    type=int,
    default=100
)
argparser.add_argument(
    "--max-stabilization-gens",
    type=int,
    default=2048
)
argparser.add_argument(
    "--explicit-swim",
    default=False,
    action=argparse.BooleanOptionalAction
)

args = argparser.parse_args()

RecipeStep = namedtuple("RecipeStep", ("lane", "parity", "kind", "i", "digest", "pattern"))

class P2HashablePattern:
    pattern: Pattern
    pattern1: Pattern

    def __init__(self, p):
        self.pattern = p
        self.pattern1 = p[1]

    def __hash__(self):
        x1, y1, _, _ = self.pattern.getrect() or (0,0,0,0)
        x2, y2, _, _ = self.pattern1.getrect() or (0,0,0,0)

        return hash((x1+x2, y1+y2, self.pattern.digest() + self.pattern1.digest()))

    def __eq__(self, other):
        return self.pattern == other.pattern or self.pattern == other.pattern1

@functools.lru_cache()
def simulate(target: P2HashablePattern, lane, parity, kind, max_gens=2048):
    p = target.pattern + mk_glider(lane, max_gens//2 - parity)
    p = p[max_gens]
    if p[2] != p:
        return 'unstable'
    return p

class RecipeDag:
    """Creates a dependency graph for gliders in a slow salvo
    that approximates the actual dependencies between them, showing
    alternate orders and gliders that are possibly valid.
    """

    def __init__(self, lanes, starting_block, keep_order=False, max_gens=2048, verbose=False):
        birthdays = {}
        periodic_birthdays = {}
        dependencies = {}
        dependencies[0] = set([-1])
        should_create = {}
        should_delete = {}
        should_create_periodic = {}
        should_delete_periodic = {}
        should_rephase_periodic = {}
        periodic_dependencies = defaultdict(set)
        flight_paths = {}
        flight_paths_before = {}

        def coords(patt):
            return map(lambda c: (int(c[0]), int(c[1])), patt.coords())

        for c in coords(starting_block):
            birthdays[c] = -1

        for c in coords(starting_block ^ starting_block[1]):
            periodic_birthdays[c] = -1

        debug = lt.pattern()
        pattern = starting_block
        for i in range(0, len(lanes)):
            dependencies[i] = set()

        for i, (lane, parity) in enumerate(lanes):
            old = pattern
            # cells that were periodic
            old_periodic = old[1] ^ old

            new = pattern + mk_glider(lane, max_gens//2 - parity)
            debug += new(i * 400, 0)
            flight_path = lt.pattern()
            for _ in range(0, max_gens // 2):
                next = new[2]
                flight_path |= (next - new)
                flight_path |= (new - next)
                if new == next:
                    break
                new = next
            else:
                print(debug.rle_string())
                print(i, lane, parity)
                raise Exception(f"Slow salvo didn't stabilize in {max_gens} gens!")

            flight_path -= old
            flight_path -= old_periodic
            flight_paths[i] = flight_path
            flight_paths_before[i] = flight_path & old

            deleted = old - new
            created = new - old

            should_delete[i] = deleted
            should_create[i] = created

            for c in coords(deleted):
                dependencies[i].add(birthdays[c])
                del birthdays[c]

            for c in coords(created):
                birthdays[c] = i

            # calculate which glider's phases affect the
            # phase of what this glider touched.
            new_periodic = new[1] ^ new
            deleted_periodic = old_periodic - new_periodic
            created_periodic = new_periodic - old_periodic
            shared_periodic = old_periodic & new_periodic
            rephased_periodic = shared_periodic & (old_periodic ^ new_periodic)
            
            should_create_periodic[i] = created_periodic
            should_delete_periodic[i] = deleted_periodic
            should_rephase_periodic[i] = rephased_periodic

            for c in coords(deleted_periodic):
                periodic_dependencies[i].add(periodic_birthdays[c])
                del periodic_birthdays[c]

            for c in coords(created_periodic):
                periodic_birthdays[c] = i

            for c in coords(rephased_periodic):
                # we changed the phase of this periodic
                # cell, so we depend on the original phase
                # and set a new phase.
                periodic_dependencies[i].add(periodic_birthdays[c])
                periodic_birthdays[c] = i

            pattern = new

        # Any remaining birthdays are cells that are
        # live and remain live until the very end.
        # If they are in the flight path of a previous
        # glider, then they would block it. Add deps to
        # handle that case.
        for coord, creator in birthdays.items():
            p = lt.pattern('o')(coord[0], coord[1])
            for flight, path in flight_paths.items():
                if flight >= creator:
                    continue
                if (p & path).nonempty():
                    dependencies[creator].add(flight)

        if keep_order:
            for i in dependencies.keys():
                dependencies[i].add(i - 1)

        # compute the transitive closure of dependencies
        transitive_dependencies = defaultdict(set)
        for i in dependencies.keys():
            dependencies[i].add(i)

        for k in dependencies.keys():
            for i in dependencies.keys():
                for j in dependencies.keys():
                    if j in dependencies[i] or ((k in dependencies[i]) and (j in dependencies[k])):
                        transitive_dependencies[i].add(j)

        reduced_dependencies = transitive_dependencies
        for i in reduced_dependencies.keys():
            reduced_dependencies[i].discard(i)

        for j in reduced_dependencies.keys():
            for i in reduced_dependencies.keys():
                if j in reduced_dependencies[i]:
                    for k in reduced_dependencies.keys():
                        if k in reduced_dependencies[j]:
                            reduced_dependencies[i].discard(k)

        # Any periodic cells that are present at the end
        # must keep their phase
        last_glider = len(lanes) - 1
        for coord, creator in periodic_birthdays.items():
            periodic_dependencies[last_glider].add(creator)

        # Compute transitive closure
        transitive_periodic_dependencies = defaultdict(set)
        all_deps = set()
        for i, deps in periodic_dependencies.items():
            periodic_dependencies[i].add(i)
            all_deps.update(deps)
        for i in all_deps:
            periodic_dependencies[i].add(i)
        for k in periodic_dependencies.keys():
            for i in periodic_dependencies.keys():
                for j in periodic_dependencies.keys():
                    if j in periodic_dependencies[i] or ((k in periodic_dependencies[i]) and (j in periodic_dependencies[k])):
                        transitive_periodic_dependencies[i].add(j)

        reachable_from_end = set(transitive_periodic_dependencies[last_glider])

        # remove reflexive edges
        for i in transitive_dependencies.keys():
            transitive_periodic_dependencies[i].discard(i)
            if not transitive_periodic_dependencies[i]:
                del transitive_periodic_dependencies[i]
        for i in periodic_dependencies.keys():
            periodic_dependencies[i].discard(i)

        periodic_depended_on = set()
        has_periodic_dependencies = set()
        for i, deps in transitive_periodic_dependencies.items():
            if not deps:
                continue
            has_periodic_dependencies.add(i)
            periodic_depended_on.update(deps)

        rephasable_gliders = periodic_depended_on - has_periodic_dependencies - reachable_from_end
        p1_gliders = set(dependencies.keys()) - periodic_depended_on - has_periodic_dependencies

        self.lanes = lanes
        self.starting_block = starting_block
        self.dependencies = reduced_dependencies
        self.periodic_dependencies = periodic_dependencies
        self.should_create = should_create
        self.should_delete = should_delete
        self.should_create_periodic = should_create_periodic
        self.should_delete_periodic = should_delete_periodic
        self.should_rephase_periodic = should_rephase_periodic
        self.rephasable_gliders = rephasable_gliders
        self.flight_paths = flight_paths
        self.flight_paths_before = flight_paths_before
        self.p1_gliders = p1_gliders

    @functools.lru_cache(2**12)
    def _simulate(self, lanes, max_gens=2048):
        """Simulates the results of the given tuple of glider numbers. Cached.
        Returns 'unstable' if the result is not stable."""
        if not lanes:
            return self.starting_block
        lane, parity, kind = lanes[-1]
        p = self._simulate(lanes[:-1], max_gens=max_gens) + mk_glider(lane, max_gens//2 - parity)
        p = p[max_gens]
        if kind == 'rephase':
            p = p[1]
        if p[2] != p:
            return "unstable"
        return p

    def get_possible_gliders(self, i, include_shifts=False):
        lane, parity = self.lanes[i]
        possibilities = [
            (lane, parity, 'orig')
        ]
        if i in self.rephasable_gliders:
            possibilities.append(
                (lane,  1 - parity, 'rephase')
            )
        elif i in self.p1_gliders:
            possibilities.append(
                (lane, 1 - parity, 'p1-rephase')
            )
        if include_shifts:
            for i in range(-20, 20):
                if i == 0:
                    continue
                possibilities.append(
                    (lane + i, parity, f'shift{i}')
                )
                possibilities.append(
                    (lane + i, 1 - parity, f'shift{i}-rephase')
                )

        return possibilities

    def should_check(self, i, old):
        return (self.flight_paths[i] & old) == self.flight_paths_before[i]

    def matches_diff(self, i, old, new):
        deleted = old - new
        created = new - old
        new_periodic = new[1] ^ new

        if deleted - new_periodic != self.should_delete[i] - new_periodic:
            return False
        if created - new_periodic != self.should_create[i] - new_periodic:
            return False

        old_periodic = old[1] ^ old
        deleted_periodic = old_periodic - new_periodic
        created_periodic = new_periodic - old_periodic
        shared_periodic = old_periodic & new_periodic
        rephased_periodic = shared_periodic & (old_periodic ^ new_periodic)

        if deleted_periodic != self.should_delete_periodic[i]:
            return False
        if created_periodic != self.should_create_periodic[i]:
            return False
        if rephased_periodic != self.should_rephase_periodic[i]:
            return False
        
        return True


    def get_next(self, so_far: tuple[RecipeStep], max_gens=2048, include_shifts=False) -> list[RecipeStep]:
        so_far_set = set(s.i for s in so_far)
        so_far_set.add(-1)

        lanes = tuple(s[0:3] for s in so_far)
        before = self._simulate(lanes, max_gens=max_gens)

        results = []

        for i, dependencies in self.dependencies.items():
            if i in so_far_set:
                # we've already sent this glider
                continue

            if not self.should_check(i, before):
                continue

            if any(d not in so_far_set for d in dependencies):
                # we don't have the dependencies for this glider
                continue

            for lane, parity, kind in self.get_possible_gliders(i, include_shifts=include_shifts):
                after = self._simulate(lanes + ((lane, parity, kind),), max_gens=max_gens)
                if isinstance(after, str) and after == 'unstable':
                    continue
                if not self.matches_diff(i, before, after):
                    continue
                
                # glider is likely valid!
                results.append(RecipeStep(lane, parity, kind, i, after.digest(), P2HashablePattern(after)))

        return results

PERIOD = args.period
TOOLKIT_FILE = args.toolkit_file
DIRECTION = args.direction

Recipe = collections.namedtuple("Recipe", ["offset", "consumed", "recipe", "min_follow", "to_state", "requires_state", "symbol"])
SwimResult = collections.namedtuple("SwimResult", ["first_possible_time", "target", "next_glider", "emits", "emits_str", "emits_symbols"])

symbol_names = {
    'SW black even': 'g1',
    'SW black odd': 'g2',
    'SW white even': 'g3',
    'SW white odd': 'g4',
    'NE black even': 'g5',
    'NE black odd': 'g6',
    'NE white even': 'g7',
    'NE white odd': 'g8',
    'Swim': 'swim_'
}
letters = 'abcdefghijklmnopqrstuvwxyz'
def get_letter(i):
    l = len(letters)
    if i < l:
        return letters[i]
    else:
        return letters[i % l] * (i // len(letters))

chunks = {}
with open(TOOLKIT_FILE, 'r', encoding='utf-8') as f:
    header = True
    chunk = []
    name = ""
    recipe_in_chunk = 0
    for line in f:
        line = line.strip()
        if header:
            name = line
            header = False
            recipe_in_chunk = 0
        elif not line:
            header = True
            chunks[name] = chunk
            chunk = []
        else:
            recipe = tuple(map(int, line[:line.index('(')-2].split(',')))
            min_follow = int(re.search(r'\((\d+)\)', line).group(1))
            consumed = int(re.search(r'\{consumed:\s*(\d+)\}', line).group(1))
            glider_match = re.search(r'glider\(d(-?\d+)\)', line)
            offset = int(glider_match.group(1)) if glider_match else 0
            to_state_match = re.search(r'\{to state: (\d+)\}', line)
            to_state = int(to_state_match.group(1)) if to_state_match else 0
            requires_state_match = re.search(r'\{requires state: (\d+)\}', line)
            requires_state = int(requires_state_match.group(1)) if requires_state_match else 0 
            symbol = symbol_names.get(name, '') + get_letter(recipe_in_chunk)
            recipe_in_chunk += 1
            chunk.append(Recipe(offset, consumed, recipe, min_follow, to_state, requires_state, symbol))
    if chunk: chunks[name] = chunk
library = {
    (1, 1): chunks[DIRECTION + " black even"],
    (1, 0): chunks[DIRECTION + " black odd"],
    (0, 1): chunks[DIRECTION + " white even"],
    (0, 0): chunks[DIRECTION + " white odd"],
    'swim': chunks['Swim']
}

with open(args.salvo, 'r') as file:
    rle = file.read()
    recipe, starting_block = extract_recipe_lanes(lt.pattern(rle), enforce_signed_byte=False, relative_to='first')
    starting_block = starting_block[1]

    print("Calculating recipe dag, this may take a few seconds...", file=sys.stderr)
    dag = RecipeDag(recipe, starting_block, keep_order=False, max_gens=args.max_stabilization_gens)

start_pattern = P2HashablePattern(starting_block)
end_pattern = P2HashablePattern(dag._simulate(tuple(map(lambda x: (x[0], x[1], 'orig'), recipe))))
patterns_to_process = {start_pattern}
patterns_reached = defaultdict(list, {start_pattern: [()]})
patterns_leading_to = defaultdict(set)

intermediates_by_len = defaultdict(list)
i = 0
while patterns_to_process:
    p = patterns_to_process.pop()

    if i % 1000 == 0:
        print("Found new intermediate", file=sys.stderr)
        print(p.pattern.rle_string(), file=sys.stderr)
    i += 1

    way_to_reach = patterns_reached[p][0]
    intermediates_by_len[len(way_to_reach)].append(p)
    possible_next_gliders = dag.get_next(way_to_reach)
    for g in possible_next_gliders:
        patterns_to_process.add(g.pattern)
        patterns_leading_to[g.pattern].add(p)
        patterns_reached[g.pattern].append(way_to_reach + (g,))

def find_all_valid_intermediates():
    to_process = {end_pattern}
    processed = set()

    while to_process:
        p = to_process.pop()
        if p in processed:
            continue
        processed.add(p)
        to_process |= patterns_leading_to[p]

    return processed

def total_log_prob(p):
    return relative_probability(p.pattern)

valid_intermediates = find_all_valid_intermediates()
debug_pattern = lt.pattern()
for i in sorted(intermediates_by_len.keys()):
    patterns = intermediates_by_len[i]
    for j, p in enumerate(sorted(set(filter(lambda a: a in valid_intermediates, patterns)), key=total_log_prob, reverse=True)):
        debug_pattern += p.pattern(j * 256, i * 256)
print(debug_pattern.rle_string())

def adjust_recipe(a):
    lane, phase = a
    lane = lane + args.color
    if args.direction == 'NW':
        lane = -lane
    if args.direction == 'SW':
        lane = lane - 1
    phase = phase + args.parity
    return (lane, phase)

@dataclass
class Partial:
    nextgl: int
    time: int
    emits: list[int]
    emits_str: list[str]
    emits_symbols: list[str]
    emits_recipes: dict[str,str]
    state: int

    def __lt__(self, other):
        match args.optimize:
            case 'time':
                return (self.time, len(self.emits)) < (other.time, len(other.emits))
            case 'population':
                return (len(self.emits), self.time) < (len(other.emits), other.time)


def get_possible_gliders():
    """Finds the list of simple agnosticizations for each recipe step.
    It's a static list -- alternate gliders that are guaranteed to work
    no matter what we've sent so far"""
    possible_gliders = []
    so_far = []
    for i in range(0, len(recipe)):
        possibilities = dag.get_next(tuple(so_far), max_gens=args.max_stabilization_gens)
        filtered_possibilities = list(filter(
            lambda a: a.kind != 'rephase',
            possibilities
        ))
        # append one of the possibilities since this is a static version
        so_far.append(filtered_possibilities[0])
        possible_gliders.append(filtered_possibilities)
    return possible_gliders


class Beam:
    def __init__(self):
        self.beams_by_end_state = collections.defaultdict(list)

    def add(self, partial):
        beam = self.beams_by_end_state[partial.state]
        heapq.heappush(beam, partial)
        if len(beam) > args.beam_width:
            beam.pop()

    def __iter__(self):
        return heapq.merge(*self.beams_by_end_state.values())

    def best(self, state=None):
        if state is not None:
            return self.beams_by_end_state[state][0]
        return next(self.__iter__())



def compile():
    beam = [Partial(0, -float('inf'), [], [], [], {}, 0)]

    recipe_steps = get_possible_gliders()
    for step_no, step in enumerate(recipe_steps):
        print(f"Step {step_no}")
        newbeam = Beam()
        for possible_glider in step:
            gli = adjust_recipe((possible_glider.lane, possible_glider.parity))
            color = gli[0] % 2
            phase = gli[1] % 2
            gli_lane = gli[0]
            print(f"  {color=} {phase=} {gli_lane=}")

            for rec in library[(color, phase)]:
                # the mod 8 timing of the first glider
                # and the rest
                recipe_parity, *recipe_rest = rec.recipe

                # try each recipe on each position in the beam
                for pos in beam:
                    if rec.requires_state != pos.state:
                        continue
                    first_possible_time = pos.time
                    next_glider = pos.nextgl
                    target = pos.nextgl + (gli_lane - rec.offset) * 4 + recipe_parity
                    offset = (target - recipe_parity) % 8
                    emits = list(pos.emits)
                    emits_str = list(pos.emits_str)
                    emits_symbols = list(pos.emits_symbols)
                    emits_recipes = dict(pos.emits_recipes)

                    if pos.state != 0 and target < first_possible_time:
                        # we can't use swim recipes except in state 0
                        continue

                    while target < first_possible_time:
                        swim_results = []

                        for swimrec in library['swim']:
                            swim_parity = swimrec.recipe[0]
                            swim_recipe_start = first_possible_time + (swim_parity - first_possible_time + offset) % 8
                            swim_emits = [swim_recipe_start]
                            swim_emits_str = (tuple(map(str, swimrec.recipe)) + (f'swim {swimrec.consumed}', f'({swimrec.min_follow})'))
                            for i in itertools.accumulate(swimrec.recipe[1:]):
                                swim_emits.append(swim_recipe_start + i)
                            swim_results.append(SwimResult(
                                first_possible_time=swim_emits[-1] + swimrec.min_follow,
                                target=target + PERIOD * swimrec.consumed,
                                next_glider=next_glider + PERIOD * swimrec.consumed,
                                emits=swim_emits,
                                emits_str=swim_emits_str,
                                emits_symbols=[f"swim_{swimrec.consumed}"]
                            ))

                        solutions = list(filter(lambda r: r.target > r.first_possible_time, swim_results))

                        if solutions:
                            # if there are recipes that move us far enough,
                            # take the fastest one
                            solutions.sort(key=lambda r: r.first_possible_time)
                            best = solutions[0]
                        else:
                            # otherwise take the one that brings us closest.
                            swim_results.sort(key=lambda r: r.first_possible_time - r.target)
                            best = swim_results[0]

                        first_possible_time = best.first_possible_time
                        target = best.target
                        offset = (target - recipe_parity) % 8
                        next_glider = best.next_glider
                        emits.extend(best.emits)
                        emits_str.extend(best.emits_str)
                        if args.explicit_swim:
                            emits_symbols.extend(best.emits_symbols)

                    wait = ((target - first_possible_time) // 8) * 8
                    if wait != 0 and math.isfinite(wait):
                        emits_str.append(f'wait {wait}')
                    emits.append(target)
                    for i in itertools.accumulate(recipe_rest):
                        emits.append(target + i)
                    emits_str.extend(tuple(map(str, rec.recipe)) + (f'swim {rec.consumed}', f'({rec.min_follow})'))
                    emits_symbols.append(f'{rec.symbol}(d{gli_lane})')
                    rec_desc = f'let {rec.symbol}(d{rec.offset + int(args.direction == 'SW')}) = {recipe_parity}, {', '.join(map(str, recipe_rest))}, swim {rec.consumed}, ({rec.min_follow}) in'
                    if rec.requires_state > 0:
                        rec_desc += f' # (requires state {rec.requires_state})'
                    if rec.to_state > 0:
                        rec_desc += f' # (to state {rec.to_state})'
                    emits_recipes[rec.symbol] = rec_desc

                    next_glider += PERIOD * rec.consumed
                    time = emits[-1] + rec.min_follow
                    new = Partial(next_glider, time, emits, emits_str, emits_symbols, emits_recipes, rec.to_state)
                    newbeam.add(new)
        beam = newbeam

    timings = []
    ctime = 0
    for i in beam.best(0).emits:
        timings.append(i - ctime)
        ctime = i
    print("gliders =", len(timings))
    print("duration =", beam.best(0).time)
    print(timings)
    print(', '.join(beam.best(0).emits_str))
    print("#######################################################")
    print('\n'.join(sorted(beam.best(0).emits_recipes.values())))
    emits_symbols = beam.best(0).emits_symbols
    max_width = max(len(a) for a in emits_symbols)
    for group in itertools.batched(beam.best(0).emits_symbols, 10):
        print(''.join(f'{a}, '.ljust(max_width+2) for a in group))
