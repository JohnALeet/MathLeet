#!/usr/bin/env python3
"""Replay ava_session.py --second without opening photos. Export: seconds from the
first frame, then x y reach palm per retained tip (the live log omits palm).
Frame times and note comparisons use camera uptime; only cue times use clock.txt.
"""
import argparse
import json
from dataclasses import dataclass, replace
from itertools import combinations, product
from math import hypot, isfinite
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    reach: float = .95
    lift: float = .03
    soft_lift: float = .013
    bob_step: float = .015
    clear_close: float = .018
    soft_close: float = .007
    clear_rest: float = .085
    soft_rest: float = .3
    short_slide: float = .026

    # Shared timing and framing (seconds and fractions of the picture).
    cooldown: float = 2
    tip_gap: float = .3
    frame_gap: float = .5
    hand_gap: float = .5
    hand_jump: float = .3
    edge: float = .03
    top: float = .97
    clipped: bool = True
    desk_bottom: float = .004
    paper_top: float = .5
    posture_window: float = 1.5
    reach_window: float = .8
    open_fraction: float = .4
    # A pair of bobs in place.
    bob_window: float = 1.3
    bob_frames: int = 7
    turn_room: float = .004
    bob_ratio: float = 3
    start_fraction: float = .35
    stroke_min: float = .04
    stroke_max: float = .34
    earlier_stroke: float = .4
    drift_x: float = .05
    drift_y: float = .16
    # A hand arriving, lifting and touching the page again.
    strike_frames: int = 9
    strike_window: float = .3
    soft_boundary: float = .02
    near_x: float = .04
    rest_frames: int = 3
    rest_x: float = .014
    rest_y: float = .012
    leave_x: float = .06
    leave_time: float = .2
    landing_room: float = .1
    lift_x: float = .08
    soft_x: float = .025
    lift_time: float = 1
    soft_time: float = .5
    min_lift_time: float = .03
    lift_speed: float = .09
    uneven_lift: float = .025
    first_touch: float = 1
    soft_first_touch: float = .6
    approach_window: float = .4
    approach: float = .035
    new_touch: float = .04
    # A light drag: two rests, a straight slide, and a small bob before it.
    trail_window: float = 5
    light_time: float = .8
    stop_window: float = .17
    start_window: float = .14
    rest_room: float = .01
    light_width: float = .032
    same_place: float = .02
    light_slope: float = .35
    light_slide_time: float = 3
    light_bend: float = .12
    before_slide: float = 1.6
    landing_window: float = .35
    landing_height: float = .035
    small_bob: float = .003
    # Decide whether a double tap stayed put or slid away.
    clear_turn: float = .02
    small_turn: float = .008
    stop_time: float = .4
    still_room: float = .009
    still_fraction: float = .5
    slide_margin: float = .002
    slide: float = .045
    clear_hold: float = 1.1
    small_hold: float = .7
    clear_timeout: float = 1.6
    small_timeout: float = 1.3
    speed_window: float = .12
    pull_speed: float = .9
    slide_timeout: float = 8
    slide_time: float = .5
    slide_frames: int = 5
    stop_room: float = .022
    flat_ratio: float = 2.5
    slide_tip_room: float = .02
    vertical_height: float = .015
    vertical_time: float = .55
    diagonal: float = .45
    bend_room: float = .04
    bend_fraction: float = .15
    # Holding an open palm (only the older posture files have this column).
    palm_top: float = .8
    palm_window: float = 2.15
    lower_time: float = .4
    palm_frames: int = 16
    palm_time: float = 2
    palm_fraction: float = .8
    palm_room: float = .05


TODAY = Settings()
CONFIDENCE = .35


