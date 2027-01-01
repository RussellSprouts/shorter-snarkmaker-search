"""
Uses the eater seeds found in the pslmake database to find ways
to insert eaters into positions in a goal pattern.
"""

from lifetree import lt
from life_history import write_life_history
from probability import relative_probability

from dataclasses import dataclass


@dataclass(frozen=True)
class Seed:
    pattern: Pattern
    result: Pattern

wanted_eater = lt.pattern('''
x = 4, y = 4, rule = B3/S23
2b2o$3bo$3o$o!
''')

halo = lt.pattern('3o$3o$3o')
goal = lt.pattern('''x = 19, y = 23, rule = B3/S23
9b2o$8bobo$2b2o4bo$o2bo2b2ob4o$2obobobobo2bo$3bobobobo$3bobob2o$4bo2$
17b2o$8b2o7bo$8b2o5bobo$15b2o7$5b2o$6bo$3b3o$3bo!
''').centre()
goal_x, goal_y, _, _ = goal.match(wanted_eater, halo=halo).getrect()
goal = goal(-goal_x, -goal_y)

vertical_line = lt.pattern('o$o$o$o$o$o$o$o$o$o$o$o$o')

seeds = []
with open('./recipes/seeds/eater.txt') as f:
    for rle in f:
        for o in ('identity', 'swap_xy'):
            p = lt.pattern(rle)(o)
            result = p[1024]
            eater = result.match(wanted_eater, halo=halo)
            if eater.empty():
                continue
            for x,y in eater.coords():
                seeds.append(Seed(p(-x,-y), result(-x, -y)))

valid_results = {}
goal_prob = relative_probability(goal)
missing = goal - wanted_eater
for s in seeds:
    for off in (0, 1):
        sp = s.pattern[off]
        if (missing & sp).nonempty():
            continue
        test = missing + sp
        if relative_probability(test) + 2 < goal_prob:
            continue
        result = test[1024]
        if (result & goal) == goal:
            valid_results[test.digest()] = test

final_pattern = lt.pattern('b')

for i, v in enumerate(sorted(valid_results.values(), key=relative_probability, reverse=True)):
    final_pattern |= v(i*256, 0) | vertical_line(i*256+128, 0)

print(final_pattern.rle_string())
