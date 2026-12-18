"""Wire and action trace format shared by practice and competition."""
from engine.rules import IDLE


class BotFault(Exception):
    pass


def validate(value):
    if not isinstance(value, dict) or set(value) != {'move', 'turn', 'shoot'}:
        raise BotFault('illegal')
    m, t, fire = value['move'], value['turn'], value['shoot']
    if any(type(v) is not int or v not in (-1, 0, 1) for v in (m, t)) or type(fire) is not bool:
        raise BotFault('illegal')
    return m, t, fire


def encode(action):
    m, t, f = action
    return ((m+1)*3 + t+1)*2 + int(f)


def decode(n):
    if not 0 <= n < 18:
        raise ValueError('Invalid trace')
    return n//6-1, (n//2)%3-1, bool(n%2)
