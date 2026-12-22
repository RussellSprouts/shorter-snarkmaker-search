from lifetree import lt
from gliders import mk_glider
from components import pattern_components
import os
from multiprocessing import Pool
import multiprocessing
import sys
from speedometer import Speedometer

def glide_reflect_digest(p):
    digest = p.digest()
    gr = p('swap_xy')
    gr_digest = gr.digest()
    digest1 = p[1].digest()
    gr_digest1 = gr[1].digest()
    return digest, sum({digest, gr_digest, digest1, gr_digest1})

double_gliders = [
    (5, 138, 129, 219), # (90) {total: 576} {consumed: 5} glider(d-1)(ph0)(♝⬃⓪),(d-1)(ph1)(♝⬃①)
    (5, 138, 121, 221), # (90) {total: 570} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d-2)(ph2)(♗⬃⓪)
    (5, 138, 121, 219), # (90) {total: 568} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d-3)(ph0)(♝⬃⓪)
    (5, 138, 90, 140, 91), # (90) {total: 549} {consumed: 4} glider(d-1)(ph1)(♝⬃①),(d-4)(ph2)(♗⬃⓪)
    (5, 138, 129, 221), # (90) {total: 578} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d0)(ph2)(♗⬃⓪)
    (5, 138, 137, 219), # (90) {total: 584} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d1)(ph0)(♝⬃⓪)
    (5, 138, 106, 156, 98), # (90) {total: 588} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d1)(ph1)(♝⬃①)
    (5, 138, 169, 221), # (90) {total: 618} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d10)(ph2)(♗⬃⓪)
    (5, 138, 177, 219), # (90) {total: 624} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d11)(ph0)(♝⬃⓪)
    (5, 138, 146, 187, 95), # (90) {total: 656} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d11)(ph1)(♝⬃①)
    (5, 138, 177, 221), # (90) {total: 626} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d12)(ph2)(♗⬃⓪)
    (5, 138, 185, 219), # (90) {total: 632} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d13)(ph0)(♝⬃⓪)
    (5, 138, 154, 187, 95), # (90) {total: 664} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d13)(ph1)(♝⬃①)
    (5, 138, 185, 221), # (90) {total: 634} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d14)(ph2)(♗⬃⓪)
    (5, 138, 193, 219), # (90) {total: 640} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d15)(ph0)(♝⬃⓪)
    (5, 138, 162, 187, 95), # (90) {total: 672} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d15)(ph1)(♝⬃①)
    (5, 138, 193, 221), # (90) {total: 642} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d16)(ph2)(♗⬃⓪)
    (5, 138, 201, 219), # (90) {total: 648} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d17)(ph0)(♝⬃⓪)
    (5, 138, 170, 187, 95), # (90) {total: 680} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d17)(ph1)(♝⬃①)
    (5, 138, 201, 221), # (90) {total: 650} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d18)(ph2)(♗⬃⓪)
    (5, 138, 209, 219), # (90) {total: 656} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d19)(ph0)(♝⬃⓪)
    (5, 138, 178, 187, 95), # (90) {total: 688} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d19)(ph1)(♝⬃①)
    (5, 138, 137, 221), # (90) {total: 586} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d2)(ph2)(♗⬃⓪)
    (5, 138, 209, 221), # (90) {total: 658} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d20)(ph2)(♗⬃⓪)
    (5, 138, 217, 219), # (90) {total: 664} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d21)(ph0)(♝⬃⓪)
    (5, 138, 186, 187, 95), # (90) {total: 696} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d21)(ph1)(♝⬃①)
    (5, 138, 217, 221), # (90) {total: 666} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d22)(ph2)(♗⬃⓪)
    (5, 138, 225, 219), # (90) {total: 672} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d23)(ph0)(♝⬃⓪)
    (5, 138, 194, 187, 95), # (90) {total: 704} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d23)(ph1)(♝⬃①)
    (5, 138, 118, 93, 137), # (110) {total: 596} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d23)(ph2)(♝⬃⓪)
    (5, 138, 225, 221), # (90) {total: 674} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d24)(ph2)(♗⬃⓪)
    (5, 138, 233, 219), # (90) {total: 680} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d25)(ph0)(♝⬃⓪)
    (5, 138, 202, 187, 95), # (90) {total: 712} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d25)(ph1)(♝⬃①)
    (5, 138, 233, 221), # (90) {total: 682} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d26)(ph2)(♗⬃⓪)
    (5, 138, 241, 219), # (90) {total: 688} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d27)(ph0)(♝⬃⓪)
    (5, 138, 210, 187, 95), # (90) {total: 720} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d27)(ph1)(♝⬃①)
    (5, 138, 241, 221), # (90) {total: 690} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d28)(ph2)(♗⬃⓪)
    (5, 138, 249, 219), # (90) {total: 696} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d29)(ph0)(♝⬃⓪)
    (5, 138, 218, 187, 95), # (90) {total: 728} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d29)(ph1)(♝⬃①)
    (5, 138, 145, 219), # (90) {total: 592} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d3)(ph0)(♝⬃⓪)
    (5, 138, 249, 221), # (90) {total: 698} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d30)(ph2)(♗⬃⓪)
    (5, 138, 226, 187, 95), # (90) {total: 736} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d31)(ph1)(♝⬃①)
    (5, 138, 234, 187, 95), # (90) {total: 744} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d33)(ph1)(♝⬃①)
    (5, 138, 242, 187, 95), # (90) {total: 752} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d35)(ph1)(♝⬃①)
    (5, 138, 250, 187, 95), # (90) {total: 760} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d37)(ph1)(♝⬃①)
    (5, 138, 145, 221), # (90) {total: 594} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d4)(ph2)(♗⬃⓪)
    (5, 138, 153, 219), # (90) {total: 600} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d5)(ph0)(♝⬃⓪)
    (5, 138, 122, 187, 95), # (90) {total: 632} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d5)(ph1)(♝⬃①)
    (5, 138, 153, 221), # (90) {total: 602} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d6)(ph2)(♗⬃⓪)
    (5, 138, 161, 219), # (90) {total: 608} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d7)(ph0)(♝⬃⓪)
    (5, 138, 130, 187, 95), # (90) {total: 640} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d7)(ph1)(♝⬃①)
    (5, 138, 161, 221), # (90) {total: 610} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d8)(ph2)(♗⬃⓪)
    (5, 138, 169, 219), # (90) {total: 616} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d9)(ph0)(♝⬃⓪)
    (5, 138, 138, 187, 95), # (90) {total: 648} {consumed: 5} glider(d-1)(ph1)(♝⬃①),(d9)(ph1)(♝⬃①)
    (3, 197, 100, 154, 120), # (90) {total: 661} {consumed: 5} glider(d-1)(ph3)(♝⬃①),(d16)(ph0)(♗⬃⓪)
    (3, 196, 152, 107, 91), # (90) {total: 636} {consumed: 5} glider(d-10)(ph0)(♗⬃⓪),(d-3)(ph0)(♝⬃⓪)
    (3, 196, 152, 108), # (90) {total: 546} {consumed: 5} glider(d-10)(ph0)(♗⬃⓪),(d-3)(ph1)(♝⬃①)
    (1, 96, 92, 99, 101), # (90) {total: 478} {consumed: 5} glider(d-11)(ph3)(♝⬃①),(d-6)(ph2)(♗⬃⓪)
    (3, 91, 167, 111, 105), # (90) {total: 564} {consumed: 5} glider(d-12)(ph2)(♗⬃⓪),(d-22)(ph2)(♗⬃⓪)
    (3, 96, 92, 160, 94), # (90) {total: 532} {consumed: 5} glider(d-15)(ph3)(♝⬃①),(d-6)(ph3)(♗⬃①)
    (3, 96, 92, 162, 103), # (90) {total: 543} {consumed: 4} glider(d-15)(ph3)(♝⬃①),(d4)(ph1)(♗⬃①)
    (3, 165, 101, 206, 96), # (90) {total: 658} {consumed: 5} glider(d-16)(ph1)(♗⬃①),(d8)(ph0)(♗⬃⓪)
    (3, 96, 143, 121, 90), # (90) {total: 540} {consumed: 5} glider(d-16)(ph2)(♗⬃⓪),(d1)(ph1)(♝⬃①)
    (3, 105, 217, 182), # (90) {total: 594} {consumed: 5} glider(d-2)(ph0)(♗⬃⓪),(d12)(ph0)(♗⬃⓪)
    (7, 196, 213, 103), # (90) {total: 602} {consumed: 5} glider(d-2)(ph0)(♗⬃⓪),(d15)(ph2)(♝⬃⓪)
    (1, 91, 111, 198, 132), # (95) {total: 627} {consumed: 5} glider(d-6)(ph0)(♗⬃⓪),(d0)(ph0)(♗⬃⓪)
    (3, 198, 97, 115, 106), # (90) {total: 606} {consumed: 5} glider(d10)(ph0)(♗⬃⓪),(d13)(ph0)(♝⬃⓪)
    (3, 198, 97, 129, 172), # (90) {total: 686} {consumed: 5} glider(d10)(ph0)(♗⬃⓪),(d21)(ph3)(♝⬃①)
    (3, 198, 100, 167, 95), # (90) {total: 650} {consumed: 5} glider(d10)(ph0)(♗⬃⓪),(d9)(ph1)(♝⬃①)
    (7, 188, 215, 108, 171), # (90) {total: 772} {consumed: 5} glider(d11)(ph2)(♝⬃⓪),(d40)(ph0)(♗⬃⓪)
    (5, 144, 172, 92, 163), # (109) {total: 680} {consumed: 5} glider(d13)(ph2)(♝⬃⓪),(d19)(ph1)(♝⬃①)
    (7, 144, 94, 138, 101), # (90) {total: 567} {consumed: 5} glider(d13)(ph3)(♝⬃①),(d9)(ph2)(♝⬃⓪)
    (7, 196, 130, 93, 158), # (90) {total: 667} {consumed: 5} glider(d15)(ph3)(♝⬃①),(d28)(ph3)(♗⬃①)
    (5, 144, 172, 94, 103), # (93) {total: 606} {consumed: 4} glider(d16)(ph1)(♗⬃①),(d19)(ph1)(♝⬃①)
    (7, 132, 114, 168, 168), # (90) {total: 672} {consumed: 5} glider(d16)(ph2)(♗⬃⓪),(d21)(ph3)(♝⬃①)
    (7, 156, 198, 141, 119), # (90) {total: 704} {consumed: 5} glider(d16)(ph3)(♗⬃①),(d45)(ph1)(♝⬃①)
    (3, 104, 129, 164, 210), # (90) {total: 697} {consumed: 5} glider(d20)(ph3)(♗⬃①),(d31)(ph3)(♝⬃①)
    (3, 208, 150, 101, 90), # (90) {total: 639} {consumed: 5} glider(d21)(ph0)(♝⬃⓪),(d23)(ph0)(♝⬃⓪)
    (3, 93, 227, 196, 91), # (92) {total: 699} {consumed: 5} glider(d21)(ph0)(♝⬃⓪),(d32)(ph3)(♗⬃①)
    (7, 132, 114, 162, 105), # (90) {total: 603} {consumed: 5} glider(d21)(ph2)(♝⬃⓪),(d21)(ph3)(♝⬃①)
    (1, 93, 91, 168, 250), # (99) {total: 701} {consumed: 5} glider(d22)(ph3)(♗⬃①),(d37)(ph0)(♝⬃⓪)
    (7, 250, 96, 92, 99), # (99) {total: 636} {consumed: 5} glider(d23)(ph3)(♝⬃①),(d28)(ph2)(♗⬃⓪)
    (7, 150, 197, 115, 148), # (90) {total: 700} {consumed: 5} glider(d24)(ph3)(♗⬃①),(d33)(ph2)(♝⬃⓪)
    (1, 93, 99, 168, 250), # (99) {total: 709} {consumed: 5} glider(d24)(ph3)(♗⬃①),(d39)(ph0)(♝⬃⓪)
    (1, 93, 107, 168, 250), # (99) {total: 717} {consumed: 5} glider(d26)(ph3)(♗⬃①),(d41)(ph0)(♝⬃⓪)
    (1, 93, 115, 168, 250), # (99) {total: 725} {consumed: 5} glider(d28)(ph3)(♗⬃①),(d43)(ph0)(♝⬃⓪)
    (1, 93, 123, 168, 250), # (99) {total: 733} {consumed: 5} glider(d30)(ph3)(♗⬃①),(d45)(ph0)(♝⬃⓪)
    (1, 93, 131, 168, 250), # (99) {total: 741} {consumed: 5} glider(d32)(ph3)(♗⬃①),(d47)(ph0)(♝⬃⓪)
    (1, 93, 139, 168, 250), # (99) {total: 749} {consumed: 5} glider(d34)(ph3)(♗⬃①),(d49)(ph0)(♝⬃⓪)
    (1, 93, 147, 168, 250), # (99) {total: 757} {consumed: 5} glider(d36)(ph3)(♗⬃①),(d51)(ph0)(♝⬃⓪)
    (1, 93, 155, 168, 250), # (99) {total: 765} {consumed: 5} glider(d38)(ph3)(♗⬃①),(d53)(ph0)(♝⬃⓪)
    (1, 93, 163, 168, 250), # (99) {total: 773} {consumed: 5} glider(d40)(ph3)(♗⬃①),(d55)(ph0)(♝⬃⓪)
    (1, 93, 171, 168, 250), # (99) {total: 781} {consumed: 5} glider(d42)(ph3)(♗⬃①),(d57)(ph0)(♝⬃⓪)
    (1, 93, 179, 168, 250), # (99) {total: 789} {consumed: 5} glider(d44)(ph3)(♗⬃①),(d59)(ph0)(♝⬃⓪)
    (1, 93, 187, 168, 250), # (99) {total: 797} {consumed: 5} glider(d46)(ph3)(♗⬃①),(d61)(ph0)(♝⬃⓪)
    (1, 93, 195, 168, 250), # (99) {total: 805} {consumed: 5} glider(d48)(ph3)(♗⬃①),(d63)(ph0)(♝⬃⓪)
    (1, 93, 203, 168, 250), # (99) {total: 813} {consumed: 5} glider(d50)(ph3)(♗⬃①),(d65)(ph0)(♝⬃⓪)
    (1, 93, 211, 168, 250), # (99) {total: 821} {consumed: 5} glider(d52)(ph3)(♗⬃①),(d67)(ph0)(♝⬃⓪)
    (1, 93, 219, 168, 250), # (99) {total: 829} {consumed: 5} glider(d54)(ph3)(♗⬃①),(d69)(ph0)(♝⬃⓪)
    (1, 93, 227, 168, 250), # (99) {total: 837} {consumed: 5} glider(d56)(ph3)(♗⬃①),(d71)(ph0)(♝⬃⓪)
    (1, 93, 235, 168, 250), # (99) {total: 845} {consumed: 5} glider(d58)(ph3)(♗⬃①),(d73)(ph0)(♝⬃⓪)
    (1, 93, 243, 168, 250), # (99) {total: 853} {consumed: 5} glider(d60)(ph3)(♗⬃①),(d75)(ph0)(♝⬃⓪)
    (1, 93, 251, 168, 250), # (99) {total: 861} {consumed: 5} glider(d62)(ph3)(♗⬃①),(d77)(ph0)(♝⬃⓪)
]

