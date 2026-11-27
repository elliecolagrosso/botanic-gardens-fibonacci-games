"""
Fibonacci Circle Art  (uses DU draw)

How it works
------------
1. The console asks for a starting radius (must be > 0; a negative number is
   turned positive automatically).
2. The drawing area is scaled to fit that radius, so the shapes are always a
   comfortable size to see, whether you type 2 or 200.
3. Click anywhere in the window. Each click places 5 small "seed" circles,
   all with the radius you entered. The 5 seeds are spaced out so that their
   groups never land on top of each other, even when fully grown (and they
   also stay clear of groups from earlier clicks).
4. Every 2 seconds, each seed gets a new, bigger circle attached BEHIND it.
   The radii follow the Fibonacci sequence (r, r, 2r, 3r, 5r, 8r, 13r), so
   after the starting circle, 6 more Fibonacci circles are added.
5. Smooth transitions: each new circle starts the same size as the circle in
   front of it and grows to its Fibonacci size with an ease-out curve, its
   color fades in from the background, and its spin speeds up gradually.
6. Each smaller circle rolls around inside the edge of the bigger circle
   behind it, clockwise, like the hand of a clock.
7. The circles keep moving forever. Keys (with the drawing window selected):
       n  = stop the program
       c  = clear the canvas and start over (same radius)
"""

import math
import random
import time

import dudraw

# ---------------- settings ----------------
WINDOW_PIXELS = 800                         # window size on screen (pixels)
FIB_MULTIPLIERS = [1, 1, 2, 3, 5, 8, 13]   # starting circle + 6 Fibonacci circles
GOLDEN_ANGLE = 137.5 
SEEDS_PER_CLICK = 5
BASE_TIME = 0.25                            #Add new circles using Fibonacci-based time intervals.
GROW_INTERVALS = []                         #Intervals between circles drawn 
for number in FIB_MULTIPLIERS:
    GROW_INTERVALS.append(number * BASE_TIME)
GROW_TIME = 0.8                             # seconds for a new circle to grow in
FRAME_MS = 16                               # about 60 frames per second
WORLD_IN_RADII = 150                        # drawing area width = 150 x radius
GAP_IN_RADII = 2                            # extra empty space between groups

# Bright, clearly different colors. Every circle in a group gets its own
# color (no repeats), so the palette needs at least 7 colors.
PALETTE = [
    (225, 45, 45),     # red
    (245, 135, 30),    # orange
    (250, 210, 50),    # yellow
    (60, 170, 80),     # green
    (35, 105, 200),    # blue
    (135, 205, 240),   # sky blue
    (135, 75, 190),    # purple
    (240, 110, 175),   # pink
    (25, 155, 150),    # teal
]
BACKGROUND = (245, 245, 245)


# ---------------- input helper ----------------
def ask_radius():
    """Ask for the starting radius. Must be > 0; negatives become positive."""
    while True:
        text = input("Enter the starting circle radius (e.g. 6): ")
        try:
            r = float(text)
        except ValueError:
            print("  That is not a number. Please try again.")
            continue
        if r < 0:
            r = abs(r)
            print(f"  Negative radius entered - using {r:g} instead.")
        if r == 0:
            print("  The radius must be greater than 0. Please try again.")
            continue
        return r


# ---------------- smoothing helpers ----------------
def ease_out_cubic(t):
    """0 -> 1 curve that moves fast at first and settles gently at the end."""
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def blend(color, amount):
    """Mix a color with the background. amount 0 = background, 1 = full color."""
    return tuple(int(b + (c - b) * amount) for c, b in zip(color, BACKGROUND))


# ---------------- geometry helpers ----------------
def pick_group_colors():
    """Pick a different color for each circle in a group (no repeats)."""
    if len(PALETTE) < len(FIB_MULTIPLIERS):
        raise ValueError("PALETTE needs at least one color per circle in a group")
    return random.sample(PALETTE, len(FIB_MULTIPLIERS))


def orbit_distance(parent_r, child_r):
    """
    How far the child's center sits from the parent's center (fully grown).
    Normally the child touches the inside edge of the parent.
    If both are the same size (1, 1 in Fibonacci), the child rides on the rim.
    """
    if parent_r > child_r:
        return parent_r - child_r
    return parent_r


def group_footprint(radius):
    """
    The largest distance any part of a fully grown group can reach from the
    spot where its seed was planted. Groups whose seeds are at least two
    footprints apart can never overlap. (While a circle is growing, every
    size and distance is smaller than its final value, so this still holds.)
    """
    radii = [radius * m for m in FIB_MULTIPLIERS]
    # How far the back circle's center can drift from the seed spot
    # (each new circle is placed to pull the group back toward its seed).
    drift = 0.0
    for i in range(1, len(radii)):
        d = orbit_distance(radii[i], radii[i - 1])
        drift = abs(drift - d)
    # How far the circles can reach from the back circle's center
    # (the front circles can poke out a little past the back circle's edge)
    reach = radii[0]
    for i in range(1, len(radii)):
        d = orbit_distance(radii[i], radii[i - 1])
        reach = max(radii[i], d + reach)
    return drift + reach


