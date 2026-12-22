import re
import sys
from collections import namedtuple
from dataclasses import dataclass, field
from functools import total_ordering
import heapq

from gliders import mk_glider
from lifetree import lt

PATTERNS = {
    'nothing': lt.pattern(),
    'block': lt.pattern('oo$oo'),
    'hf': lt.pattern('6bo$5bobo$5bobo$6bo2$b2o7b2o$o2bo5bo2bo$b2o7b2o2$6bo$5bobo$5bobo$6bo!'),
    'beehive1': lt.pattern('bo$obo$obo$bo!'),
    'beehive2': lt.pattern('b2o$o2bo$b2o!'),
    'loaf1': lt.pattern('bo$obo$o2bo$b2o!'),
    'loaf2': lt.pattern('b2o$o2bo$obo$bo!'),
    'loaf3': lt.pattern('b2o$o2bo$bobo$2bo!'),
    'loaf4': lt.pattern('2bo$bobo$o2bo$b2o!'),
    'boat1': lt.pattern('b2o$obo$bo!'),
    'boat2': lt.pattern('bo$obo$b2o!'),
    'boat3': lt.pattern('bo$obo$2o!'),
    'boat4': lt.pattern('2o$obo$bo!'),
    'pond': lt.pattern('b2o$o2bo$o2bo$b2o!'),
    'tub': lt.pattern('bo$obo$bo!'),
    'ship1': lt.pattern('b2o$obo$2o!'),
    'ship2': lt.pattern('2o$obo$b2o!'),
}

REFLECTED = {
    k: next(n for n, p in PATTERNS.items() if p('swap_xy') == v)
    for k, v in PATTERNS.items()
}

def at_0_0(p):
    x, y, _, _ = p.getrect() or (0, 0, 0, 0)
    return p(-x, -y)

@dataclass(frozen=True)
class RecipeSegment:
    lane: int
    parity: int
    glider: OutputGlider

    def shift(self, lane_shift, depth_shift):
        return RecipeSegment(
            lane=self.lane + lane_shift,
            parity=self.parity,
            glider=self.glider.shift(depth_shift) if self.glider else None
        )

    def with_unknown_parity(self):
        return RecipeSegment(
            lane=self.lane,
            parity='?',
            glider=self.glider
        )

    def reflect(self):
        return RecipeSegment(
            lane=-self.lane + 1,
            parity=self.parity,
            glider=None if self.glider is None else self.glider.reflect()
        )

    def __repr__(self):
        if self.glider:
            return f"(l{self.lane},{self.parity},{self.glider})"
        return f"(l{self.lane},{self.parity})"

@dataclass(frozen=True)
class OutputGlider:
    depth: int
    parity: int
    direction: str

    def shift(self, depth_shift):
        return OutputGlider(self.depth + depth_shift, self.parity, self.direction)

    def __repr__(self):
        return f"glider(d{self.depth},ph{self.parity},{self.direction})"

    def reflect(self):
        if self.direction == '⬃':
            return OutputGlider(self.depth-1, self.parity, '⬀')

        else:
            return OutputGlider(self.depth+1, self.parity, '⬃')

@total_ordering
@dataclass(frozen=True)
class Recipe:
    start: str
    end: str
    recipe: list[RecipeSegment]
    dx: int
    dy: int
    glider: OutputGlider

    def __lt__(self, other):
        return len(self.recipe) < len(other.recipe)

    def then(self, other):
        if other.start != self.end:
            raise Exception("cannot extend -- recipes can't combine")
        if self.glider and other.glider:
            raise Exception("cannot extend -- two gliders")
        
        lane_shift = self.dy - self.dx
        depth_shift = self.dx + self.dy
        next_recipe = list(map(lambda a: a.shift(lane_shift, depth_shift), other.recipe))
        if self.end in ('tl', 'blink'):
            next_recipe[0] = next_recipe[0].with_unknown_parity()

        glider = None
        if self.glider:
            glider = self.glider
        elif other.glider:
            glider = other.glider.shift(depth_shift)

        dx = self.dx + other.dx
        dy = self.dy + other.dy
        if other.end == 'nothing':
            dx, dy = 0, 0

        return Recipe(self.start, other.end, self.recipe + next_recipe, dx, dy, glider)

    def signature(self):
        dl, dd = self.dy - self.dx, self.dx + self.dy
        return (self.start, dd, dl, self.dy, self.glider)

    def is_periodic(self):
        return self.start in ('tl', 'blink') or self.end in ('tl', 'blink')

    def __repr__(self):
        dl, dd = self.dy - self.dx, self.dx + self.dy
        if self.glider:
            return f"{self.start} -> {self.glider} -> {self.end}(l{dl:+}, d{dd:+}): {self.recipe}"
        return f"{self.start} -> {self.end}(l{dl:+}, d{dd:+}): {self.recipe}"

    def reflect(self):
        return Recipe(
            start=REFLECTED[self.start],
            end=REFLECTED[self.end],
            recipe=list(map(lambda a: a.reflect(), self.recipe)),
            dx=self.dy,
            dy=self.dx,
            glider=None if self.glider is None else self.glider.reflect()
        )

    def rle_string(self):
        p = PATTERNS[self.start].__copy__()
        for i, segment in enumerate(self.recipe):
            parity = 0 if segment.parity == '?' else segment.parity
            p += mk_glider(segment.lane, (i + 1) * 256 + parity)
        return p.rle_string()

recipes = []
with open(sys.argv[1]) as f:
    for line in f:
        if '->' in line:
            m = re.match(r"""^(\w+)(?: -> glider)? -> (\w+) \('([^']*)', (.*)\) ([-0-9]+) ([-0-9]+)$""", line)
            if not m:
                print("Warning: unparsed line", line)
                continue
            start, end, rle, recipe, x, y = m.groups()
            parsed_recipe = []
            output_glider = None
            for lane, parity, glider in re.findall(r"""\(([-0-9]+), ([-0-9]+), ('[^']*'|None)\)""", recipe):
                if glider == 'None':
                    parsed_recipe.append(RecipeSegment(int(lane), int(parity), None))
                else:
                    parsed_glider = re.match(r"'xq4_153\(d([-0-9]+)\)\(ph([0-3])\)\(.(.).\)'", glider)
                    if not parsed_glider:
                        print("Warning: unparsed glider", glider)
                        continue
                    depth, phase, direction = parsed_glider.groups()
                    output_glider = OutputGlider(int(depth), int(phase), direction)
                    parsed_recipe.append(RecipeSegment(int(lane), int(parity), output_glider))
            if start in PATTERNS and end in PATTERNS:
                rec = Recipe(start, end, parsed_recipe, int(x), int(y), output_glider)
                recipes.append(rec)
                recipes.append(rec.reflect())

heapq.heapify(recipes)
known_signatures = {}
known_recipes = list(recipes)

while recipes:
    a = heapq.heappop(recipes)
    sig = a.signature()
    if sig in known_signatures:
        continue
    known_signatures[sig] = a
    if not a.glider or a.glider.direction == '⬀':
        print(a, a.rle_string())
    for b in known_recipes:
        if b.start != a.end:
            continue
        if a.glider and b.glider:
            continue
        if len(a.recipe) + len(b.recipe) < 9:
            ab = a.then(b)
            heapq.heappush(recipes, ab)