canonical_se = mk_glider(0, 0)("rot180").centre()
canonical_nw = mk_glider(0, 0).centre()
canonical_ne = mk_glider(0, 0)("rot270").centre()
canonical_sw = mk_glider(0, 0)("rot90").centre()

MAX_POPULATION = float('inf')

def spaceship_info(c):
    # spaceship
    code = c.apgcode
    name = code

    x, y, w, h = c.getrect()
    x4, y4, _, _ = c[4].getrect()

    if x4 - x == 0 or y4 - y == 0:
        return f"xwss!"

    # glider phase/color info
    match (x4 - x, y4 - y):
        case (1, 1):
            # same direction as gun
            canonical = canonical_se
            direction = "⬂"
        case (1, -1):
            # gun side 90 degree
            canonical = canonical_ne
            direction = "⬀"
        case (-1, 1):
            # recipe side 90 degree
            canonical = canonical_sw
            direction = "⬃"
        case (-1, -1):
            # same direction as recipe
            canonical = canonical_nw
            direction = "⬁"

    phase = 5
    if c.centre() == canonical:
        phase = 0
        phase_mod2 = "⓪"
    elif c[1].centre() == canonical:
        phase = 1
        phase_mod2 = "①"
    elif c[2].centre() == canonical:
        phase = 2
        phase_mod2 = "⓪"
    elif c[3].centre() == canonical:
        phase = 3
        phase_mod2 = "①"

    lx, ly, lw, lh = c[phase].getrect()
    lane = lx - ly
    depth = lx + ly + lw + lh

    match (x4 - x, y4 - y):
        case (1, 1):
            location = f"l{lane}"
            color = "♗♝"[lane % 2]
        case (1, -1):
            location = f"d{depth}"
            color = "♗♝"[depth % 2]
        case (-1, 1):
            location = f"d{depth}"
            color = "♗♝"[depth % 2]
        case (-1, -1):
            location = f"l{lane}"
            color = "♗♝"[lane % 2]

    return f"{name}({location})(ph{phase})({color}{direction}{phase_mod2})"