def middle(values):
    return sorted(values)[len(values) // 2]


def center(samples):
    return middle([x for _, x, _ in samples]), middle([y for _, _, y in samples])


def far(a, b):
    return hypot(a[0] - b[0], a[1] - b[1])


def since(samples, t, seconds, end):
    # Use the same subtraction as Swift, including at a window boundary.
    while end and t - samples[end - 1][0] <= seconds:
        end -= 1
    return end


def resting(samples, p):
    if len(samples) < p.rest_frames: return None
    _, xs, ys = zip(*samples)
    if max(xs) - min(xs) < p.rest_room and max(ys) - min(ys) < p.rest_room:
        return middle(xs), middle(ys)


def turns(track, step, room):
    found = []
    ht, _, high = track[0]
    lt, low, going = ht, high, 0
    for t, _, y in track:
        if y > high - room: ht, high = t, max(y, high)
        if y < low + room: lt, low = t, min(y, low)
        if going >= 0 and high - y > step:
            found.append((ht, high)); going, lt, low = -1, t, y
        elif going <= 0 and y - low > step:
            found.append((lt, low)); going, ht, high = 1, t, y
    return found


class Hand:
    """TapDetector and Hands.Hand. A sample is (uptime, x, y)."""
    def __init__(self, settings, paper, trace):
        self.s, self.paper, self.trace = settings, paper, trace
        self.trail, self.track, self.places, self.reaches = [], [], [], []
        self.knuckles = []
        self.quiet, self.rested_until = 0, -1
        self.spot = self.up = None
        self.reason = ''

    def saw(self, tip, t):
        x, y, reach, palm = tip[:4]
        knuckle, knuckle_only = tip[4:] or (None, False)
        self.finger = None if knuckle_only else (x, y)
        self.edge_touch = (x, y) if knuckle_only else None
        self.knuckles = [a for a in self.knuckles if t - a[0] < 1.2]
        if knuckle:
            if self.knuckles and t - self.knuckles[-1][0] > .2: self.knuckles.clear()
            self.knuckles.append((t, *knuckle))
        self.p, self.t = (x, y), t
        self.reaches = [r for r in self.reaches if t - r[0] <= self.s.posture_window]
        self.reaches.append((t, reach, palm))
        self.reach = middle([r for time, r, _ in self.reaches if t - time <= self.s.reach_window])
        self.pointing = self.reach > self.s.reach and sum(p for _, _, p in self.reaches) < self.s.open_fraction * len(self.reaches)

    def picture(self, x, y):
        bottom = self.s.desk_bottom if self.up == 1 else self.s.edge
        if self.s.clipped and (self.up == 1 or self.knuckles): bottom = -.08
        for axis, value, low in (('x', x, self.s.edge), ('y', y, bottom)):
            if not low <= value <= self.s.top:
                self.reject(4, 'touch ' + axis, value, f'between {low} and {self.s.top}')
                return False
        return True

    def reject(self, rank, what, value, limit, progress=0):
        if self.trace: self.trace(rank, what, value, limit, progress)

    def strike(self, t, least, close, rest):
        a, p = self.trail, self.s
        if len(a) < p.strike_frames: return None
        recent = since(a, t, max(p.strike_window, rest), len(a))
        soft = least < p.soft_boundary
        for side in ((self.up,) if self.up else (1, -1)):
            b = min(range(recent, len(a)), key=lambda j: a[j][2] * side)
            bt, x, y = a[b]
            end = a[since(a, t, rest, len(a)):]
            rested = len(end) >= p.rest_frames and t - bt < max(p.strike_window, rest) and all(abs(xx - x) < p.rest_x and (yy - y) * side < min(p.rest_y, close) for _, xx, yy in end)
            rose = not soft and (a[-1][2] - y) * side > p.rest_y and abs(a[-1][1] - x) < p.leave_x and t - bt < p.leave_time
            if not (rested or rose): continue
            if soft and y < p.desk_bottom: continue   # a slight lift at the clipped edge can be jitter
            if not self.picture(x, y): continue
            def near(i): return abs(a[i][1] - x) < p.near_x and abs(a[i][2] - y) < close
            i = b
            while i >= 0 and near(i): i -= 1
            if i < 0 or bt - a[i][0] >= max(p.strike_window, rest + p.landing_room): continue
            landed, top, lift = a[i][0], i, 0
            while i >= 0 and not near(i):
                above = (a[i][2] - y) * side
                drift, drift_limit = abs(a[i][1] - x), p.soft_x if soft else p.lift_x
                age, time_limit = landed - a[i][0], p.soft_time if soft else p.lift_time
                if above <= 0:
                    self.reject(4, 'height during lift', above, '> 0'); break
                if drift > drift_limit:
                    self.reject(4, 'sideways drift during lift', drift, f'<= {drift_limit}'); break
                if age > time_limit:
                    self.reject(4, 'lift duration (s)', age, f'<= {time_limit}'); break
                lift = max(lift, above); i -= 1
            if i < 0 or not near(i): continue
            if lift <= least:
                self.reject(5, 'lift', lift, f'> {least}', lift / least); continue
            took = landed - a[i][0]
            if took <= p.min_lift_time:
                self.reject(6, 'lift duration (s)', took, f'> {p.min_lift_time}'); continue
            if not soft:
                if lift / took < p.lift_speed:
                    self.reject(7, 'lift speed', lift / took, f'>= {p.lift_speed}'); continue
                if any((a[j][2] - y) * side - (a[j + 1][2] - y) * side > p.uneven_lift and (a[j + 2][2] - y) * side - (a[j + 1][2] - y) * side > p.uneven_lift for j in range(i + 1, top - 1)): continue
            left = a[i][0]
            while i >= 0 and near(i): i -= 1
            if i < 0 or left - a[i][0] >= (p.soft_first_touch if soft else p.first_touch): continue
            came = [(yy - y) * side for tm, _, yy in a[:i + 1] if a[i][0] - tm < p.approach_window]
            if max(came) > p.approach and min(came) > 0:
                return (x, y), f'lift {lift:.4g} > {least}, approach {max(came):.4g} > {p.approach}, reach {self.reach:.4g} > {self.s.reach}'
            if max(came) <= p.approach: self.reject(8, 'approach height', max(came), f'> {p.approach}')
            else: self.reject(8, 'lowest approach', min(came), '> 0')

    def knuckle_pair(self, t):
        a = self.knuckles
        if len(a) < 2 or abs(a[-1][2] - a[-2][2]) >= .012: return False
        extrema = turns(a, .025, .004)
        if len(extrema) < 3: return False
        (u, start), (v, low), (w, high) = extrema[-3:]
        taps = [(tm, x) for tm, x, _ in a if tm >= v]
        return (start - low > .025 and high - low > .025 and abs(a[-1][2] - low) < .018 and
                .04 < v - u < .5 and .04 < w - v < .45 and .04 < t - w < .45 and
                all(b[0] - a[0] < .14 for a, b in zip(taps, taps[1:])) and
                max(x for _, x in taps) - min(x for _, x in taps) < .02)

    def light_drag(self, sample):
        a, places, p = self.trail, self.places, self.s
        t = sample[0]
        a.append(sample)
        while t - a[0][0] > p.trail_window: a.pop(0); places.pop(0)
        places.append(resting(a[since(a, t, p.start_window, len(a)):], p))
        if t <= self.quiet or t - a[0][0] <= p.light_time or not self.pointing: return None
        held = since(a, t, p.stop_window, len(a))
        stop = resting(a[held:], p)
        if not stop: return None
        for i in range(held - 1, 2, -1):
            # A cached resting window can extend past the trimmed start of the trail.
            start = places[i] if a[i][0] - a[0][0] > p.start_window else resting(a[:i + 1], p)
            if not start: continue
            dx, dy = stop[0] - start[0], stop[1] - start[1]
            if abs(dx) < p.light_width:
                if hypot(dx, dy) < p.same_place: continue
                return None
            if abs(dy) >= p.light_slope * abs(dx) or a[held][0] - a[i][0] >= p.light_slide_time: return None
            if any(abs(y - start[1] - dy * (x - start[0]) / dx) >= max(p.rest_room, p.light_bend * abs(dx)) for _, x, y in a[i:held + 1]): return None
            before = [s for s in a[:i + 1] if a[i][0] - s[0] < p.before_slide]
            if len(before) < p.strike_frames: return None
            for j in reversed(range(len(before))):
                k = since(before, before[j][0], p.landing_window, j + 1)
                if abs(before[j][2] - before[k][2]) > p.landing_height: break
            else: return None
            while j and abs(before[j - 1][2] - start[1]) < p.same_place: j -= 1
            if j + 3 >= len(before): return None
            ys = [s[2] for s in before[j:]]
            low = high = ys[0]
            direction = 0
            for y in [ys[0], *(middle(ys[k - 1:k + 2]) for k in range(1, len(ys) - 1)), ys[-1]]:
                low, high = min(low, y), max(high, y)
                turn = 1 if y - low > p.small_bob else -1 if high - y > p.small_bob else 0
                if turn:
                    if direction == -turn:
                        return 'drag', start, stop, f'slide width {abs(dx):.4g} >= {p.light_width}, rise {abs(dy):.4g} < {(p.light_slope * abs(dx)):.4g}, reach {self.reach:.4g} > {self.s.reach}'
                    low = high = y; direction = turn
            return None

    def add(self, tip, t):
        p = self.s
        sample = (t, *tip) if tip is not None else None
        if sample:
            drag = self.light_drag(sample)
            if drag and self.paper(*drag[1]):
                self.spot, self.track, self.trail, self.places, self.quiet = None, [], [], [], t + p.cooldown
                return drag
        elif self.trail and t - self.trail[-1][0] > p.tip_gap: self.trail, self.places = [], []
        if not self.spot and t > self.quiet and self.edge_touch and self.t == t and self.picture(*self.edge_touch):
            if self.knuckle_pair(t) and self.paper(*self.edge_touch):
                self.trail, self.places, self.track, self.knuckles, self.quiet = [], [], [], [], t + p.cooldown
                return 'tap', self.edge_touch, None, 'two knuckle dips with the fingertip out of frame'
        if sample and self.pointing and (self.spot or t > self.quiet):
            strike = self.strike(t, self.s.lift, self.s.clear_close, self.s.clear_rest) or self.strike(t, self.s.soft_lift, self.s.soft_close, self.s.soft_rest)
            if strike and (not self.spot or (far(self.spot, strike[0]) > p.new_touch and self.paper(*strike[0]))):
                self.spot, self.reason = strike
                self.track, self.tapped, self.height, self.sliding, self.certain = [(t, *self.spot)], t, .03, False, True
                if not self.paper(*self.spot):
                    self.reject(10, 'touch y', self.spot[1], f'between {p.desk_bottom} and {p.paper_top} on facing Desk View')
                    self.spot, self.quiet = None, t + p.tip_gap
                else: self.reject(9, 'hold so far (s)', 0, f'> {p.clear_hold} or move away')
                return None
        if self.spot: return self.follow(sample, t)
        if not sample:
            if self.track and t - self.track[-1][0] > p.tip_gap: self.track = []
            return None
        self.track = [s for s in self.track if t - s[0] <= p.bob_window] + [sample]
        if t <= self.quiet and self.rested_until != self.quiet: return self.reject(2, 'cooldown remaining (s)', self.quiet - t, '< 0')
        if not self.pointing: return self.reject(2, 'median reach', self.reach, f'> {self.s.reach}', self.reach)
        if len(self.track) < p.bob_frames: return self.reject(3, 'frames', len(self.track), f'>= {p.bob_frames}')
        all_turns = turns(self.track, p.bob_step, p.turn_room)
        if len(all_turns) < 3: return self.reject(4, 'vertical turns', len(all_turns), '>= 3', len(all_turns))
        (a, first), (b, dip), (c, second) = all_turns[-3:]
        side = 1 if second > dip else -1
        rise, tall = sorted(((first - dip) * side, (second - dip) * side))
        if rise <= self.s.bob_step: return self.reject(5, 'bob height', rise, f'> {self.s.bob_step}')
        if tall >= p.bob_ratio * rise: return self.reject(5, 'larger bob', tall, f'< {p.bob_ratio * rise:.4g}')
        start = next((s for s in reversed(self.track) if s[0] < a and (s[2] - dip) * side < p.start_fraction * rise), None)
        if start is None:
            prior = [(s[2] - dip) * side for s in self.track if s[0] < a]
            if prior: return self.reject(5, 'starting height', min(prior), f'< {p.start_fraction * rise:.4g}')
            return self.reject(5, 'frames before first turn', 0, '>= 1')
        for interval in (a - start[0], b - a, c - b):
            if not p.stroke_min < interval < p.stroke_max: return self.reject(6, 'stroke duration (s)', interval, f'between {p.stroke_min} and {p.stroke_max}')
        if len(all_turns) >= 5:
            when, y = all_turns[-5]
            if start[0] - when < p.earlier_stroke and abs(y - dip) < p.bob_ratio * tall: return self.reject(7, 'time since similar stroke (s)', start[0] - when, f'>= {p.earlier_stroke}')
        taps = [s for s in self.track if s[0] >= start[0]]
        _, xs, ys = zip(*taps)
        for coords, limit, axis in ((xs, p.drift_x, 'x'), (ys, p.drift_y, 'y')):
            span = max(coords) - min(coords)
            if span >= limit: return self.reject(8, axis + ' drift', span, f'< {limit}')
        place = center(taps)
        if not self.picture(*place): return None
        if not self.paper(*place): return self.reject(10, 'touch y', place[1], f'between {p.desk_bottom} and {p.paper_top} on facing Desk View')
        self.spot, self.height, self.track, self.tapped, self.sliding, self.certain = place, rise, [sample], t, False, False
        self.reject(9, 'hold so far (s)', 0, f'> {p.small_hold} or move away')
        self.reason = f'bob height {rise:.4g} > {self.s.bob_step}, sideways drift {max(xs) - min(xs):.4g} < {p.drift_x}, reach {self.reach:.4g} > {self.s.reach}'

    def follow(self, sample, t):
        start, certain, p = self.spot, self.certain, self.s
        def end(kind, finish, stop=None):
            self.spot, self.track = None, []
            if kind:
                self.quiet = t + p.cooldown
                return kind, start, stop, self.reason + '; ' + finish
        doubt = 'tap' if certain else None
        if not sample:
            gap = t - self.track[-1][0]
            if gap > p.tip_gap: return end('tap', f'hand gone for {gap:.3f}s > {p.tip_gap}s')
            return self.reject(9, 'time without a fingertip (s)', gap, f'> {p.tip_gap}')
        tip = sample[1:]
        self.track.append(sample)
        n = len(turns(self.track, p.clear_turn if certain else p.small_turn, p.turn_room))
        if n >= (4 if self.sliding else 3):
            if not certain: self.reject(11, 'turns after tap', n, f'< {4 if self.sliding else 3}')
            return end(doubt, f'{n} turns after two touches')
        rest = [s for s in self.track if t - s[0] <= p.stop_time]
        _, xs, ys = zip(*rest)
        span = max(max(xs) - min(xs), max(ys) - min(ys))
        still = span < max(p.still_room, p.still_fraction * self.height)
        age = t - self.tapped
        if not self.sliding:
            if far(tip, start) > (p.short_slide - p.slide_margin if certain else p.slide): self.sliding = True
            elif age > (p.clear_hold if certain else p.small_hold) and still:
                self.rested_until = t + p.cooldown
                return end('tap', f'held for {age:.3f}s > {p.clear_hold if certain else p.small_hold}s')
            elif age > (p.clear_timeout if certain else p.small_timeout):
                self.reject(11, 'motion after tap', span, f'< {max(p.still_room, p.still_fraction * self.height):.4g}'); return end(doubt, f'waited {age:.3f}s')
            elif not still: return self.reject(9, 'motion after tap', span, f'< {max(p.still_room, p.still_fraction * self.height):.4g}')
            else: return self.reject(9, 'hold so far (s)', age, f'> {p.clear_hold if certain else p.small_hold}', age)
        before = next((s for s in reversed(self.track) if t - s[0] >= p.speed_window), None)
        if before:
            speed = far(tip, before[1:]) / (t - before[0])
            if speed > p.pull_speed: return end('tap', f'pull-away speed {speed:.4g} > {p.pull_speed}')
        if age > p.slide_timeout:
            self.reject(11, 'slide duration (s)', age, f'<= {p.slide_timeout}'); return end(doubt, f'waited {age:.3f}s')
        if age <= p.slide_time: return self.reject(9, 'slide time so far (s)', age, f'> {p.slide_time}')
        if len(rest) < p.slide_frames: return self.reject(9, 'frames at end of slide', len(rest), f'>= {p.slide_frames}')
        if span >= p.stop_room: return self.reject(9, 'motion at end of slide', span, f'< {p.stop_room}')
        stop = center(rest)
        length = far(stop, start)
        dx, dy = abs(stop[0] - start[0]), abs(stop[1] - start[1])
        if length <= (p.short_slide if certain and dx > p.flat_ratio * dy else p.slide):
            if not still and not certain: self.reject(11, 'motion after tap', span, f'< {max(p.still_room, p.still_fraction * self.height):.4g}')
            return end('tap' if still or certain else None, f'slide too short ({length:.4g})')
        going = [s[0] for s in self.track if far(s[1:], start) > p.slide_tip_room and far(s[1:], stop) > p.slide_tip_room]
        took = going[-1] - going[0] if going else 0
        if dy > dx and (self.height < p.vertical_height or took < p.vertical_time):
            if took < p.vertical_time: self.reject(11, 'vertical slide time (s)', took, f'>= {p.vertical_time}')
            else: self.reject(11, 'vertical slide tap height', self.height, f'>= {p.vertical_height}')
            return end(doubt, f'vertical slide took {took:.3f}s, tap height {self.height:.4g}')
        if certain and min(dx, dy) > p.diagonal * max(dx, dy): return end('tap', f'diagonal slide ({dx:.4g} across, {dy:.4g} up or down)')
        bend = max(abs((stop[0] - start[0]) * (y - start[1]) - (stop[1] - start[1]) * (x - start[0])) / length for _, x, y in self.track)
        limit = max(p.bend_room, p.bend_fraction * length)
        if bend < limit: return end('drag', f'slide length {length:.4g}, bend {bend:.4g} < {limit:.4g}', stop)
        return end('tap', f'slide bend {bend:.4g} >= {limit:.4g}')


def replay(frames, settings=TODAY, live=False, trace=None, up=1, palms=None):
    hands, found, raised = [], [], []
    quiet, previous, lowered = 0, None, True
    if palms is None: palms = not live

    def visible(point):
        if point and settings.clipped and -.08 <= point[1] < settings.desk_bottom:
            return point[0], settings.desk_bottom
        return point

    def paper(x, y):
        y = visible((x, y))[1]
        return settings.desk_bottom <= y <= settings.paper_top if live else y < settings.paper_top
    # A separate log means a new camera process. A photo gap clears hands only.
    for t, tips in frames:
        if live and previous is not None and t - previous > settings.frame_gap:
            if trace: trace.gaps.append((previous, t))
            hands = []
        previous = t
        left, waiting, pairs = list(tips), list(hands), {}
        while left and waiting:
            dist, i, j = min((far(h.p, tip), i, j) for i, h in enumerate(waiting) for j, tip in enumerate(left))
            if dist > settings.hand_jump: break
            pairs[waiting.pop(i)] = left.pop(j)
        event = None
        for h in hands:
            tip = pairs.get(h)
            if tip: h.saw(tip, t)
            h.up = up
            rearmed = h.rested_until == quiet
            g = h.add(h.finger if tip else None, t)
            if g and not event and paper(*g[1]):
                if t > quiet or rearmed: event = g
                elif trace: trace(12, 'both-hand cooldown remaining (s)', quiet - t, '< 0')
        hands = [h for h in hands if t - h.t <= settings.hand_gap or h.spot]
        for tip in left[:2 - len(hands)]:
            h = Hand(settings, paper, trace); hands.append(h)
            h.saw(tip, t); h.add(h.finger, t)
        # The old live log lacks palm posture; joint replay can reconstruct it.
        if palms:
            opened = [tip for tip in tips if tip[3]]
            p = opened[0][:2] if len(opened) == 1 and opened[0][1] < settings.palm_top else None
            raised = [(s, pt) for s, pt in raised if t - s <= settings.palm_window] + [(t, p)]
            if not lowered and not any(pt for s, pt in raised if t - s <= settings.lower_time): lowered = True
            if lowered and t > quiet and len(raised) >= settings.palm_frames and t - raised[0][0] > settings.palm_time:
                seen = [pt for _, pt in raised if pt]
                if len(seen) > settings.palm_fraction * len(raised) and all(max(coords) - min(coords) < settings.palm_room for coords in zip(*seen)):
                    event, hands, lowered = ('palm', None, None, 'raised hand'), [], False
        if event:
            kind, start, end, why = event
            found.append((t, kind, visible(start), visible(end), why)); quiet = t + settings.cooldown
        if trace: trace.frame(t)
    return found


def parse(line, fmt):
    n = list(map(float, line.split()))
    each = 2 if fmt == 'xy' else 4
    if not n or len(n) - 1 not in (0, each, 2 * each) or not all(map(isfinite, n)):
        raise ValueError('expected a time and up to two fingertips')
    tips = []
    for i in range(1, len(n), each):
        if fmt == 'live' and n[i + 2] <= CONFIDENCE: continue
        reach = n[i + 3] if fmt == 'live' else n[i + 2] if each == 4 else 1
        tips.append((n[i], n[i + 1], reach, fmt == 'posture' and n[i + 3] > 0))
    return n[0], tips


# Each window starts with fresh Hands, just as in Tap.test_recorded_*.
TIMES = dict(taps1=[7.1, 37.6, 44.5, 50.1], t2=[32.7], t3=[4.5, 33.1],
             t4=[11.7, 48.2, 87.2, 110.3], t5=[50.1, 113.7, 409.8, 421.6, 432.0, 477.8, 494.6])


def recordings():
    folder = Path(__file__).parent
    for name in [*TIMES, 'drags', 'taps', 'hands', 'posture']:
        text = (folder / f'{name}.txt').read_text()
        fmt = 'posture' if name in TIMES or name == 'posture' else 'xy'
        for chunk in text.split('# '):
            if not chunk.strip(): continue
            label = ''
            if name in ('hands', 'posture'): label, chunk = chunk.split('\n', 1)
            frames = [parse(line, fmt) for line in chunk.splitlines() if line.strip()]
            if name == 'taps':
                for a, b in ((0, 31), (101, 114), (31, 101)):
                    yield name, str(a), [f for f in frames if a <= f[0] < b]
            else: yield name, label, frames


def regression(cases, settings, keep):
    wrong = dict(hands=0, posture=0)
    for index, (name, label, frames) in enumerate(cases):
        events = replay(frames, settings)
        kinds = [e[1] for e in events]
        if name in TIMES:
            times = TIMES[name]
            if name == 't5':
                ok = all([e[1] for e in events if abs(e[0] - t) < 1] == ['tap'] for t in times)
                ok &= len(events) <= 11 and all(abs(e[0] - t) > 1 for e in events for t in (72.5, 228))
            else: ok = kinds == ['tap'] * len(times) and all(abs(e[0] - t) <= 1 for e, t in zip(events, times))
        elif name == 'drags':
            ok = kinds.count('drag') == 5 and len(events) <= 7 and all(b[0] - a[0] > .03 and abs(b[1] - a[1]) < .015 for _, k, a, b, _ in events if k == 'drag')
        elif name == 'taps':
            ok = kinds == ['drag'] * 3 + ['tap'] * 2 if label == '0' else kinds == ['tap'] * 4 if label == '101' else len(events) <= 2
        else:
            want = label.split()[0]
            if want == 'none': wrong[name] += len(events)
            ok = (want == 'none' or want in kinds) and wrong[name] <= (11 if name == 'hands' else 2)
        if not ok:
            return f'{name}.txt {label}: got ' + (', '.join(f'{e[1]} at {e[0]:.3f}' for e in events) or 'no gestures')

        # Some tests specify kinds but not times. Don't replace a real drag or
        # cued tap with a different gesture of the same kind much later.
        if settings == TODAY:
            if name == 'drags': wanted = {'drag'}
            elif name == 'taps' and label != '31': wanted = {'tap', 'drag'}
            elif name in ('hands', 'posture'): wanted = {label.split()[0]}
            else: wanted = set()   # explicit time windows above, or a negative stretch
            keep[index] = [(t, k) for t, k, *_ in events if k in wanted]
        else:
            for t, k in keep[index]:
                if not any(e[1] == k and abs(e[0] - t) < 1 for e in events):
                    return f'{name}.txt {label}: lost {k} at {t:.3f}s'


class Trace:
    """Keep the furthest tap check reached on each frame, not a guessed intent."""
    def __init__(self): self.rows, self.gaps, self.best = [], [], None

    def __call__(self, rank, what, value, limit, progress=0):
        if not self.best or (rank, progress) >= self.best[0]: self.best = (rank, progress), what, value, limit

    def frame(self, t):
        self.rows.append((t, self.best)); self.best = None

    def miss(self, a, b, dropped):
        choices = [(t, r) for t, r in self.rows if a <= t < b and r]
        if choices:
            t, (_, what, v, limit) = max(choices, key=lambda pair: pair[1][0])
            number = f'{v:.4g}' if isinstance(v, (float, int)) else str(v)
            return f'at {t:.3f}s: {what} {number}; need {limit}'
        conf = [v for t, v in dropped if a <= t < b]
        if conf: return f'confidence {max(conf):g}; need > {CONFIDENCE}'
        if any(a <= t < b for t, _ in self.rows): return '0 visible tips; need at least 1'
        return '0 recorded frames; no detector rule can be checked'


def joint_tip(h, project=True, knuckles=True, wide=4/3):
    """fingertips() followed by Director's confidence filter. Coordinates start at bottom left."""
    m, p, d, tip = h[5:9]
    x, y, confidence = tip
    down = m[1] - p[1] > abs(p[0] - m[0]) * wide
    near = (d[2] > .1 and d[1] < min(.08, p[1])) or (tip[2] > .1 and tip[1] < .04)
    base = (p[0], m[1]) if knuckles and m[2] > .35 and p[2] > .1 and down and near else None
    if project and min(m[2], d[2]) > .35 and d[1] < m[1] and (confidence <= .35 or y < .04):
        # The distal segment is roughly a third of the distance from MCP to DIP.
        ey = d[1] + (d[1] - m[1]) / 3
        if -.08 <= ey < .05: x, y, confidence = d[0] + (d[0] - m[0]) / 3, ey, min(m[2], d[2])
    if confidence <= CONFIDENCE:
        # A place for hand matching only. Never append it to the fingertip trajectory.
        return (p[0], .004, 0, False, base, True) if base else None

    def distance(j): return hypot((j[0] - h[0][0]) * wide, j[1] - h[0][1])
    size = max(.03, distance(h[9]))
    length = distance((x, y))
    reach = (length - max((distance(h[i]) for i in (12, 16, 20) if h[i][2] > .1), default=length)) / size
    palm = all(h[i][2] > .6 and distance(h[i]) > 1.12 * distance(h[i-2]) and h[i][1] - h[0][1] > 1.1 * size for i in (8, 12, 16, 20))
    return x, y, reach, palm, base, False


def joint_frames(path, project, knuckles):
    for line in path.read_text().splitlines():
        time, *hands = line.split('|')
        tips = []
        for hand in hands:
            n = list(map(float, hand.split()))
            if len(n) != 63 or not all(map(isfinite, n)): raise ValueError('expected 21 x y confidence triples')
            tip = joint_tip(list(zip(n[::3], n[1::3], n[2::3])), project, knuckles)
            if tip: tips.append(tip)
        yield float(time), tips


def joint_report(folder):
    labels = [(float(a), float(b), kind) for a, b, kind, *_ in map(str.split, (folder / 'labels.txt').read_text().splitlines())]
    print('Facing camera, 4:3. One tap per cue. Between = outside all labeled windows.')
    print('edge/project/knuckles    hit    none   between   extra in cue    gesture times (seconds)')
    def report(name, events):
        hit = sum(any(a <= t < b and k == 'tap' for t, k, *_ in events) for a, b, kind in labels if kind == 'tap')
        false = sum(a <= t < b for t, *_ in events for a, b, kind in labels if kind == 'none')
        between = sum(not any(a <= t < b for a, b, _ in labels) for t, *_ in events)
        print(f'{name:<22} {hit:>5} {false:>7} {between:>9} {len(events)-hit-false-between:>14}    ' + ' '.join(f'{k}:{t:.2f}' for t,k,*_ in events))
    if (folder / 'log.txt').exists():
        report('old rounded log', replay((parse(l, 'live') for l in (folder / 'log.txt').read_text().splitlines()), replace(TODAY, clipped=False), live=True))
    for edge, project, knuckles in product((False, True), repeat=3):
        frames = joint_frames(folder / 'joints.txt', project, knuckles)
        report('/'.join('on' if flag else 'off' for flag in (edge, project, knuckles)), replay(frames, replace(TODAY, clipped=edge), live=True, palms=True))


def load(folder):
    offset = float((folder / 'clock.txt').read_text())
    key = []
    for r in json.loads((folder / 'key.json').read_text()):
        if r.get('tests') in ('tap', 'writing', 'moving') and r.get('part') in (1, 2):
            key.append((r['part'], r['start'] - offset, r['end'] - offset, r['tests'], r['asked']))
    if {r[0] for r in key} != {1, 2}: raise ValueError('use a finished two-part recording')
    logs, notes, dropped = [], [], []
    for path in sorted(folder.glob('fingers-*.txt')):
        frames = []
        for i, line in enumerate(path.read_text().splitlines(), 1):
            if not line.strip(): continue
            try:
                if line.startswith('# gesture '): notes.append(float(line.split()[2]))
                if line.startswith('#'): continue
                t, tips = parse(line, 'live')
                if frames and t < frames[-1][0]: raise ValueError('frame times run backward')
                frames.append((t, tips))
                if not tips:
                    confidence = list(map(float, line.split()[3::4]))
                    if confidence: dropped.append((t, max(confidence)))
            except (ValueError, IndexError) as e: raise ValueError(f'{path.name}, line {i}: {e}') from e
        if frames: logs.append(frames)
    if not logs: raise ValueError('no recorded frames in fingers-*.txt')
    return key, sorted(logs, key=lambda f: f[0][0]), notes, dropped


def score(key, events, trace=None, dropped=()):
    missed = false = 0
    for _, a, b, kind, asked in key:
        hits = [e for e in events if a <= e[0] < b]
        if kind == 'tap':
            hit = any(e[1] == 'tap' for e in hits)
            missed += not hit
            if trace:
                why = ''
                if not hit:
                    why = f'recognized {hits[0][1]} instead: {hits[0][-1]}' if hits else trace.miss(a, b, dropped)
                    for last, next_frame in trace.gaps:
                        if last < b and a < next_frame: why += f'; no frames between {last:.3f}s and {next_frame:.3f}s'
                print(f'  {a:.2f}–{b:.2f}s {asked}: ' + ('hit' if hit else 'missed; ' + why))
        else:
            false += len(hits)
            if trace:
                print(f'  {a:.2f}–{b:.2f}s {kind}, {asked}: {len(hits)} false')
                for t, k, _, _, why in hits: print(f'    {k} at {t:.3f}s: {why}')
    return missed, false


def candidates():
    # At most two changes, one small step either way. Compare relative changes
    # since reach is in palm lengths and lift is in fractions of the picture.
    knobs = dict(reach=(.92, .98), lift=(.028, .032), soft_lift=(.012, .014))
    for n in (1, 2):
        for keys in combinations(knobs, n):
            for values in product(*(knobs[k] for k in keys)):
                yield dict(zip(keys, values))


def run(folder, export):
    key, logs, notes, dropped = load(folder)
    cases = list(recordings())
    keep = {}
    failure = regression(cases, TODAY, keep)
    if failure: raise ValueError('Current replay differs from the recording tests: ' + failure)
    print('Recording checks passed: t5 and all other Tap recordings meet the existing gesture and time checks.')
    print('Assuming facing Desk View. The log rounds fingertips and omits palm posture and the live page outline.')
    print('A missed cue shows the furthest check reached in its frames. Finger positions are fractions of the picture.')
    if export:
        first = logs[0][0][0]
        with export.open('x') as f:
            for frames in logs:
                for t, tips in frames:
                    nums = [t - first] + [v for x, y, r, _ in tips for v in (x, y, r, 0)]
                    print(*nums, file=f)
    trace = Trace()
    events = [e for frames in logs for e in replay(frames, live=True, trace=trace)]
    # The note records tapTime (the exact triggering frame), not the later photo time.
    remaining = notes.copy()
    if sorted(notes) == sorted(e[0] for e in events): print(f'All {len(notes)} camera gesture notes match the replay.')
    for t, *_ in events:
        if t in remaining: remaining.remove(t)
        else: print(f'Replay only at {t:.3f}s')
    for t in remaining: print(f'Camera only at {t:.3f}s')
    print('Times are seconds since startup. The camera can miss up to 5 seconds of motion while taking a photo.')
    parts = [[r for r in key if r[0] == part] for part in (1, 2)]
    baseline = []
    for i, rows in enumerate(parts, 1):
        print(f'Part {i}, today:')
        baseline.append(score(rows, events, trace, dropped))
    # Keep the full lead-in, but never train on frames or labels from part 2.
    cutoff = max(r[2] for r in parts[0])
    training = [[f for f in frames if f[0] < cutoff] for frames in logs]
    ranked = []
    for changes in candidates():
        settings = replace(TODAY, **changes)
        got = [e for frames in training for e in replay(frames, settings, live=True)]
        loss = score(parts[0], got)
        size = sum(abs(v / getattr(TODAY, k) - 1) for k, v in changes.items())
        ranked.append((sum(loss), len(changes), size, tuple(changes.items()), loss, settings))
    print(f'\nScore = missed taps + false gestures. Today: part 1 = {sum(baseline[0])}, part 2 = {sum(baseline[1])}.')
    print(f'Today: reach={TODAY.reach}, lift={TODAY.lift}, soft_lift={TODAY.soft_lift}. Reach is measured in palm lengths; lift is a fraction of picture height.')
    print('\nSettings                       Part 1: missed / false   Part 2: missed / false')
    def row(name, a, b): print(f'{name:<32} {a[0]:>2} / {a[1]:<16} {b[0]:>2} / {b[1]}')
    row('Today', *baseline)
    checked, better = 0, []
    for _, _, _, changes, loss, settings in sorted(ranked):
        failure = regression(cases, settings, keep)
        name = ', '.join(f'{k}={v}' for k, v in changes)
        if failure:
            print(f'  Ruled out {name}: {failure}'); continue
        got = [e for frames in logs for e in replay(frames, settings, live=True)]
        holdout = score(parts[1], got)
        row(name, loss, holdout)
        if sum(loss) < sum(baseline[0]) and sum(holdout) <= sum(baseline[1]): better.append(name)
        checked += 1
        if checked == 3: break
    print('Fewer errors on part 1, no more on part 2: ' + better[0] if better else "Nothing beats today's settings in this check. A change needs fewer errors on part 1 and no more on part 2.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--export', type=Path, metavar='FILE', help='write numbers only to a new regression file')
    parser.add_argument('--joints', action='store_true', help='score joints.txt against film-time labels.txt')
    args = parser.parse_args()
    try:
        if args.joints: joint_report(args.folder)
        else: run(args.folder, args.export)
    except (OSError, ValueError, KeyError) as e: parser.exit(1, f"Couldn't tune this recording: {e}\n")
