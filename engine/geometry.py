"""Swept intersections adapted from leqra (MIT, see licenses/leqra-MIT.txt)."""
from math import inf, sqrt

EPS = 1e-9


def wall_hit(walls, x, y, dx, dy, radius):
    """First impact with expanded slabs along a displacement, merging corner ties."""
    best, rx, ry = 2., False, False
    l, r = (x, x+dx) if dx >= 0 else (x+dx, x)
    t, b = (y, y+dy) if dy >= 0 else (y+dy, y)
    for x0, y0, x1, y1 in walls:
        if r < x0-radius or l > x1+radius or b < y0-radius or t > y1+radius:
            continue
        if abs(dx) < 1e-12:
            if not x0-radius < x < x1+radius:
                continue
            tx, ux = -inf, inf
        else:
            tx, ux = (x0-radius-x)/dx, (x1+radius-x)/dx
            if tx > ux:
                tx, ux = ux, tx
        if abs(dy) < 1e-12:
            if not y0-radius < y < y1+radius:
                continue
            ty, uy = -inf, inf
        else:
            ty, uy = (y0-radius-y)/dy, (y1+radius-y)/dy
            if ty > uy:
                ty, uy = uy, ty
        entry = max(tx, ty)
        if entry > min(ux, uy) + EPS or entry < -EPS or entry > 1+EPS or entry > best+EPS:
            continue
        if entry < best-EPS:
            rx = ry = False
        best = min(best, max(0., entry))
        rx |= tx >= ty-EPS
        ry |= ty >= tx-EPS
    return min(1., best), rx, ry


def circle_hit(x, y, dx, dy, tx, ty, radius):
    """First contact fraction for a swept segment. Return 2 for a miss."""
    ox, oy = x-tx, y-ty
    c = ox*ox+oy*oy-radius*radius
    if c <= 0:
        return 0.
    a = dx*dx+dy*dy
    b = ox*dx+oy*dy
    det = b*b-a*c
    if b >= 0 or a < 1e-18 or det < 0:
        return 2.
    hit = (-b-sqrt(det))/a
    return hit if 0 <= hit <= 1 else 2.


class SpatialIndex:
    """Precompute nearby wall candidates for one physics tick."""
    def __init__(self, board):
        self.walls = board['walls']
        self.grid = {}
        for y in range(board['height']):
            for x in range(board['width']):
                self.grid[x, y] = [w for w in self.walls if w[0] <= x+1.5 and
                                   w[2] >= x-.5 and w[1] <= y+1.5 and w[3] >= y-.5]

    def sweep(self, x, y, dx, dy, r):
        walls = self.grid.get((int(x), int(y)), self.walls) if abs(dx)+r < .5 and abs(dy)+r < .5 else self.walls
        return wall_hit(walls, x, y, dx, dy, r)