def process_concurrent(args):
    target_rle, sx, sy, path = args
    p = lt.pattern(target_rle)(sx, sy)
    (x, y, w, h) = p.getrect() or (0, 0, 0, 0)

    is_p2 = p != p[1]

    min_lane = x - y - h
    max_lane = x + w - y
    max_depth = x + w + y + h

    parities = (0, 1) if is_p2 else (0,)

    results = {}
    for lane in range(min_lane - 5, max_lane + 7):
        for parity in parities:
            tp = p + mk_glider(lane, max_depth * 4 + 12 + parity)
            res = tp[max_depth * 4 + 1024]
            if res.population > MAX_POPULATION:
                continue
            if res[2] == res:
                # stable
                rx, ry, rw, rh = res.getrect() or (0, 0, 0, 0)
                results[(lane, parity)] = (rx, ry, glide_reflect_digest(res), res.rle_string(), None)
            else:
                should_skip = False
                n_escaping = 0
                escaping = None
                for c in pattern_components(res):

                    if c[1] != c[5] and c[1].centre() == c[5].centre():
                        # spaceship
                        x1, y1, _, _ = c[1].getrect()
                        x2, y2, _, _ = c[5].getrect()
                        dx = x2 - x1
                        dy = y2 - y1

                        n_escaping += 1
                        if n_escaping > 1:
                            should_skip = True
                            break

                        if dx == dy:
                            # 0 or 180 degree glider, not interesting
                            should_skip = True
                            break

                        res -= c

                        escaping = spaceship_info(c[1])
                    elif c[2] != c:
                        # not settled
                        should_skip = True
                        break


                if should_skip:
                    continue

                rx, ry, rw, rh = res.getrect() or (0, 0, 0, 0)
                results[(lane, parity)] = (rx, ry, glide_reflect_digest(res), res.rle_string(), escaping)
    
    return target_rle, path, results

