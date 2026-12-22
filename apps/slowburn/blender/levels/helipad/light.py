"""Midnight blue, one cold blade of floodlight, a red word in the clouds. And, now and then, the sky."""
from .base import L


def build():
    L.group(0, '#c4d4ff', 'strobe', speed=0.55, min=0.0, max=1.0)   # lightning
    L.group(1, 'red', 'pulse', speed=0.42, min=0.06, max=1.0)       # aviation beacons
    L.group(2, '#a8f0ff', 'beat', speed=1.0, min=0.55, max=1.0)     # pad edge, ramp, guide lamps
    L.sky('#24366e', 0.34, horizon='#4a4a86')
    L.fog('#18213f', density=0.0105, base=0.0, falloff=0.045)
    L.weather(rain=1.0, wind=(1.5, 0.7))
    # lightning: far off to the east and high, small enough for hard shadows, bright enough to turn the deck white
    L.spot_light((58, 2, 41), (-1, 15, 1), '#c4d4ff', light=13500, angle=58, group=0, size=1.5, glow=False, reach=95)
