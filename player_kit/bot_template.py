"""Copy this to bot.py. Only this single file is submitted."""
import math


def reset(config, seed):
    global tolerance
    tolerance = config['turn'] * config['stride'] / config['hz'] / 2


def decide(observation):
    me, other = observation['me'], observation['enemy']
    if not other['alive']:
        return {'move': -1, 'turn': 0, 'shoot': False}
    angle = math.atan2(other['y']-me['y'], other['x']-me['x'])
    err = (angle-me['angle']+math.pi) % math.tau-math.pi
    return {
        'move': int(abs(err) < .6),
        'turn': int(err > tolerance) - int(err < -tolerance),
        'shoot': abs(err) < .16 and not me['cooldown'] and me['slots'] > 0
    }