# ---------------- circle groups ----------------
class CircleGroup:
    """One seed circle plus the Fibonacci circles that grow behind it."""

    def __init__(self, x, y, base_radius):
        now = time.time()
        self.base_radius = base_radius
        self.home_x = x            # where the seed was planted (never changes)
        self.home_y = y
        # The back circle is placed relative to a fixed "attach" spot (where
        # the previous back circle was) along a fixed direction, so while it
        # grows, the circles in front of it stay attached and slide smoothly.
        self.attach_x = x
        self.attach_y = y
        self.attach_dir = 0.0
        # one unique color per circle, chosen up front so none repeat
        self.colors = pick_group_colors()
        # circles[0] is the smallest (front); circles[-1] is the biggest (back)
        self.circles = [self.make_circle(0.0, base_radius * FIB_MULTIPLIERS[0],
                                         self.colors[0], random.uniform(0, 2 * math.pi),
                                         random.uniform(1.0, 2.0), now)]
        self.next_grow_time = now + GROW_INTERVALS[1]

    @staticmethod
    def make_circle(start_r, target_r, color, angle, speed, born):
        return {
            "start_r": start_r,     # size when it appears
            "target_r": target_r,   # its Fibonacci size
            "r": start_r,           # current (animated) size
            "e": 0.0,               # growth progress 0..1 (eased)
            "born": born,
            "color": color,
            "angle": angle,         # direction of its "clock hand"
            "speed": speed,         # full spin speed (radians per second)
        }

    def is_done(self):
        return len(self.circles) == len(FIB_MULTIPLIERS)

    def child_distance(self, i):
        """Current distance from circle i+1's center to circle i's center."""
        parent = self.circles[i + 1]
        child = self.circles[i]
        full = orbit_distance(parent["target_r"], child["target_r"])
        return full * parent["e"]          # slides out as the parent grows

    def anchor(self):
        """Current center of the biggest (back) circle."""
        if len(self.circles) == 1:
            return self.attach_x, self.attach_y
        d = self.child_distance(len(self.circles) - 2)
        return (self.attach_x - d * math.cos(self.attach_dir),
                self.attach_y - d * math.sin(self.attach_dir))

    def centers(self):
        """Return the (x, y) center of every circle, walking from back to front."""
        result = [None] * len(self.circles)
        x, y = self.anchor()
        result[-1] = (x, y)
        for i in range(len(self.circles) - 2, -1, -1):
            parent = self.circles[i + 1]
            d = self.child_distance(i)
            x = x + d * math.cos(parent["angle"])
            y = y + d * math.sin(parent["angle"])
            result[i] = (x, y)
        return result

    def grow(self, now):
        """Attach the next Fibonacci circle behind the current biggest one."""
        if self.is_done():
            return
        old_big = self.circles[-1]
        old_x, old_y = self.anchor()
        new_r = self.base_radius * FIB_MULTIPLIERS[len(self.circles)]

        # Point the new circle's "clock hand" from the seed spot toward the
        # old circle, so the group grows back over its own seed spot instead
        # of wandering into its neighbors.
        dx, dy = old_x - self.home_x, old_y - self.home_y
        if math.hypot(dx, dy) < 1e-9:
            hand = random.uniform(0, 2 * math.pi)
        else:
            hand = math.atan2(dy, dx)

        self.attach_x, self.attach_y = old_x, old_y
        self.attach_dir = hand
        # bigger circles turn more slowly, like a clock's hour hand
        speed = random.uniform(0.6, 1.2) * (2.0 / (1 + len(self.circles) * 0.4))
        # Start the same size as the circle in front, then grow to new_r
        self.circles.append(self.make_circle(old_big["target_r"], new_r,
                                             self.colors[len(self.circles)],
                                             hand, speed, now))

    def update(self, now, dt):
        for c in self.circles:
            # growth progress, size and spin all follow the same smooth curve
            c["e"] = ease_out_cubic((now - c["born"]) / GROW_TIME)
            c["r"] = c["start_r"] + (c["target_r"] - c["start_r"]) * c["e"]
            # spin clockwise (angle decreases); new circles speed up gently
            c["angle"] -= c["speed"] * c["e"] * dt
        # Add a new circle every 2 seconds until all 6 have been added
        if not self.is_done() and now >= self.next_grow_time:
            self.grow(now)
            
            if not self.is_done():
                self.next_grow_time = now + GROW_INTERVALS[len(self.circles)]

    def draw(self):
        positions = self.centers()
        # Draw biggest first so smaller circles appear in front
        for i in range(len(self.circles) - 1, -1, -1):
            c = self.circles[i]
            x, y = positions[i]
            dudraw.set_pen_color_rgb(*blend(c["color"], c["e"]))   # fade in
            dudraw.filled_circle(x, y, c["r"])


