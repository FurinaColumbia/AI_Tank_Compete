"""Shared public parameters. All times used by the simulation are integer ticks."""
from math import pi

HZ, STRIDE = 60, 3
LIMIT, GRACE = 60 * HZ, 2 * HZ
SIZES = ((7, 6), (8, 6), (6, 7), (5, 10), (12, 4),
         (10, 8), (10, 8), (11, 8), (12, 9), (14, 10))
RADIUS, SHOT_R, HALF_WALL = .205, .035, .055
FORWARD, REVERSE, TURN = 1.65, 1.15, pi
SPEED, LIFE, COOLDOWN, CAP = 4.35, 8 * HZ, 24, 5
POWER_TIME, PICKUP_R = 6 * HZ, .15
POWERS = ('burst', 'rapid', 'fan', 'seek', 'beam', 'boost', 'shield')
FAMILIES = ('open', 'mixed', 'maze', 'lanes')
IDLE = (0, 0, False)


def family(index):
    return ('open', 'open', 'mixed', 'mixed', 'mixed',
            'maze', 'maze', 'maze', 'lanes', 'lanes')[index % 10]


def config():
    return dict(hz=HZ, stride=STRIDE, limit=LIMIT, grace=GRACE, radius=RADIUS,
                shot_radius=SHOT_R, forward=FORWARD, reverse=REVERSE, turn=TURN,
                speed=SPEED, life=LIFE, cooldown=COOLDOWN, cap=CAP,
                power_time=POWER_TIME, pickup_radius=PICKUP_R, powers=list(POWERS))