def path_pattern(path):
    start_rle = path[0]
    original_target = lt.pattern(start_rle)
    res = original_target + lt.pattern()
    for i, (lane, parity, _) in enumerate(path[1:]):
        res += mk_glider(lane, 100 + i * 512 + parity)

    return res

def starting_rle_info(start_rle):
    start = lt.pattern(start_rle)
    x, y, _, _ = start.getrect() or (0, 0, 0, 0)
    digest = glide_reflect_digest(start)
    rle = start.rle_string()
    escaping = None
    return (x, y, digest, rle, escaping) 

if __name__ == '__main__':
    starting_items = {
        'b': 'nothing',
        'oo$oo': 'block',
        'ooo': 'blink',
        '6bo$5bobo$5bobo$6bo2$b2o7b2o$o2bo5bo2bo$b2o7b2o2$6bo$5bobo$5bobo$6bo!': 'hf',
        'bo$obo$obo$bo!': 'beehive1',
        'b2o$o2bo$b2o!': 'beehive2',
        'bo$obo$o2bo$b2o!': 'loaf1',
        'b2o$o2bo$obo$bo!': 'loaf2',
        'b2o$o2bo$bobo$2bo!': 'loaf3',
        '2bo$bobo$o2bo$b2o!': 'loaf4',
        'b2o$obo$bo!': 'boat1',
        'bo$obo$b2o!': 'boat2',
        'bo$obo$2o!': 'boat3',
        '2o$obo$bo!': 'boat4',
        'b2o$o2bo$o2bo$b2o!': 'pond',
        'bo$obo$bo!': 'tub',
        'b2o$obo$2o!': 'ship1',
        '2o$obo$b2o!': 'ship2',
        '2$2ob2o$2ob2o!': 'biblock1',
        '2b2o$2b2o2$2b2o$2b2o!': 'biblock2',
        '$3b3o2$bo5bo$bo5bo$bo5bo2$3b3o!': 'tl'
    }

    to_process = []
    final_results = {}

    names = {}

    original_digests = set()
    for start_rle, name in starting_items.items():
        info = starting_rle_info(start_rle)
        x, y, (odigest1, odigest2), rle, escaping = info
        to_process.append((rle, 0, 0, (rle,)))
        original_digests.add(odigest2)
        names[rle] = name
        names[lt.pattern(start_rle)[1].rle_string()] = name
        final_results[odigest2] = info
        final_results[rle] = info 

    print(names)

    found_recipes = {}
    with Pool(processes=os.cpu_count() - 1) as pool:
        for round in range(0, 6):
            new_to_process = []
            speedo = Speedometer()
            for target_rle, path, results in pool.imap_unordered(process_concurrent, to_process, chunksize=128):
                if speedo.tick(1):
                    speed = speedo.get_current_speed_and_reset()

                    print(f'speed:{speed} avg:{speedo.overall_speed()} done:{speedo.n_finished} round:{len(to_process)} next:{len(new_to_process)}', file=sys.stderr)
                for glider, res in results.items():
                    x, y, (digest1, digest2), rle, escaping = res
                    new_path = path + (glider + (escaping,),)
                    signature = (new_path[0], rle, x, y)
                    if signature not in found_recipes:
                        found_recipes[signature] = (new_path, x, y)
                        if digest2 not in final_results:
                            new_to_process.append((rle, x, y, new_path))
                            final_results[digest2] = (new_path, x, y)
                            final_results[rle] = (new_path, x, y)
                    if digest2 in original_digests:
                        if any(p[2] for p in new_path[1:]):
                            print(f'{names[new_path[0]]} -> glider -> {names[rle]}', new_path, x, y)
                            print(path_pattern(new_path).rle_string())
                        else:
                            print(f'{names[new_path[0]]} -> {names[rle]}', new_path, x, y)
                            print(path_pattern(new_path).rle_string())

            to_process = new_to_process
            print(f'{round=} {len(to_process)=}', file=sys.stderr)