# ---------------- placing the 5 seeds ----------------
class Layout:
    """Knows the drawing area for one art piece and where groups may go."""

    def __init__(self, radius):
        self.radius = radius
        self.world = radius * WORLD_IN_RADII          # width/height of drawing area
        self.footprint = group_footprint(radius)
        self.min_apart = 2 * self.footprint + GAP_IN_RADII * radius
        # keep the instruction lines at the top and the title at the bottom clear
        self.x_min = self.footprint
        self.x_max = self.world - self.footprint
        self.y_min = self.world * 0.09 + self.footprint
        self.y_max = self.world * 0.92 - self.footprint

    def inside(self, x, y):
        return self.x_min <= x <= self.x_max and self.y_min <= y <= self.y_max

    def clamp(self, x, y):
        x = min(max(x, self.x_min), self.x_max)
        y = min(max(y, self.y_min), self.y_max)
        return x, y

    def free(self, x, y, homes):
        """True if a group planted at (x, y) cannot touch any group in homes."""
        return all(math.hypot(x - hx, y - hy) >= self.min_apart for hx, hy in homes)

    def place_seeds(self, click_x, click_y, existing_groups):
        """
        Choose up to 5 seed spots near the click so that no two groups
        (new or old) can ever overlap. Returns the list of new groups.
        """
        homes = [(g.home_x, g.home_y) for g in existing_groups]
        new_groups = []

        # 1st seed: at the click (pulled inside the edges if needed)
        cx, cy = self.clamp(click_x, click_y)
        candidates = [(cx, cy)]
        candidate_number = 1

        for _ in range(SEEDS_PER_CLICK):
            spot = None
            # try the click spot first, then spots spreading outward from it
            for attempt in range(800):
                if candidates:
                    x, y = candidates.pop(0)
                else:
                    ang = math.radians(candidate_number * GOLDEN_ANGLE)
                    dist = self.min_apart * (0.5 + candidate_number * 0.3)

                    x = cx + dist * math.cos(ang)
                    y = cy + dist * math.sin(ang)

                    candidate_number += 1
                if self.inside(x, y) and self.free(x, y, homes):
                    spot = (x, y)
                    break
            if spot is None:
                break          # no more room on the canvas
            homes.append(spot)
            new_groups.append(CircleGroup(spot[0], spot[1], self.radius))
        return new_groups


# ---------------- drawing ----------------
def draw_text(layout, groups, message):
    w = layout.world
    dudraw.set_pen_color_rgb(60, 60, 60)
    dudraw.set_font_size(14)
    if message:
        top_line = message
    elif not groups:
        top_line = f"Click anywhere to plant 5 circles (radius {layout.radius:g})"
    else:
        top_line = "New Fibonacci circles grow at increasing time intervals"
    dudraw.text(w / 2, w * 0.975, top_line)
    dudraw.set_font_size(12)
    dudraw.text(w / 2, w * 0.945, "Press  n  to stop   |   c  to clear")
    dudraw.set_font_size(28)
    dudraw.text(w / 2, w * 0.045, "F I B O N A C C I")


def run_art_piece(radius):
    """Animate forever; return only when the user presses n."""
    layout = Layout(radius)
    # Scale the drawing area to the radius so shapes are easy to see
    dudraw.set_x_scale(0, layout.world)
    dudraw.set_y_scale(0, layout.world)

    groups = []
    message = ""
    message_until = 0.0
    last = time.time()

    while True:
        now = time.time()
        dt = now - last
        last = now

        # Keyboard: n = stop, c = clear
        keys = {k.lower() for k in dudraw.keys_typed()}
        if "n" in keys:
            return
        if "c" in keys:
            groups = []
            message = "Canvas cleared - click to plant new circles"
            message_until = now + 2.0

        if dudraw.mouse_clicked():
            new = layout.place_seeds(dudraw.mouse_x(), dudraw.mouse_y(), groups)
            if len(new) < SEEDS_PER_CLICK:
                message = (f"Only room for {len(new)} new circle(s) without overlapping"
                           if new else "No room left here - circles would overlap")
                message_until = now + 2.5
            groups.extend(new)

        if now > message_until:
            message = ""

        for g in groups:
            g.update(now, dt)

        dudraw.clear_rgb(*BACKGROUND)
        for g in groups:
            g.draw()
        draw_text(layout, groups, message)
        dudraw.show(FRAME_MS)


# ---------------- main ----------------
def main():
    print("=== Fibonacci Circle Art ===")
    radius = ask_radius()

    # The window can only be sized once, before it opens.
    dudraw.set_canvas_size(WINDOW_PIXELS, WINDOW_PIXELS)

    print("Now click in the drawing window!  (press n in the window to stop)")
    run_art_piece(radius)
    print("You pressed n - goodbye!")


if __name__ == "__main__":
    main()