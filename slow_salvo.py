from lifetree import lt
from gliders import mk_glider
from components import pattern_components
import os
from multiprocessing import Pool
import multiprocessing
import sys

def glide_reflect_digest(p):
    digest = p.digest()
    gr = p('swap_xy')
    gr_digest = gr.digest()
    digest1 = p[1].digest()
    gr_digest1 = gr[1].digest()
    return digest, sum({digest, gr_digest, digest1, gr_digest1})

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
                        c = c[1]
                        # spaceship
                        x1, y1, _, _ = c.getrect()
                        x2, y2, _, _ = c[4].getrect()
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

                        escaping = spaceship_info(c)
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
    x, y, _, _ = start.getrect()
    digest = glide_reflect_digest(start)
    rle = start.rle_string()
    escaping = None
    return (x, y, digest, rle, escaping) 

if __name__ == '__main__':
    starting_items = {
        'oo$oo': 'block',
        'ooo': 'blink',
        '6bo$5bobo$5bobo$6bo2$b2o7b2o$o2bo5bo2bo$b2o7b2o2$6bo$5bobo$5bobo$6bo!': 'hf'
    }

    to_process = []
    final_results = {}

    names = {}

    # block, blinker, hf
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

    with Pool(processes=os.cpu_count() - 1) as pool:
        for round in range(0, 3):
            new_to_process = []
            for target_rle, path, results in pool.imap_unordered(process_concurrent, to_process, chunksize=128):
                for glider, res in results.items():
                    x, y, (digest1, digest2), rle, escaping = res
                    new_path = path + (glider + (escaping,),)
                    # if digest2 not in final_results:
                    final_results[digest2] = results
                    final_results[target_rle] = results
                    new_to_process.append((rle, x, y, new_path))

                    if digest2 in original_digests:
                        if any(p[2] for p in new_path[1:]):
                            print(f'{names[new_path[0]]} -> glider -> {names[rle]}', new_path, x, y)
                            print(path_pattern(new_path).rle_string())

            to_process = new_to_process
            print(f'{round=} {len(to_process)=}', file=sys.stderr)