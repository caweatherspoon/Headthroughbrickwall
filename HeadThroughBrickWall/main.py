import json
import math
import os
import random

import numpy as np
import pygame

# ==========================================================
# 1. TRUE 1977 ATARI 2600 TIA HARDWARE SPECS & CONSTANTS
# ==========================================================
TIA_W, TIA_H = 160, 192       # Authentic Atari 2600 resolution
ROOM_LEN = 440                # Main room width
STAIR_LEN = 64                # Exterior stairwell span outside the room
TOTAL_SPAN = ROOM_LEN + STAIR_LEN
STAGE_COUNT = 6               # Stages before Spikeball finale
SCREEN_W, SCREEN_H = 1920, 1080
FPS = 60
ROUND_SECONDS = 300.0         # 5-minute master timer (300 seconds)
PONG_WIN_SCORE = 5            # First to 5 points wins Spikeball!
MAX_GLOO_CHARGES = 3          # Hold up to 3 Gloo Charges
WALL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gloowall.json")

# Spikeball Court Geometry
NET_CX, NET_CY = 80.0, 92.0
NET_RIM_RECT   = pygame.Rect(62, 84, 36, 16)
NET_DECK_RECT  = pygame.Rect(64, 86, 32, 12)
NET_SOLID_RECT = pygame.Rect(61, 84, 38, 21)

# Authentic 1977 Atari 2600 NTSC Color Palette
BLACK      = (0, 0, 0)
WHITE      = (236, 236, 236)
DAVE_SKIN  = (216, 152, 104)
DAVE_SHIRT = (72, 120, 208)
DAVE_PANTS = (188, 68, 52)
GOLD       = (224, 184, 64)
GREEN      = (80, 184, 80)
PINK       = (216, 104, 176)
CYAN       = (136, 216, 255)
STEEL_GRAY = (112, 116, 128)
WOOD_DARK  = (56, 32, 16)
WOOD_LIGHT = (112, 64, 32)

COWORKER_SHIRTS = [(216, 88, 168), (80, 184, 80), (224, 184, 64), (136, 216, 255)]

ROOMS = [
    {"bg": (20, 12, 44),  "wall": (184, 72, 40),  "trim": (104, 68, 168)},
    {"bg": (12, 36, 20),  "wall": (200, 128, 36), "trim": (52, 120, 72)},
    {"bg": (16, 28, 48),  "wall": (216, 104, 176),"trim": (72, 120, 208)},
    {"bg": (40, 24, 12),  "wall": (224, 184, 64), "trim": (184, 72, 40)},
    {"bg": (28, 12, 40),  "wall": (80, 184, 80),  "trim": (152, 64, 200)},
    {"bg": (44, 16, 16),  "wall": (176, 44, 44),  "trim": (136, 80, 36)},
]

DIFF_SPEEDS = {"SLOW": 0.72, "FAST": 0.92, "HYPER": 1.25}

GAME_OVER_QUIPS = [
    "DEATH BY MEETING",
    "STAND UP RISK, PTSD",
    "WHO RUNS QA THESE DAYS?",
    "WHERE DOES NICK LIVE?",
    "THIS COULD HAVE BEEN AN EMAIL",
    "LET'S CIRCLE BACK ON THAT",
]

# ==========================================================
# 2. ATARI TIA AUDIO SYNTHESIZER (SQUARE WAVE & NOISE)
# ==========================================================
pygame.mixer.pre_init(22050, -16, 1, 512)
pygame.init()

def make_tia_sound(freq, duration_sec, wave="square", volume=0.18, slide_to=None):
    sample_rate = 22050
    n_samples = int(sample_rate * duration_sec)
    t = np.linspace(0, duration_sec, n_samples, endpoint=False)
    if slide_to is not None:
        freqs = np.linspace(freq, slide_to, n_samples)
        phase = 2 * np.pi * np.cumsum(freqs) / sample_rate
        data = np.sign(np.sin(phase)) if wave == "square" else 2.0 * ((phase / (2 * np.pi)) % 1.0) - 1.0
    elif wave == "square":
        data = np.sign(np.sin(2 * np.pi * freq * t))
    elif wave == "saw":
        data = 2.0 * (t * freq - np.floor(0.5 + t * freq))
    else:
        rng = np.random.default_rng(42)
        steps = max(1, int(n_samples / max(1, int(sample_rate / freq))))
        raw = rng.choice([-1.0, 1.0], size=steps)
        data = np.repeat(raw, int(np.ceil(n_samples / steps)))[:n_samples]
    envelope = np.linspace(1.0, 0.1, n_samples)
    audio = (data * envelope * volume * 32767).astype(np.int16)
    return pygame.sndarray.make_sound(audio)

SFX = {
    "step":   make_tia_sound(190, 0.03, "square", 0.10),
    "fast":   make_tia_sound(340, 0.03, "square", 0.12),
    "smash":  make_tia_sound(900, 0.16, "noise",  0.25),
    "chip":   make_tia_sound(480, 0.14, "noise",  0.24),
    "boss":   make_tia_sound(600, 0.42, "noise",  0.32),
    "bonk":   make_tia_sound(140, 0.18, "saw",    0.22, slide_to=65),
    "boing":  make_tia_sound(180, 0.22, "square", 0.20, slide_to=520),
    "slip":   make_tia_sound(640, 0.20, "square", 0.18, slide_to=160),
    "knock":  make_tia_sound(260, 0.14, "saw",    0.22),
    "paddle": make_tia_sound(520, 0.05, "square", 0.16),
    "serve":  make_tia_sound(620, 0.08, "square", 0.18),
    "net":    make_tia_sound(360, 0.04, "square", 0.14),
    "score":  make_tia_sound(680, 0.18, "square", 0.18),
    "win":    make_tia_sound(880, 0.35, "square", 0.22),
}

# ==========================================================
# 3. FULL 3x5 BLOCKY ATARI PIXEL FONT + AUTO-CENTERING
# ==========================================================
FONT_3X5 = {
    'A':["010","101","111","101","101"],'B':["110","101","110","101","110"],'C':["011","100","100","100","011"],
    'D':["110","101","101","101","110"],'E':["111","100","110","100","111"],'F':["111","100","110","100","100"],
    'G':["011","100","101","101","011"],'H':["101","101","111","101","101"],'I':["111","010","010","010","111"],
    'J':["001","001","001","101","010"],'K':["101","101","110","101","101"],'L':["100","100","100","100","111"],
    'M':["101","111","111","101","101"],'N':["101","111","111","111","101"],'O':["111","101","101","101","111"],
    'P':["110","101","110","100","100"],'Q':["010","101","101","110","011"],'R':["110","101","110","101","101"],
    'S':["011","100","010","001","110"],'T':["111","010","010","010","010"],'U':["101","101","101","101","111"],
    'V':["101","101","101","101","010"],'W':["101","101","111","111","101"],'X':["101","101","010","101","101"],
    'Y':["101","101","010","010","010"],'Z':["111","001","010","100","111"],
    '0':["111","101","101","101","111"],'1':["010","110","010","010","111"],'2':["110","001","010","100","111"],
    '3':["110","001","010","001","110"],'4':["101","101","111","001","001"],'5':["111","100","110","001","110"],
    '6':["011","100","111","101","111"],'7':["111","001","010","010","010"],'8':["111","101","111","101","111"],
    '9':["111","101","111","001","110"],':':["000","010","000","010","000"],'/':["001","001","010","100","100"],
    '-':["000","000","111","000","000"],'!':["010","010","010","000","010"],'.':["000","000","000","000","010"],
    ',':["000","000","000","010","100"],'?':["110","001","010","000","010"],"'":["010","010","000","000","000"],
    '"':["101","101","000","000","000"],'#':["101","111","101","111","101"],' ':["000","000","000","000","000"],
}

def draw_atari_text(surf, text, x, y, color, scale=1, center=False):
    text = text.upper()
    scale = max(1, int(scale))
    text_w = (len(text) * 4 - 1) * scale
    if center:
        x = max(0, (surf.get_width() - text_w) // 2)
    for idx, ch in enumerate(text):
        glyph = FONT_3X5.get(ch, FONT_3X5[' '])
        for r in range(5):
            for c in range(3):
                if glyph[r][c] == '1':
                    pygame.draw.rect(surf, color, (x + (idx * 4 + c) * scale, y + r * scale, scale, scale))

def format_clock(seconds):
    secs = max(0, int(seconds))
    return f"{secs // 60}:{secs % 60:02d}"

# ==========================================================
# 4. MAIN GAME ENGINE
# ==========================================================
class Atari2600Cartridge:
    def __init__(self):
        self.window = pygame.display.set_mode((SCREEN_W, SCREEN_H + 56))
        pygame.display.set_caption("HEAD THROUGH A BRICK WALL - SLAPSTICK EDITION")
        self.tia = pygame.Surface((TIA_W, TIA_H))
        self.clock = pygame.time.Clock()

        self.scanlines = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        for y in range(0, SCREEN_H, 3):
            pygame.draw.line(self.scanlines, (0, 0, 0, 75), (0, y), (SCREEN_W, y))

        self.vignette = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        for edge in range(0, 48, 4):
            alpha = int(110 * (1.0 - edge / 48.0))
            pygame.draw.rect(self.vignette, (0, 0, 0, alpha), (edge, edge, SCREEN_W - edge * 2, SCREEN_H - edge * 2), 4)

        # Hardware Switches
        self.power_on = True
        self.diff = "SLOW"
        self.scene = "SPLASH"
        self.frame = 0

        # Game State
        self.score = 0
        self.walls_broken = 0
        self.coworkers_knocked = 0
        self.pizza = 0
        self.gloo_charge_timer = 0
        self.spike_boost_timer = 0
        self.court_plow_active = False
        self.hazard_cooldown = 0
        self.room = 0
        self.room_effect = "NONE"
        self.cam_x = 0.0
        self.time_left = ROUND_SECONDS
        self.loss_reason = "TIME EXPIRED"
        self.perfect_clear_streak = True
        self.trick_shot_unlocked = False

        self.dave = {"x": 18.0, "y": 82.0, "speed": 0.0, "stun": 0, "knockback_vx": 0.0, "facing": 1, "slip": 0}
        self.door_entry_x = 12.0
        self.door_entry_y = 74.0
        self.door_exit_x = float(ROOM_LEN - 8)
        self.door_exit_y = 74.0
        self.has_right_stairs = True
        self.exterior_stairs = {"x_left": float(ROOM_LEN), "x_right": float(TOTAL_SPAN), "y_top": 42.0, "y_bottom": 124.0, "steps": 7}

        self.walls = []
        self.coworkers = []
        self.hazards = []
        self.bananas = []
        self.fire_patches = []
        self.desks = []
        self.particles = []
        self.popups = []
        self.shake_frames = 0
        self.flash_frames = 0
        self.pong = {}

        self.high_scores = self.load_gloowall()
        self.initials = ["D", "A", "V"]
        self.initial_cursor = 0
        self.initial_saved = False

    # ----------------------------------------------------------
    # High-Score & Utility Helpers
    # ----------------------------------------------------------
    def room_palette(self):
        return ROOMS[self.room % len(ROOMS)]

    def held_charges(self):
        return min(MAX_GLOO_CHARGES, self.pizza // 100)

    def load_gloowall(self):
        default_wall = [{"name": "LAV", "score": 25}, {"name": "NIC", "score": 15}, {"name": "9TH", "score": 10}]
        if os.path.exists(WALL_FILE):
            try:
                with open(WALL_FILE, "r") as f:
                    return json.load(f)
            except Exception:
                return default_wall
        return default_wall

    def save_gloowall(self):
        self.high_scores.append({"name": "".join(self.initials), "score": self.score})
        self.high_scores.sort(key=lambda item: item["score"], reverse=True)
        self.high_scores = self.high_scores[:3]
        try:
            with open(WALL_FILE, "w") as f:
                json.dump(self.high_scores, f)
        except Exception:
            pass
        self.initial_saved = True
        SFX["win"].play()

    def open_gloowall(self):
        self.scene = "GLOOWALL"
        self.initials = ["A", "A", "A"]
        self.initial_cursor = 0
        self.initial_saved = False
        SFX["score"].play()

    def spawn_popup(self, text, x, y, color=WHITE, world=True):
        self.popups.append({
            "text": text, "x": float(x), "y": float(y),
            "color": color, "life": 36, "world": world,
        })

    def spawn_brick_debris(self, x, y, w, h, color, count=14):
        for _ in range(count):
            self.particles.append({
                "x": float(x + random.randint(0, max(1, w))),
                "y": float(y + random.randint(0, max(1, h))),
                "vx": random.uniform(0.6, 3.4) * random.choice([-0.4, 1.0]),
                "vy": random.uniform(-2.6, 1.2),
                "w": random.choice([2, 3, 4]),
                "h": random.choice([2, 3]),
                "color": random.choice([color, GOLD, WHITE]),
                "life": random.randint(18, 34),
            })

    def add_pizza_progress(self, amount):
        if self.gloo_charge_timer > 0:
            return
        max_pizza = MAX_GLOO_CHARGES * 100
        prev_charges = self.pizza // 100
        self.pizza = min(max_pizza, self.pizza + amount)
        if (self.pizza // 100) > prev_charges:
            SFX["score"].play()

    def activate_gloo_charge(self):
        if self.held_charges() > 0 and self.gloo_charge_timer <= 0:
            self.pizza = max(0, self.pizza - 100)
            self.gloo_charge_timer = 300
            self.dave["stun"] = 0
            self.dave["slip"] = 0
            self.dave["knockback_vx"] = 0.0
            self.dave["speed"] = 100.0
            self.flash_frames = 3
            self.shake_frames = 6
            self.spawn_popup("GLOO TIME!", self.dave["x"], self.dave["y"] - 8, GOLD, world=True)
            SFX["win"].play()

    def trigger_gloo_spike(self, move_x=0, move_y=0):
        if self.held_charges() <= 0 or self.spike_boost_timer > 0:
            return False
        p = self.pong
        mult = DIFF_SPEEDS[self.diff]
        self.pizza = max(0, self.pizza - 100)
        self.spike_boost_timer = 24
        self.score += 3
        self.shake_frames = 7
        self.flash_frames = 2
        spiked = False
        for b in p["balls"]:
            b["holder"] = None
            if b["by"] >= 86.0:
                b["bx"] = p["p1_x"] + 10.0
                b["by"] = p["p1_y"] - 5.0
            aim_x = NET_CX + (move_x * 26.0) + random.uniform(-16.0, 16.0)
            aim_y = 44.0 + (move_y * 10.0) + random.uniform(-10.0, 10.0)
            ang = math.atan2(aim_y - (b["by"] + 2), aim_x - (b["bx"] + 2))
            spike_spd = random.uniform(1.65, 2.25) * mult
            b.update({
                "vx": math.cos(ang) * spike_spd,
                "vy": math.sin(ang) * spike_spd,
                "net_hits": 0, "last_touch": "p1", "serve_needs_net": False,
                "bounced_away": False, "return_window": 0, "trap_frames": 0, "cpu_cooldown": 14,
            })
            self.spawn_brick_debris(b["bx"], b["by"], 4, 4, GOLD, count=10)
            spiked = True
        if spiked:
            self.spawn_popup("KABOOM!", NET_CX - 14, NET_CY - 14, GOLD, world=False)
            SFX["boss"].play()
        return spiked

    # ----------------------------------------------------------
    # Scene Setup & Transitions
    # ----------------------------------------------------------
    def start_new_game(self):
        self.score = 0
        self.walls_broken = 0
        self.coworkers_knocked = 0
        self.pizza = 0
        self.gloo_charge_timer = 0
        self.spike_boost_timer = 0
        self.court_plow_active = False
        self.hazard_cooldown = 0
        self.time_left = ROUND_SECONDS
        self.loss_reason = "TIME EXPIRED"
        self.perfect_clear_streak = True
        self.trick_shot_unlocked = False
        self.particles.clear()
        self.popups.clear()
        self.shake_frames = 0
        self.flash_frames = 0
        self.setup_brick_room(0)
        SFX["score"].play()

    def trigger_game_over(self, reason="TIME EXPIRED"):
        self.loss_reason = reason
        self.scene = "GAMEOVER"
        SFX["bonk"].play()

    def trigger_victory(self):
        self.scene = "WIN"
        SFX["win"].play()

    def is_current_room_cleared(self):
        return all(w["broken"] for w in self.walls) and all(cw["knocked"] for cw in self.coworkers)

    def _varied_wall_x(self, center_x, min_x, max_x, jitter=18):
        return float(max(min_x, min(max_x, center_x + random.randint(-jitter, jitter))))

    def setup_brick_room(self, room_idx):
        self.scene = "BRICK"
        self.court_plow_active = False
        self.spike_boost_timer = 0
        self.hazard_cooldown = 0
        self.room = room_idx

        effects = ["NONE", "WIND_RIGHT", "MAGNETIC", "FIRE", "WIND_LEFT", "FIRE"]
        self.room_effect = effects[room_idx % len(effects)]

        self.dave["stun"] = 0
        self.dave["slip"] = 0
        self.dave["knockback_vx"] = 0.0
        if room_idx == 0:
            self.dave["speed"] = 0.0

        even_floor = (room_idx % 2 == 0)
        self.has_right_stairs = even_floor

        if even_floor:
            self.dave.update({"x": 18.0, "y": 82.0, "facing": 1})
            self.cam_x = 0.0
            self.door_entry_x, self.door_entry_y = 12.0, 74.0
            self.door_exit_x, self.door_exit_y = float(ROOM_LEN - 8), 74.0
            self.exterior_stairs = {"x_left": float(ROOM_LEN), "x_right": float(TOTAL_SPAN), "y_top": 42.0, "y_bottom": 124.0, "steps": 7}
        else:
            self.dave.update({"x": float(ROOM_LEN - 18), "y": 124.0, "facing": -1})
            self.cam_x = max(0.0, float(ROOM_LEN - TIA_W))
            self.door_entry_x, self.door_entry_y = float(ROOM_LEN - 8), 116.0
            self.door_exit_x, self.door_exit_y = 4.0, 116.0
            self.exterior_stairs = {"x_left": float(-STAIR_LEN), "x_right": 0.0, "y_top": 42.0, "y_bottom": 124.0, "steps": 7}

        desk_slots = [64, 152, 236, 304]
        self.desks = [
            {
                "x": dx + random.randint(-12, 12),
                "y": 54 if idx % 2 == 1 else 136,
                "screen_on": random.choice([True, True, False]),
            }
            for idx, dx in enumerate(desk_slots)
        ]

        final_stage_idx = STAGE_COUNT - 1
        wall_w = 8 + (room_idx % 3) * 2
        if room_idx < final_stage_idx:
            w1_x = int(self._varied_wall_x(112, 86, 134, 18))
            w2_x = int(self._varied_wall_x(224, w1_x + 56, 256, 18))
            w3_x = int(self._varied_wall_x(326, w2_x + 56, 368, 18))
            self.walls = [
                {"x": w1_x, "y": 32, "w": wall_w,     "h": 118, "boss": False, "hp": 1, "broken": False},
                {"x": w2_x, "y": 32, "w": wall_w,     "h": 118, "boss": False, "hp": 1, "broken": False},
                {"x": w3_x, "y": 32, "w": wall_w + 4, "h": 118, "boss": False, "hp": 1, "broken": False},
            ]
        else:
            w1_x = int(self._varied_wall_x(268, 240, 310, 16))
            w2_x = int(self._varied_wall_x(164, 136, 196, 16))
            w3_x = int(self._varied_wall_x(66,  52,  86,  10))
            w4_x = max(28, w3_x - random.randint(13, 17))
            w5_x = max(14, w4_x - random.randint(13, 16))
            self.walls = [
                {"x": w1_x, "y": 32, "w": wall_w, "h": 118, "boss": False, "hp": 1, "broken": False},
                {"x": w2_x, "y": 32, "w": wall_w, "h": 118, "boss": False, "hp": 1, "broken": False},
                {"x": w3_x, "y": 32, "w": 10,     "h": 118, "boss": False, "hp": 1, "broken": False},
                {"x": w4_x, "y": 32, "w": 10,     "h": 118, "boss": False, "hp": 1, "broken": False},
                {"x": w5_x, "y": 32, "w": 10,     "h": 118, "boss": True,  "hp": 1, "broken": False},
            ]

        cw_zones = [(42.0, 96.0), (144.0, 208.0), (262.0, 326.0)]
        self.coworkers = []
        for idx, (zx0, zx1) in enumerate(cw_zones):
            cx = random.uniform(zx0, zx1)
            for w in self.walls:
                if abs(cx - w["x"]) < 14:
                    cx = w["x"] + w["w"] + 10.0
            cy = random.uniform(54.0, 118.0)
            self.coworkers.append({
                "x": cx,
                "y": cy,
                "shirt": random.choice(COWORKER_SHIRTS),
                "knocked": False,
                "slide_vx": 0.0,
                "wander_vx": random.choice([-0.45, -0.25, 0.0, 0.25, 0.45]),
                "wander_vy": random.choice([-0.35, -0.18, 0.0, 0.18, 0.35]),
                "wander_timer": random.randint(35, 95),
            })

        self.hazards = [
            {"x": random.randint(134, 168), "y": 128, "w": 10, "h": 22},
            {"x": random.randint(240, 276), "y": 128, "w": 10, "h": 22},
        ]
        self.bananas = [
            {"x": random.randint(48, 102),  "y": random.randint(58, 126), "used": False},
            {"x": random.randint(150, 218), "y": random.randint(58, 126), "used": False},
            {"x": random.randint(250, 336), "y": random.randint(58, 126), "used": False},
        ]

        self.fire_patches = []
        if self.room_effect == "FIRE":
            self.fire_patches = [
                {"x": random.randint(76, 104),  "y": 134, "w": 14, "h": 14},
                {"x": random.randint(182, 212), "y": 134, "w": 14, "h": 14},
                {"x": random.randint(278, 312), "y": 134, "w": 14, "h": 14},
            ]

    def advance_stage_or_spikeball(self, charged):
        if not self.is_current_room_cleared():
            self.perfect_clear_streak = False
        SFX["score"].play()
        next_room = self.room + 1
        if next_room < STAGE_COUNT:
            self.setup_brick_room(next_room)
        else:
            if self.perfect_clear_streak:
                self.trick_shot_unlocked = True
            if charged and self.gloo_charge_timer > 0:
                self.enter_spikeball_plow()
            else:
                self.start_pong()

    def make_pong_ball(self, bx=78.0, by=128.0, vx=0.5, vy=-1.35, is_trick=False, holder="p1"):
        mult = DIFF_SPEEDS[self.diff]
        return {
            "bx": float(bx), "by": float(by), "vx": vx * mult, "vy": vy * mult,
            "trick": is_trick, "holder": holder, "hold_timer": 240 if holder == "p1" else 95,
            "x_offset": 10.0, "net_hits": 0, "last_touch": None, "serve_needs_net": True,
            "bounced_away": False, "return_window": 0, "trap_frames": 0, "cpu_cooldown": 0,
        }

    def _init_pong_state(self, balls):
        destruction = self.walls_broken + self.coworkers_knocked
        base_wait = max(150, 540 - (destruction * 10))
        self.pong = {
            "p1_x": 68.0, "p1_y": 132.0, "cpu_x": 68.0, "cpu_y": 32.0,
            "balls": balls, "p1": 0, "cpu": 0,
            "magnet_timer": 0, "wide_timer": 0, "gem": None, "gem_respawn": 150,
            "court_effect": "NONE",
            "effect_timer": 0,
            "effect_icon": None,
            "effect_icon_respawn": 120,
            "rampage_timer": random.randint(base_wait, base_wait + 150),
            "rampage_warn": 0, "rampage_active": False, "net_broken": False,
        }

    def start_pong(self):
        self.scene = "PONG"
        self.court_plow_active = False
        self.spike_boost_timer = 0
        balls = [self.make_pong_ball(bx=78.0, by=128.0, vx=0.5, vy=-1.35, is_trick=False, holder="p1")]
        if self.trick_shot_unlocked:
            balls.append(self.make_pong_ball(bx=84.0, by=128.0, vx=-0.7, vy=-1.45, is_trick=True, holder="p1"))
            SFX["win"].play()
        self._init_pong_state(balls)

    def enter_spikeball_plow(self):
        self.scene = "PONG"
        self.court_plow_active = True
        self.dave.update({"x": 8.0, "y": max(28.0, min(130.0, self.dave["y"])), "speed": 100.0, "facing": 1})
        balls = [self.make_pong_ball(bx=NET_CX, by=NET_CY, vx=1.1, vy=-1.2, is_trick=False, holder=None)]
        if self.trick_shot_unlocked:
            balls.append(self.make_pong_ball(bx=82.0, by=90.0, vx=-1.1, vy=1.2, is_trick=True, holder=None))
        self._init_pong_state(balls)

    # ----------------------------------------------------------
    # Input Handlers
    # ----------------------------------------------------------
    def handle_switch_click(self, pos):
        mx, my = pos
        if my < SCREEN_H:
            return
        if 20 <= mx <= 150:
            self.power_on = not self.power_on
            self.scene = "SPLASH" if self.power_on else "OFF"
            if self.power_on:
                SFX["score"].play()
        elif 210 <= mx <= 390 and self.power_on:
            modes = ["SLOW", "FAST", "HYPER"]
            self.diff = modes[(modes.index(self.diff) + 1) % 3]
            SFX["paddle"].play()
        elif 440 <= mx <= 640 and self.power_on:
            self.start_new_game()
        elif 670 <= mx <= 785:
            pygame.quit()
            raise SystemExit

    def handle_gloowall_key(self, key):
        if self.initial_saved:
            if key == pygame.K_RETURN:
                self.start_new_game()
            return

        if key in (pygame.K_UP, pygame.K_DOWN):
            delta = 1 if key == pygame.K_UP else -1
            code = (ord(self.initials[self.initial_cursor]) - 65 + delta) % 26 + 65
            self.initials[self.initial_cursor] = chr(code)
            SFX["step"].play()
        elif key == pygame.K_LEFT and self.initial_cursor > 0:
            self.initial_cursor -= 1
            SFX["paddle"].play()
        elif key == pygame.K_RIGHT and self.initial_cursor < 2:
            self.initial_cursor += 1
            SFX["paddle"].play()
        elif pygame.K_a <= key <= pygame.K_z:
            self.initials[self.initial_cursor] = chr(key).upper()
            SFX["step"].play()
            if self.initial_cursor < 2:
                self.initial_cursor += 1
        elif key == pygame.K_RETURN:
            if self.initial_cursor < 2:
                self.initial_cursor += 1
                SFX["paddle"].play()
            else:
                self.save_gloowall()

    # ----------------------------------------------------------
    # Update Loop
    # ----------------------------------------------------------
    def update(self):
        self.frame += 1
        if self.shake_frames > 0:
            self.shake_frames -= 1
        if self.flash_frames > 0:
            self.flash_frames -= 1
        if self.spike_boost_timer > 0:
            self.spike_boost_timer -= 1
        if self.hazard_cooldown > 0:
            self.hazard_cooldown -= 1
        if self.gloo_charge_timer > 0:
            self.gloo_charge_timer -= 1
            if self.gloo_charge_timer == 0 and self.court_plow_active:
                self.start_pong()
                return

        for pt in self.particles[:]:
            pt["x"] += pt["vx"]
            pt["y"] += pt["vy"]
            pt["vy"] += 0.16
            pt["life"] -= 1
            if pt["life"] <= 0:
                self.particles.remove(pt)

        for pop in self.popups[:]:
            pop["y"] -= 0.25
            pop["life"] -= 1
            if pop["life"] <= 0:
                self.popups.remove(pop)

        if not self.power_on or self.scene in ("OFF", "SPLASH", "GAMEOVER", "WIN", "GLOOWALL"):
            return

        self.time_left -= 1.0 / FPS
        if self.time_left <= 0:
            self.time_left = 0
            self.trigger_game_over("5:00 TIME EXPIRED")
            return

        keys = pygame.key.get_pressed()
        mult = DIFF_SPEEDS[self.diff]
        if self.scene == "BRICK":
            self.update_brick_room(keys, mult)
        elif self.scene == "PONG":
            self.update_pong(keys, mult)

    def update_coworkers(self, mult):
        for cw in self.coworkers:
            if cw["knocked"]:
                if abs(cw["slide_vx"]) > 0.1:
                    cw["x"] = max(12.0, min(float(ROOM_LEN - 12), cw["x"] + cw["slide_vx"]))
                    cw["slide_vx"] *= 0.86
                    cw_rect = pygame.Rect(int(cw["x"]), int(cw["y"]), 10, 20)
                    for other in self.coworkers:
                        if not other["knocked"] and cw_rect.colliderect(pygame.Rect(int(other["x"]), int(other["y"]), 7, 24)):
                            other["knocked"] = True
                            other["slide_vx"] = cw["slide_vx"] * 0.9
                            self.coworkers_knocked += 1
                            self.score += 2
                            self.add_pizza_progress(25)
                            self.spawn_popup("DOMINO!", other["x"], other["y"] - 8, PINK, world=True)
                            SFX["knock"].play()
                continue

            cw["wander_timer"] -= 1
            if cw["wander_timer"] <= 0:
                cw["wander_timer"] = random.randint(35, 95)
                cw["wander_vx"] = random.choice([-0.55, -0.3, 0.0, 0.3, 0.55])
                cw["wander_vy"] = random.choice([-0.4, -0.2, 0.0, 0.2, 0.4])

            next_x = max(16.0, min(float(ROOM_LEN - 16), cw["x"] + cw["wander_vx"] * mult))
            next_y = max(36.0, min(124.0, cw["y"] + cw["wander_vy"] * mult))
            test_rect = pygame.Rect(int(next_x), int(next_y), 7, 24)
            blocked = any(not w["broken"] and test_rect.colliderect(pygame.Rect(w["x"], w["y"], w["w"], w["h"])) for w in self.walls)

            if blocked:
                cw["wander_vx"] = -cw["wander_vx"]
                cw["wander_vy"] = -cw["wander_vy"]
            else:
                cw["x"] = next_x
                cw["y"] = next_y
                if cw["x"] <= 16.0 or cw["x"] >= float(ROOM_LEN - 16):
                    cw["wander_vx"] = -cw["wander_vx"]
                if cw["y"] <= 36.0 or cw["y"] >= 124.0:
                    cw["wander_vy"] = -cw["wander_vy"]

    def update_brick_room(self, keys, mult):
        if keys[pygame.K_SPACE]:
            self.activate_gloo_charge()

        d = self.dave
        charged = self.gloo_charge_timer > 0
        charge_mult = 1.35 if charged else 1.0
        min_x = 0.0 if self.has_right_stairs else float(-STAIR_LEN + 4)
        max_x = float(TOTAL_SPAN - 4) if self.has_right_stairs else float(ROOM_LEN - 10)
        cam_min = 0.0 if self.has_right_stairs else float(-STAIR_LEN)
        cam_max = float(TOTAL_SPAN - TIA_W) if self.has_right_stairs else float(ROOM_LEN - TIA_W)

        self.update_coworkers(mult)

        if not charged and abs(d["knockback_vx"]) > 0.05:
            d["x"] = max(min_x, min(max_x, d["x"] + d["knockback_vx"]))
            d["knockback_vx"] *= 0.85
            if d["stun"] > 0:
                d["stun"] -= 1
            self.cam_x = max(cam_min, min(cam_max, d["x"] - 48.0))
            return

        if not charged and d["stun"] > 0:
            d["stun"] -= 1
            d["speed"] = 0.0
            return

        if d.get("slip", 0) > 0:
            d["slip"] -= 1
            d["x"] = max(min_x, min(max_x, d["x"] + d["facing"] * 3.1 * mult))
            d["speed"] = 100.0
        elif keys[pygame.K_RIGHT] and d["x"] < max_x:
            d["facing"] = 1
            d["speed"] = min(100.0, d["speed"] + (2.4 if charged else 1.85) * mult)
            d["x"] = min(max_x, d["x"] + (0.65 + (d["speed"] / 100.0) * 1.85) * mult * charge_mult)
            if self.frame % 10 == 0:
                (SFX["fast"] if d["speed"] >= 65 or charged else SFX["step"]).play()
        elif keys[pygame.K_LEFT] and d["x"] > min_x:
            d["facing"] = -1
            d["x"] = max(min_x, d["x"] - (0.65 + (d["speed"] / 100.0) * 1.85) * mult * charge_mult)
            d["speed"] = min(100.0, d["speed"] + (2.2 if charged else 1.75) * mult)
            if self.frame % 10 == 0:
                (SFX["fast"] if d["speed"] >= 65 or charged else SFX["step"]).play()
        else:
            d["speed"] = max(0.0, d["speed"] - 0.65)

        st = self.exterior_stairs
        on_stairs = st["x_left"] <= d["x"] <= st["x_right"]
        if on_stairs:
            t = (d["x"] - st["x_left"]) / (st["x_right"] - st["x_left"]) if self.has_right_stairs else (st["x_right"] - d["x"]) / (st["x_right"] - st["x_left"])
            t = max(0.0, min(1.0, t))
            target_y = st["y_top"] + t * (st["y_bottom"] - st["y_top"])
            d["y"] += (target_y - d["y"]) * 0.45
        else:
            if keys[pygame.K_UP] and d["y"] > 28:
                d["y"] -= 1.6 * mult
            if keys[pygame.K_DOWN] and d["y"] < 132:
                d["y"] += 1.6 * mult

        if charged:
            d["speed"] = 100.0

        # Room effects (ignored while Gloo Charged or on exterior stairs)
        if not charged and not on_stairs:
            if self.room_effect == "WIND_RIGHT":
                d["x"] = min(max_x, d["x"] + 1.45 * mult)
                if keys[pygame.K_LEFT]:
                    d["speed"] = max(0.0, d["speed"] - 1.6 * mult)
            elif self.room_effect == "WIND_LEFT":
                d["x"] = max(min_x, d["x"] - 1.45 * mult)
                if keys[pygame.K_RIGHT]:
                    d["speed"] = max(0.0, d["speed"] - 1.6 * mult)
            elif self.room_effect == "MAGNETIC" and self.hazard_cooldown == 0:
                for hz in self.hazards:
                    dx = (hz["x"] + hz["w"] * 0.5) - (d["x"] + 4)
                    dy = (hz["y"] + hz["h"] * 0.5) - (d["y"] + 13)
                    dist = math.hypot(dx, dy)
                    if 6 < dist < 85:
                        pull = (1.0 - (dist / 85.0)) * 1.15 * mult + 0.2 * mult
                        d["x"] = max(min_x, min(max_x, d["x"] + (dx / dist) * pull))
                        d["y"] = max(28.0, min(132.0, d["y"] + (dy / dist) * pull * 0.7))

        self.cam_x = max(cam_min, min(cam_max, d["x"] - 48.0))

        dave_rect = pygame.Rect(int(d["x"]), int(d["y"]), 8, 26)
        pal = self.room_palette()

        # Banana Peel Slips
        if not charged and d.get("slip", 0) == 0:
            for bn in self.bananas:
                if not bn["used"] and dave_rect.colliderect(pygame.Rect(bn["x"], bn["y"] + 16, 8, 8)):
                    bn["used"] = True
                    d["slip"] = 22
                    self.spawn_popup("WHOOPS!", d["x"], d["y"] - 6, GOLD, world=True)
                    SFX["slip"].play()
                    break

        # Coworkers + Domino Chain Reactions
        for cw in self.coworkers:
            if not cw["knocked"] and dave_rect.colliderect(pygame.Rect(int(cw["x"]), int(cw["y"]), 7, 24)):
                cw["knocked"] = True
                self.coworkers_knocked += 1
                dir_sign = -1.0 if keys[pygame.K_LEFT] else 1.0
                cw["slide_vx"] = dir_sign * max(2.8, (d["speed"] / 100.0) * 5.2)
                self.score += 1
                self.add_pizza_progress(22)
                self.shake_frames = 4
                self.spawn_brick_debris(cw["x"], cw["y"], 7, 10, GOLD, count=6)
                self.spawn_popup(random.choice(["YEET!", "OOF!", "WHACK!"]), cw["x"], cw["y"] - 6, CYAN, world=True)
                SFX["knock"].play()

        for w in self.walls:
            if not w["broken"] and dave_rect.colliderect(pygame.Rect(w["x"], w["y"], w["w"], w["h"])):
                needed = 0 if charged else (75 if w["boss"] else 35)
                if d["speed"] >= needed:
                    w["hp"] -= 1
                    if w["hp"] > 0:
                        step_w = 11 if w["boss"] else 4
                        w["w"] = max(6, w["w"] - step_w)
                        w["x"] += step_w
                        if not charged:
                            d["x"] = max(14.0, w["x"] - 42)
                            d["speed"] = 35.0
                        else:
                            d["speed"] = 100.0
                        self.score += 2
                        self.add_pizza_progress(35)
                        self.shake_frames = 10
                        self.flash_frames = 2
                        self.spawn_brick_debris(w["x"] - 6, d["y"], 10, 26, pal["wall"], count=18)
                        self.spawn_popup("CRACK!", w["x"], d["y"] - 6, GOLD, world=True)
                        SFX["chip"].play()
                    else:
                        w["broken"] = True
                        self.walls_broken += 1
                        self.score += 5 if w["boss"] else 1
                        self.add_pizza_progress(65 if w["boss"] else 40)
                        self.shake_frames = 16 if w["boss"] else 8
                        self.flash_frames = 3 if w["boss"] else 2
                        self.spawn_brick_debris(w["x"], w["y"], w["w"], w["h"], pal["wall"], count=36 if w["boss"] else 16)
                        self.spawn_popup(random.choice(["SMASH!", "POW!", "CRASH!"]), w["x"], d["y"] - 8, WHITE, world=True)
                        if w["boss"]:
                            if self.perfect_clear_streak and self.is_current_room_cleared():
                                self.trick_shot_unlocked = True
                            SFX["boss"].play()
                            if charged and self.gloo_charge_timer > 0:
                                self.enter_spikeball_plow()
                            else:
                                self.start_pong()
                            return
                        SFX["smash"].play()
                else:
                    push_dir = 1.0 if keys[pygame.K_LEFT] else -1.0
                    d["x"] = max(10.0, min(max_x - 4.0, d["x"] + push_dir * 14.0))
                    d["knockback_vx"] = push_dir * 2.8
                    d["speed"] = 0.0
                    d["stun"] = 14
                    self.shake_frames = 6
                    self.spawn_popup(random.choice(["BONK!", "DOINK!", "GET GOOD!", "GET WRECKED SCRUB!"]), d["x"], d["y"] - 8, PINK, world=True)
                    SFX["boing"].play()

        if self.hazard_cooldown == 0:
            for hz in self.hazards:
                if dave_rect.colliderect(pygame.Rect(hz["x"], hz["y"], hz["w"], hz["h"])):
                    self.pizza = max(0, self.pizza - 30)
                    self.hazard_cooldown = 24
                    push_dir = 1.0 if keys[pygame.K_LEFT] else -1.0
                    d["x"] = max(10.0, min(max_x - 4.0, d["x"] + push_dir * 12.0))
                    d["knockback_vx"] = push_dir * 2.4
                    d["speed"] = 0.0
                    d["stun"] = 12
                    self.shake_frames = 6
                    self.spawn_brick_debris(hz["x"], hz["y"], hz["w"], hz["h"], STEEL_GRAY, count=8)
                    self.spawn_popup(random.choice(["ZAP!", "GET GOOD!"]), d["x"], d["y"] - 8, CYAN, world=True)
                    SFX["bonk"].play()
                    break

        if self.room_effect == "FIRE" and not charged and self.hazard_cooldown == 0:
            for fp in self.fire_patches:
                if dave_rect.colliderect(pygame.Rect(fp["x"], fp["y"], fp["w"], fp["h"])):
                    self.pizza = max(0, self.pizza - 25)
                    self.hazard_cooldown = 22
                    push_dir = 1.0 if keys[pygame.K_LEFT] else -1.0
                    d["x"] = max(10.0, min(max_x - 4.0, d["x"] + push_dir * 12.0))
                    d["knockback_vx"] = push_dir * 2.4
                    d["speed"] = 0.0
                    d["stun"] = 10
                    self.shake_frames = 5
                    self.spawn_brick_debris(fp["x"], fp["y"], fp["w"], fp["h"], (232, 72, 32), count=10)
                    self.spawn_popup("HOT!", d["x"], d["y"] - 8, GOLD, world=True)
                    SFX["bonk"].play()
                    break

        if (self.has_right_stairs and d["x"] >= TOTAL_SPAN - 6) or (not self.has_right_stairs and d["x"] <= -STAIR_LEN + 6):
            self.advance_stage_or_spikeball(charged)

    # ----------------------------------------------------------
    # Pong / Spikeball Helpers & Update
    # ----------------------------------------------------------
    def p1_paddle_width(self):
        return 34 if self.pong.get("wide_timer", 0) > 0 else 24

    def spawn_court_gem(self):
        self.pong["gem"] = {
            "x": float(random.randint(24, 130)),
            "y": float(random.randint(106, 146)),
            "kind": random.choice(["WIDE", "MAGNET"]),
            "ttl": 420,
        }

    def spawn_effect_icon(self):
        while True:
            ix = float(random.randint(20, 134))
            iy = float(random.randint(36, 144))
            if not pygame.Rect(int(ix), int(iy), 7, 7).colliderect(NET_SOLID_RECT):
                break
        self.pong["effect_icon"] = {
            "x": ix,
            "y": iy,
            "kind": random.choice(["WIND_LEFT", "WIND_RIGHT", "SMOKE"]),
            "ttl": 420,
        }

    def release_p1_serves(self, move_x=0, move_y=0):
        mult = DIFF_SPEEDS[self.diff]
        served_any = False
        for b in self.pong["balls"]:
            if b["holder"] == "p1":
                b["holder"] = None
                b["bx"] = self.pong["p1_x"] + (self.p1_paddle_width() // 2) - 2
                b["by"] = self.pong["p1_y"] - 5.0
                target_x = NET_CX + (move_x * 8.0) + random.uniform(-8.0, 8.0)
                target_y = NET_CY + (move_y * 3.0) + random.uniform(-3.0, 3.0)
                ang = math.atan2(target_y - b["by"], target_x - b["bx"])
                spd = random.uniform(1.15, 1.65) * mult
                b.update({
                    "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                    "net_hits": 0, "last_touch": "p1", "serve_needs_net": True,
                    "bounced_away": False, "return_window": 0, "trap_frames": 0, "cpu_cooldown": 18,
                })
                served_any = True
        if served_any:
            SFX["serve"].play()

    def reset_ball_for_next_rally(self, b, next_server="p1"):
        b.update({
            "holder": next_server,
            "hold_timer": 240 if next_server == "p1" else 95,
            "x_offset": (14.0 if b["trick"] else 8.0) if next_server == "p1" else 10.0,
            "net_hits": 0, "last_touch": None, "serve_needs_net": True,
            "bounced_away": False, "return_window": 0, "trap_frames": 0, "cpu_cooldown": 0,
        })

    def reset_ball_after_point(self, b, scorer):
        p = self.pong
        if scorer == "p1":
            p["p1"] += 1
            self.score += 5 if b["trick"] else 3
            self.spawn_popup("NICE!", b["bx"], b["by"], GREEN, world=False)
            SFX["score"].play()
            self.reset_ball_for_next_rally(b, "p1")
        else:
            p["cpu"] += 1
            self.spawn_popup(random.choice(["OOF!", "GET GOOD!", "GET WRECKED SCRUB!"]), b["bx"], b["by"], PINK, world=False)
            SFX["bonk"].play()
            self.reset_ball_for_next_rally(b, "cpu")

    def push_paddle_around_net(self, px, py, pw, ph, net_rect, prev_x, prev_y):
        p_rect = pygame.Rect(int(px), int(py), pw, ph)
        if not p_rect.colliderect(net_rect):
            return px, py
        overlaps = [
            ((px + pw) - net_rect.left, float(net_rect.left - pw), py),
            (net_rect.right - px, float(net_rect.right), py),
            ((py + ph) - net_rect.top, px, float(net_rect.top - ph)),
            (net_rect.bottom - py, px, float(net_rect.bottom)),
        ]
        _, px, py = min(overlaps, key=lambda item: item[0])
        if pygame.Rect(int(px), int(py), pw, ph).colliderect(net_rect):
            return prev_x, prev_y
        return px, py

    def update_pong_rampage(self, p, mult):
        d = self.dave
        destruction = self.walls_broken + self.coworkers_knocked
        d["x"] += min(4.8, 2.6 + (destruction * 0.05)) * mult
        self.shake_frames = 3
        if self.frame % 6 == 0:
            SFX["fast"].play()

        dave_rect = pygame.Rect(int(d["x"]), int(d["y"]), 10, 26)
        if not p["net_broken"] and dave_rect.colliderect(NET_RIM_RECT):
            p["net_broken"] = True
            self.flash_frames = 3
            self.score += 5 + (destruction // 5)
            self.spawn_brick_debris(68, 84, 24, 16, WHITE, count=min(40, 18 + destruction))
            self.spawn_popup("EXCUSE ME!", 52, 72, GOLD, world=False)
            SFX["smash"].play()

        for b in p["balls"]:
            if b["holder"] is None and dave_rect.colliderect(pygame.Rect(int(b["bx"]), int(b["by"]), 4, 4)):
                b["vx"] = (3.4 + min(1.5, destruction * 0.04)) * mult
                b["vy"] = random.uniform(-3.0, 3.0) * mult
                self.spawn_brick_debris(b["bx"], b["by"], 4, 4, GOLD, count=10)
                SFX["chip"].play()

        if p.get("gem") is not None and dave_rect.colliderect(pygame.Rect(int(p["gem"]["x"]), int(p["gem"]["y"]), 6, 6)):
            self.spawn_brick_debris(p["gem"]["x"], p["gem"]["y"], 6, 6, CYAN, count=12)
            p["gem"] = None
            SFX["smash"].play()

        if dave_rect.colliderect(pygame.Rect(int(p["cpu_x"]), int(p["cpu_y"]), 24, 4)):
            p["cpu_x"] = max(6.0, min(130.0, p["cpu_x"] + 18.0))
            self.spawn_brick_debris(p["cpu_x"], p["cpu_y"], 24, 4, CYAN, count=8)
            SFX["knock"].play()

        if d["x"] > TIA_W + 10:
            p["rampage_active"] = False
            p["net_broken"] = False
            next_wait = max(180, 600 - (destruction * 10))
            p["rampage_timer"] = random.randint(next_wait, next_wait + 180)
            for b in p["balls"]:
                self.reset_ball_for_next_rally(b, "p1")

    def update_pong_plow(self, p, keys, mult):
        d = self.dave
        d["speed"] = 100.0
        d["facing"] = 1
        if keys[pygame.K_UP] and d["y"] > 26:
            d["y"] -= 2.3 * mult
        if keys[pygame.K_DOWN] and d["y"] < 134:
            d["y"] += 2.3 * mult
        d["x"] += 2.6 * mult
        if self.frame % 8 == 0:
            SFX["fast"].play()

        dave_rect = pygame.Rect(int(d["x"]), int(d["y"]), 8, 26)
        if dave_rect.colliderect(NET_RIM_RECT):
            self.score += 1
            self.shake_frames = 6
            self.spawn_brick_debris(NET_CX, NET_CY, 24, 12, WHITE, count=10)
            SFX["chip"].play()

        for b in p["balls"]:
            b["holder"] = None
            if dave_rect.colliderect(pygame.Rect(int(b["bx"]), int(b["by"]), 4, 4)):
                ang = random.uniform(-0.75, 0.75)
                spd = random.uniform(1.75, 2.45) * mult
                b.update({"vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd, "last_touch": "p1", "serve_needs_net": False})
                self.score += 2
                self.shake_frames = 5
                self.spawn_brick_debris(b["bx"], b["by"], 4, 4, GOLD, count=8)
                SFX["smash"].play()

        if d["x"] > TIA_W - 6:
            self.start_pong()

    def update_pong(self, keys, mult):
        p = self.pong
        if p.get("magnet_timer", 0) > 0:
            p["magnet_timer"] -= 1
        if p.get("wide_timer", 0) > 0:
            p["wide_timer"] -= 1

        if p.get("effect_timer", 0) > 0:
            p["effect_timer"] -= 1
            if p["effect_timer"] <= 0:
                p["court_effect"] = "NONE"

        if p.get("effect_icon") is None:
            p["effect_icon_respawn"] = p.get("effect_icon_respawn", 120) - 1
            if p["effect_icon_respawn"] <= 0:
                self.spawn_effect_icon()
                p["effect_icon_respawn"] = random.randint(220, 340)
        else:
            p["effect_icon"]["ttl"] -= 1
            if p["effect_icon"]["ttl"] <= 0:
                p["effect_icon"] = None

        if p.get("gem") is None:
            p["gem_respawn"] = p.get("gem_respawn", 150) - 1
            if p["gem_respawn"] <= 0:
                self.spawn_court_gem()
                p["gem_respawn"] = 360
        else:
            p["gem"]["ttl"] -= 1
            if p["gem"]["ttl"] <= 0:
                p["gem"] = None

        if not p["rampage_active"] and p["rampage_warn"] == 0:
            if (p["p1"] + p["cpu"]) >= 2:
                p["rampage_timer"] -= 1
                if p["rampage_timer"] <= 0:
                    p["rampage_warn"] = 35
                    self.shake_frames = 10
                    SFX["bonk"].play()
        elif p["rampage_warn"] > 0:
            p["rampage_warn"] -= 1
            if p["rampage_warn"] == 0:
                p["rampage_active"] = True
                self.dave.update({"x": -12.0, "y": float(random.randint(60, 100)), "speed": 100.0, "facing": 1})
                SFX["boss"].play()
        elif p["rampage_active"]:
            self.update_pong_rampage(p, mult)
            return

        if self.court_plow_active and self.gloo_charge_timer > 0:
            self.update_pong_plow(p, keys, mult)
            return

        p1_move_x = 0
        p1_move_y = 0
        p1_w = self.p1_paddle_width()
        prev_p1_x, prev_p1_y = p["p1_x"], p["p1_y"]
        prev_cpu_x, prev_cpu_y = p["cpu_x"], p["cpu_y"]

        if keys[pygame.K_LEFT] and p["p1_x"] > 6:
            p["p1_x"] -= 2.8 * mult
            p1_move_x = -1
        if keys[pygame.K_RIGHT] and p["p1_x"] < (154 - p1_w):
            p["p1_x"] += 2.8 * mult
            p1_move_x = 1
        if keys[pygame.K_UP] and p["p1_y"] > 26:
            p["p1_y"] -= 2.4 * mult
            p1_move_y = -1
        if keys[pygame.K_DOWN] and p["p1_y"] < 154:
            p["p1_y"] += 2.4 * mult
            p1_move_y = 1

        if p["court_effect"] == "WIND_RIGHT":
            p["p1_x"] = min(float(154 - p1_w), p["p1_x"] + 0.55 * mult)
        elif p["court_effect"] == "WIND_LEFT":
            p["p1_x"] = max(6.0, p["p1_x"] - 0.55 * mult)

        p["p1_x"], p["p1_y"] = self.push_paddle_around_net(p["p1_x"], p["p1_y"], p1_w, 4, NET_SOLID_RECT, prev_p1_x, prev_p1_y)

        p1_rect = pygame.Rect(int(p["p1_x"]), int(p["p1_y"]), p1_w, 4)
        if p.get("gem") is not None and p1_rect.colliderect(pygame.Rect(int(p["gem"]["x"]), int(p["gem"]["y"]), 6, 6)):
            if p["gem"]["kind"] == "WIDE":
                p["wide_timer"] = 420
            else:
                p["magnet_timer"] = 360
            self.score += 2
            self.spawn_brick_debris(p["gem"]["x"], p["gem"]["y"], 6, 6, CYAN, count=10)
            SFX["win"].play()
            p["gem"] = None

        if keys[pygame.K_SPACE]:
            if not self.trigger_gloo_spike(p1_move_x, p1_move_y):
                self.release_p1_serves(p1_move_x, p1_move_y)

        cpu_holding = [b for b in p["balls"] if b["holder"] == "cpu"]
        active_balls = [b for b in p["balls"] if b["holder"] is None]
        if cpu_holding:
            aim_x = 48.0 if (self.frame // 45) % 2 == 0 else 88.0
            if p["cpu_x"] < aim_x and p["cpu_x"] < 130:
                p["cpu_x"] += 0.95 * mult
            elif p["cpu_x"] > aim_x and p["cpu_x"] > 6:
                p["cpu_x"] -= 0.95 * mult
        elif active_balls:
            focus = min(active_balls, key=lambda b: math.hypot((b["bx"] + 2) - (p["cpu_x"] + 12), (b["by"] + 2) - (p["cpu_y"] + 2)))
            if focus["bounced_away"] and focus["last_touch"] == "cpu":
                target_x, target_y = (46.0 if focus["bx"] > NET_CX else 92.0), 34.0
            else:
                target_x = max(8.0, min(128.0, focus["bx"] - 10.0))
                target_y = max(26.0, min(152.0, NET_CY + (-22.0 if focus["by"] < NET_CY else 22.0)))
            if p["cpu_x"] < target_x - 2:
                p["cpu_x"] += 0.88 * mult
            elif p["cpu_x"] > target_x + 2:
                p["cpu_x"] -= 0.88 * mult
            if p["cpu_y"] < target_y - 2:
                p["cpu_y"] += 0.78 * mult
            elif p["cpu_y"] > target_y + 2:
                p["cpu_y"] -= 0.78 * mult

        p["cpu_x"], p["cpu_y"] = self.push_paddle_around_net(p["cpu_x"], p["cpu_y"], 24, 4, NET_SOLID_RECT, prev_cpu_x, prev_cpu_y)

        if p.get("effect_icon") is not None:
            icon = p["effect_icon"]
            icon_rect = pygame.Rect(int(icon["x"]), int(icon["y"]), 7, 7)
            cpu_rect = pygame.Rect(int(p["cpu_x"]), int(p["cpu_y"]), 24, 4)
            if p1_rect.colliderect(icon_rect) or cpu_rect.colliderect(icon_rect):
                p["court_effect"] = icon["kind"]
                p["effect_timer"] = 300
                self.spawn_brick_debris(icon["x"], icon["y"], 7, 7, GOLD, count=10)
                self.spawn_popup(icon["kind"][:5], icon["x"], icon["y"] - 6, GOLD, world=False)
                SFX["serve"].play()
                p["effect_icon"] = None

        for b in p["balls"]:
            self.update_pong_ball(b, p, p1_w, p1_move_x, p1_move_y, mult)

        if p["p1"] >= PONG_WIN_SCORE:
            self.trigger_victory()
        elif p["cpu"] >= PONG_WIN_SCORE:
            self.trigger_game_over("DEFEATED IN SPIKEBALL")

    def update_pong_ball(self, b, p, p1_w, p1_move_x, p1_move_y, mult):
        if b["cpu_cooldown"] > 0:
            b["cpu_cooldown"] -= 1

        if b["holder"] == "p1":
            b["bx"] = p["p1_x"] + b["x_offset"]
            b["by"] = p["p1_y"] - 5.0
            b["hold_timer"] -= 1
            if b["hold_timer"] <= 0:
                self.release_p1_serves(p1_move_x, p1_move_y)
            return

        if b["holder"] == "cpu":
            b["bx"] = p["cpu_x"] + b["x_offset"]
            b["by"] = p["cpu_y"] + 5.0
            b["hold_timer"] -= 1
            if b["hold_timer"] <= 0:
                b["holder"] = None
                b["bx"] = p["cpu_x"] + 10.0
                b["by"] = min(74.0, p["cpu_y"] + 6.0)
                ang = math.atan2((NET_CY + random.uniform(-4.0, 4.0)) - b["by"], (NET_CX + random.uniform(-11.0, 11.0)) - b["bx"])
                spd = random.uniform(1.1, 1.55) * mult
                b.update({
                    "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                    "net_hits": 0, "last_touch": "cpu", "serve_needs_net": True,
                    "bounced_away": False, "return_window": 0, "trap_frames": 0, "cpu_cooldown": 26,
                })
                SFX["serve"].play()
            return

        if p.get("magnet_timer", 0) > 0 and b["by"] > 96.0 and b["vy"] > 0:
            pad_cx = p["p1_x"] + (p1_w * 0.5)
            b["vx"] += max(-0.08, min(0.08, (pad_cx - (b["bx"] + 2)) * 0.004))

        # Permanent net gravity pull
        dx = NET_CX - (b["bx"] + 2)
        dy = NET_CY - (b["by"] + 2)
        dist = math.hypot(dx, dy)
        if 10 < dist < 52:
            b["vx"] += (dx / dist) * 0.018 * mult
            b["vy"] += (dy / dist) * 0.018 * mult

        ce = p.get("court_effect", "NONE")
        if ce == "WIND_RIGHT":
            b["vx"] += 0.024 * mult
        elif ce == "WIND_LEFT":
            b["vx"] -= 0.024 * mult

        prev_bx, prev_by = b["bx"], b["by"]
        b["bx"] += b["vx"]
        b["by"] += b["vy"]

        if b["bx"] < 4:
            b["bx"], b["vx"] = 4.0, abs(b["vx"]) * 0.95
            SFX["net"].play()
        elif b["bx"] > 152:
            b["bx"], b["vx"] = 152.0, -abs(b["vx"]) * 0.95
            SFX["net"].play()

        if b["by"] < 22 or b["by"] > 158:
            if b["last_touch"] in ("p1", "cpu"):
                if b["serve_needs_net"] or not b["bounced_away"]:
                    self.reset_ball_after_point(b, "cpu" if b["last_touch"] == "p1" else "p1")
                else:
                    self.reset_ball_after_point(b, b["last_touch"])
            else:
                SFX["bonk"].play()
                self.reset_ball_for_next_rally(b, "cpu")
            return

        if b["bounced_away"]:
            b["return_window"] -= 1
            if b["return_window"] <= 0 and b["last_touch"] in ("p1", "cpu"):
                self.reset_ball_after_point(b, b["last_touch"])
                return

        ball_rect = pygame.Rect(int(b["bx"]), int(b["by"]), 4, 4)
        if ball_rect.colliderect(NET_RIM_RECT):
            b["trap_frames"] += 1
            if b["trap_frames"] > 16:
                send_to_cpu = (b["last_touch"] == "p1")
                away_y = random.uniform(38.0, 72.0) if send_to_cpu else random.uniform(112.0, 146.0)
                ang = math.atan2(away_y - NET_CY, random.uniform(28.0, 132.0) - NET_CX)
                spd = random.uniform(1.15, 1.85) * mult
                b.update({
                    "bx": NET_CX + math.cos(ang) * 24.0, "by": NET_CY + math.sin(ang) * 18.0,
                    "vx": math.cos(ang) * spd, "vy": math.sin(ang) * spd,
                    "serve_needs_net": False, "bounced_away": True,
                    "return_window": random.randint(72, 108), "trap_frames": 0,
                    "cpu_cooldown": 14 if send_to_cpu else 30,
                })
                SFX["boing"].play()
                return
        else:
            b["trap_frames"] = max(0, b["trap_frames"] - 1)

        max_spd = 2.45 * mult
        ball_rect = pygame.Rect(int(b["bx"]), int(b["by"]), 4, 4)

        if ball_rect.colliderect(NET_DECK_RECT):
            send_to_cpu = (b["last_touch"] == "p1")
            net_offset = ((b["bx"] + 2) - NET_CX) / 16.0
            base_spd = 1.42 * mult * random.uniform(0.85, 1.25)
            rebound_ang = (-math.pi / 2.0 if send_to_cpu else math.pi / 2.0) + net_offset * 0.55 + random.uniform(-0.58, 0.58)
            b["by"] = 79.0 if send_to_cpu else 101.0
            b["vx"] = max(-max_spd, min(max_spd, math.cos(rebound_ang) * base_spd))
            b["vy"] = max(-max_spd, min(max_spd, math.sin(rebound_ang) * base_spd))
            if abs(b["vy"]) < 0.72 * mult:
                b["vy"] = (-1.05 if send_to_cpu else 1.05) * mult
            b["net_hits"] += 1
            b["serve_needs_net"] = False
            b["bounced_away"] = True
            b["return_window"] = random.randint(72, 108)
            b["cpu_cooldown"] = 14 if send_to_cpu else 32
            self.spawn_brick_debris(b["bx"], b["by"], 4, 4, GOLD if b["trick"] else WHITE, count=6)
            SFX["net"].play()
            if b["net_hits"] >= 2 and b["last_touch"] in ("p1", "cpu"):
                self.reset_ball_after_point(b, b["last_touch"])
                return
        elif ball_rect.colliderect(NET_RIM_RECT):
            send_to_cpu = (b["last_touch"] == "p1")
            dx = (b["bx"] + 2) - NET_CX
            rim_ang = (-math.pi / 2.0 if send_to_cpu else math.pi / 2.0) + (dx / 18.0) * 0.5 + random.uniform(-0.35, 0.35)
            rim_spd = random.uniform(1.15, 1.8) * mult
            b["vx"] = max(-max_spd, min(max_spd, math.cos(rim_ang) * rim_spd))
            b["vy"] = max(-max_spd, min(max_spd, math.sin(rim_ang) * rim_spd))
            if abs(b["vy"]) < 0.72 * mult:
                b["vy"] = (-1.05 if send_to_cpu else 1.05) * mult
            b["by"] = 78.0 if send_to_cpu else 102.0
            b["serve_needs_net"] = False
            b["bounced_away"] = True
            b["return_window"] = random.randint(72, 108)
            b["cpu_cooldown"] = 14 if send_to_cpu else 30
            SFX["boing"].play()

        p1_rect = pygame.Rect(int(p["p1_x"]), int(p["p1_y"]), p1_w, 4)
        if not (b["serve_needs_net"] and b["last_touch"] == "p1") and ball_rect.colliderect(p1_rect):
            hit_pos = ((b["bx"] + 2) - (p["p1_x"] + p1_w * 0.5)) / (p1_w * 0.5)
            target_x = NET_CX + hit_pos * 22.0 + p1_move_x * 12.0 + random.uniform(-12.0, 12.0)
            target_y = NET_CY + p1_move_y * 8.0 + random.uniform(-8.0, 8.0)
            ang = math.atan2(target_y - (b["by"] + 2), target_x - (b["bx"] + 2))
            hit_spd = random.uniform(1.25, 1.95) * mult
            b["vx"] = max(-max_spd, min(max_spd, math.cos(ang) * hit_spd))
            b["vy"] = max(-max_spd, min(max_spd, math.sin(ang) * hit_spd))
            if abs(b["vy"]) < 0.8 * mult:
                b["vy"] = (-1.35 if b["by"] > NET_CY else 1.35) * mult
            b["by"] = float(p["p1_y"] - 5) if b["vy"] < 0 else float(p["p1_y"] + 5)
            b.update({"net_hits": 0, "last_touch": "p1", "serve_needs_net": False, "bounced_away": False, "return_window": 0, "cpu_cooldown": 12})
            SFX["paddle"].play()

        cpu_rect = pygame.Rect(int(p["cpu_x"]), int(p["cpu_y"]), 24, 4)
        swept_cpu_rect = pygame.Rect(
            int(min(prev_bx, b["bx"])), int(min(prev_by, b["by"])),
            max(4, int(max(prev_bx + 4, b["bx"] + 4) - min(prev_bx, b["bx"]))),
            max(4, int(max(prev_by + 4, b["by"] + 4) - min(prev_by, b["by"]))),
        )
        can_cpu_hit = (
            b["cpu_cooldown"] <= 0
            and not (b["serve_needs_net"] and b["last_touch"] == "cpu")
            and not (b["bounced_away"] and b["last_touch"] == "cpu")
        )
        if can_cpu_hit and (ball_rect.colliderect(cpu_rect) or swept_cpu_rect.colliderect(cpu_rect)):
            hit_pos = ((b["bx"] + 2) - (p["cpu_x"] + 12)) / 12.0
            ang = math.atan2((NET_CY + random.uniform(-8.0, 8.0)) - (b["by"] + 2), (NET_CX + hit_pos * 22.0 + random.uniform(-14.0, 14.0)) - (b["bx"] + 2))
            cpu_spd = random.uniform(1.15, 1.75) * mult
            b["vx"] = max(-max_spd, min(max_spd, math.cos(ang) * cpu_spd))
            b["vy"] = max(-max_spd, min(max_spd, math.sin(ang) * cpu_spd))
            if abs(b["vy"]) < 0.8 * mult:
                b["vy"] = (1.35 if b["by"] < NET_CY else -1.35) * mult
            b["by"] = float(p["cpu_y"] + 5) if b["vy"] > 0 else float(p["cpu_y"] - 5)
            b.update({"net_hits": 0, "last_touch": "cpu", "serve_needs_net": False, "bounced_away": False, "return_window": 0, "cpu_cooldown": 24})
            SFX["paddle"].play()

    # ----------------------------------------------------------
    # Rendering
    # ----------------------------------------------------------
    def draw_desk_and_pc(self, x, y, screen_on):
        sx = int(x - self.cam_x)
        if sx < -20 or sx > TIA_W + 8:
            return
        desk_col, case_col = (92, 56, 32), (140, 136, 124)
        pygame.draw.rect(self.tia, desk_col, (sx, y + 6, 16, 3))
        pygame.draw.rect(self.tia, desk_col, (sx + 1, y + 9, 2, 7))
        pygame.draw.rect(self.tia, desk_col, (sx + 13, y + 9, 2, 7))
        pygame.draw.rect(self.tia, case_col, (sx + 3, y, 8, 6))
        pygame.draw.rect(self.tia, case_col, (sx + 11, y + 4, 4, 2))
        crt_col = ((72, 200, 120) if (self.frame // 25) % 2 == 0 else (56, 168, 184)) if screen_on else (32, 44, 44)
        pygame.draw.rect(self.tia, crt_col, (sx + 4, y + 1, 6, 4))

    def draw_coworker(self, cw):
        x, y = int(cw["x"] - self.cam_x), int(cw["y"])
        if x < -24 or x > TIA_W + 12:
            return
        if not cw["knocked"]:
            stride = int(math.sin(self.frame * 0.25 + cw["x"] * 0.1) * 2)
            arm_swing = int(math.sin(self.frame * 0.25 + cw["x"] * 0.1) * 2)
            pygame.draw.rect(self.tia, DAVE_SKIN, (x + 1, y, 5, 5))
            pygame.draw.rect(self.tia, cw["shirt"], (x, y + 5, 7, 10))
            pygame.draw.rect(self.tia, DAVE_SKIN, (x - 1 - arm_swing, y + 6, 2, 7))
            pygame.draw.rect(self.tia, DAVE_SKIN, (x + 6 + arm_swing, y + 6, 2, 7))
            pygame.draw.rect(self.tia, (64, 64, 80), (x + 1 + stride, y + 15, 2, 9))
            pygame.draw.rect(self.tia, (64, 64, 80), (x + 4 - stride, y + 15, 2, 9))
        else:
            floor_y = y + 18
            pygame.draw.rect(self.tia, (64, 64, 80), (x - 4, floor_y + 1, 8, 4))
            pygame.draw.rect(self.tia, cw["shirt"], (x + 4, floor_y, 9, 5))
            pygame.draw.rect(self.tia, DAVE_SKIN, (x + 13, floor_y + 1, 5, 4))
            pygame.draw.rect(self.tia, DAVE_SKIN, (x + 6, floor_y - 2, 5, 2))

    def draw_tall_dave(self, screen_x=None):
        d = self.dave
        x = int(d["x"] - self.cam_x) if screen_x is None else int(screen_x)
        y = int(d["y"]) - 4

        if d["stun"] > 0:
            # Squished accordion Dave + feet + dizzy stars
            pygame.draw.rect(self.tia, DAVE_SKIN,  (x + 2, y + 11, 4, 4))
            pygame.draw.rect(self.tia, DAVE_SHIRT, (x + 1, y + 15, 6, 6))
            pygame.draw.rect(self.tia, DAVE_PANTS, (x + 1, y + 21, 2, 5))
            pygame.draw.rect(self.tia, DAVE_PANTS, (x + 5, y + 21, 2, 5))
            pygame.draw.rect(self.tia, WHITE,      (x + 0, y + 26, 3, 2))
            pygame.draw.rect(self.tia, WHITE,      (x + 5, y + 26, 3, 2))
            orbit = int(math.sin(self.frame * 0.35) * 5)
            pygame.draw.rect(self.tia, GOLD,  (x + 3 + orbit, y + 4, 2, 2))
            pygame.draw.rect(self.tia, WHITE, (x + 3 - orbit, y + 5, 2, 2))
            return

        charged = self.gloo_charge_timer > 0
        facing = 1 if d.get("facing", 1) >= 0 else -1
        is_sprinting = d["speed"] >= 65 or charged or d.get("slip", 0) > 0
        moving = d["speed"] > 5 or is_sprinting

        lean = (2 * facing) if is_sprinting else 0
        shirt_col = GOLD if (charged and (self.frame // 4) % 2 == 0) else DAVE_SHIRT

        head_x = x + 2 + lean
        torso_x = x + 2 + lean

        # Tall, narrow lanky head + short nose
        pygame.draw.rect(self.tia, DAVE_SKIN, (head_x, y, 4, 6))
        nose_x = (head_x + 4) if facing == 1 else (head_x - 2)
        pygame.draw.rect(self.tia, DAVE_SKIN, (nose_x, y + 2, 2, 2))

        # Long slim torso
        pygame.draw.rect(self.tia, shirt_col, (torso_x, y + 6, 4, 11))

        # Long elbow-bent running arms (pumping back and forth without trailing afterimage bars)
        phase = self.frame * (0.48 if is_sprinting else 0.34)
        for sign in (-1, 1):
            swing = int(math.sin(phase) * (5 if moving else 1)) * sign
            shoulder_x = torso_x + (3 if sign > 0 else 0)
            shoulder_y = y + 7
            elbow_x = shoulder_x + swing
            elbow_y = shoulder_y + 5
            hand_x = elbow_x + facing * (3 if moving else 1)
            hand_y = elbow_y - (2 if swing * facing > 0 else 1)
            pygame.draw.line(self.tia, DAVE_SKIN, (shoulder_x, shoulder_y), (elbow_x, elbow_y), 2)
            pygame.draw.line(self.tia, DAVE_SKIN, (elbow_x, elbow_y), (hand_x, hand_y), 2)
            pygame.draw.rect(self.tia, DAVE_SKIN, (hand_x - 1, hand_y - 1, 2, 2))

        # Long lanky legs with feet
        hip_y = y + 17
        hip_cx = torso_x + 2
        foot_y_base = y + 28
        for idx, sign in enumerate((-1, 1)):
            leg_phase = phase + (0 if idx == 0 else math.pi)
            foot_dx = int(math.sin(leg_phase) * (5 if moving else 0))
            foot_lift = max(0, int(-math.cos(leg_phase) * (3 if moving else 0)))
            knee_x = hip_cx + foot_dx // 2 + facing
            knee_y = hip_y + 5 - foot_lift // 2
            foot_x = hip_cx + foot_dx
            foot_y = foot_y_base - foot_lift

            pygame.draw.line(self.tia, DAVE_PANTS, (hip_cx, hip_y), (knee_x, knee_y), 2)
            pygame.draw.line(self.tia, DAVE_PANTS, (knee_x, knee_y), (foot_x, foot_y), 2)

            shoe_x = foot_x if facing == 1 else (foot_x - 2)
            pygame.draw.rect(self.tia, WHITE, (shoe_x, foot_y, 3, 2))

    def draw_spike_player(self, cx, cy, is_p1, wide_active=False, magnet_active=False, spike_active=False):
        x = int(cx + 8)
        y = int(cy - 8)
        shirt_col = GOLD if spike_active else (DAVE_SHIRT if is_p1 else PINK)
        pants_col = DAVE_PANTS if is_p1 else (72, 112, 184)
        dir_y = -1 if is_p1 else 1
        reach = 5 if wide_active else 3
        pump = int(math.sin(self.frame * 0.35 + (0 if is_p1 else 1.5)) * 2)

        if magnet_active:
            pygame.draw.rect(self.tia, CYAN, (x - 4, y - 2, 16, 20), 1)

        # Head
        pygame.draw.rect(self.tia, DAVE_SKIN, (x + 2, y, 4, 4))
        # Torso
        pygame.draw.rect(self.tia, shirt_col, (x + 1, y + 4, 6, 6))
        # Arms reaching toward the net/ball
        pygame.draw.rect(self.tia, DAVE_SKIN, (x - 1, y + 5 + dir_y * (reach // 2) + pump, 2, reach))
        pygame.draw.rect(self.tia, DAVE_SKIN, (x + 7, y + 5 + dir_y * (reach // 2) - pump, 2, reach))
        # Legs + feet
        stride = int(math.sin(self.frame * 0.35) * 2)
        pygame.draw.rect(self.tia, pants_col, (x + 1, y + 10, 2, 5 + stride))
        pygame.draw.rect(self.tia, pants_col, (x + 5, y + 10, 2, 5 - stride))
        pygame.draw.rect(self.tia, WHITE, (x + 1, y + 15 + stride, 2, 2))
        pygame.draw.rect(self.tia, WHITE, (x + 5, y + 15 - stride, 2, 2))

    def render_popups(self):
        for pop in self.popups:
            px = int(pop["x"] - (self.cam_x if pop["world"] else 0))
            py = int(pop["y"])
            text_w = len(pop["text"]) * 4
            px = max(2, min(TIA_W - text_w - 2, px))
            draw_atari_text(self.tia, pop["text"], px, py, pop["color"], scale=1)

    def render(self):
        self.tia.fill(BLACK)
        if self.scene == "SPLASH":
            self.render_splash()
        elif self.scene == "BRICK":
            self.render_brick_room()
        elif self.scene == "PONG":
            self.render_pong()
        elif self.scene == "GAMEOVER":
            self.render_gameover()
        elif self.scene == "WIN":
            self.render_win()
        elif self.scene == "GLOOWALL":
            self.render_gloowall()

        shake_x = random.randint(-6, 6) if self.shake_frames > 0 else 0
        shake_y = random.randint(-4, 4) if self.shake_frames > 0 else 0
        self.window.fill(BLACK)
        self.window.blit(pygame.transform.scale(self.tia, (SCREEN_W, SCREEN_H)), (shake_x, shake_y))
        self.window.blit(self.scanlines, (0, 0))
        self.window.blit(self.vignette, (0, 0))
        self.render_bezel()
        pygame.display.flip()

    def render_splash(self):
        bars = [(216,64,32), (232,152,32), (216,216,48), (64,184,64), (56,120,216), (152,64,200)]
        for i in range(6):
            col = bars[(i + self.frame // 6) % len(bars)]
            pygame.draw.rect(self.tia, col, (0, 14 + i * 4, 160, 3))
            pygame.draw.rect(self.tia, col, (0, 134 + i * 4, 160, 3))
        draw_atari_text(self.tia, "HEAD THROUGH", 0, 44, WHITE, scale=2, center=True)
        draw_atari_text(self.tia, "A BRICK WALL", 0, 60, GOLD, scale=2, center=True)
        draw_atari_text(self.tia, "SLAPSTICK EDITION", 0, 76, PINK, scale=1, center=True)
        draw_atari_text(self.tia, "MADE BY", 0, 92, CYAN, scale=1, center=True)
        draw_atari_text(self.tia, "9THDAYSOFTWARE", 0, 104, GREEN, scale=2, center=True)
        draw_atari_text(self.tia, "RIP PROJECT GLOO", 0, 166, CYAN, scale=1, center=True)
        if (self.frame // 20) % 2 == 0:
            draw_atari_text(self.tia, "PRESS ENTER OR Q TO QUIT", 0, 178, WHITE, scale=1, center=True)

    def render_brick_room(self):
        pal = self.room_palette()
        charged = self.gloo_charge_timer > 0
        charges = self.held_charges()
        ready = (charges > 0 and not charged)
        self.tia.fill(pal["bg"])
        pygame.draw.rect(self.tia, pal["trim"], (0, 20, 160, 5))
        pygame.draw.rect(self.tia, pal["trim"], (0, 160, 160, 6))

        wall_x = int((ROOM_LEN if not self.has_right_stairs else -6) - self.cam_x)
        if -8 <= wall_x <= TIA_W + 8:
            pygame.draw.rect(self.tia, pal["trim"], (wall_x, 25, 6, 135))

        for dx, dy, col in ((self.door_entry_x, self.door_entry_y, GOLD), (self.door_exit_x, self.door_exit_y, GREEN)):
            sx = int(dx - self.cam_x)
            if -12 <= sx <= TIA_W + 12:
                pygame.draw.rect(self.tia, WOOD_LIGHT, (sx, int(dy), 8, 28))
                pygame.draw.rect(self.tia, col, (sx, int(dy), 8, 28), 1)

        st = self.exterior_stairs
        sx0, sx1 = int(st["x_left"] - self.cam_x), int(st["x_right"] - self.cam_x)
        if sx1 >= -16 and sx0 <= TIA_W + 16:
            pygame.draw.rect(self.tia, (14, 10, 28), (max(0, sx0), 25, max(0, min(TIA_W, sx1) - max(0, sx0)), 135))
            border_x, outer_x = (sx0, sx1) if self.has_right_stairs else (sx1, sx0)
            pygame.draw.line(self.tia, GOLD, (border_x, 25), (border_x, 160), 1)
            pygame.draw.line(self.tia, pal["trim"], (outer_x, 25), (outer_x, 160), 2)
            step_h = (st["y_bottom"] - st["y_top"]) / st["steps"]
            step_w = max(12, sx1 - sx0) / st["steps"]
            for i in range(st["steps"]):
                rx = int(sx0 + i * step_w) if self.has_right_stairs else int(sx1 - (i + 1) * step_w)
                ry = int(st["y_top"] + i * step_h) + 22
                pygame.draw.rect(self.tia, GOLD, (rx, ry, int(step_w) + 1, 3))

        for gx in range(16, TOTAL_SPAN, 32):
            sx = int(gx - self.cam_x)
            if 0 <= sx < TIA_W:
                pygame.draw.rect(self.tia, pal["trim"], (sx, 161, 4, 2))

        for desk in self.desks:
            self.draw_desk_and_pc(desk["x"], desk["y"], desk["screen_on"])

        draw_atari_text(self.tia, f"{self.score:04d}", 6, 6, GOLD, scale=2)
        draw_atari_text(self.tia, f"R{self.room + 1}/{STAGE_COUNT}", 52, 8, CYAN, scale=1)
        draw_atari_text(self.tia, format_clock(self.time_left), 78, 8, WHITE, scale=1)
        pygame.draw.rect(self.tia, (40, 40, 40), (104, 7, 50, 7))
        spd_col = GOLD if charged else ((255, 50, 50) if self.dave["speed"] >= 90 else (GOLD if self.dave["speed"] >= 50 else GREEN))
        pygame.draw.rect(self.tia, spd_col, (104, 7, int((self.dave["speed"] / 100.0) * 50), 7))

        if charged:
            draw_atari_text(self.tia, f"GLOO CHARGE! x{charges}", 6, 14, GOLD, scale=1)
        elif ready and (self.frame // 10) % 2 == 0:
            draw_atari_text(self.tia, f"SPACE: CHARGE x{charges}", 6, 14, GREEN, scale=1)
        elif self.has_right_stairs and self.dave["x"] >= ROOM_LEN - 8:
            draw_atari_text(self.tia, "STAIRS DOWN ->", 6, 14, CYAN, scale=1)
        elif (not self.has_right_stairs) and self.dave["x"] <= 8:
            draw_atari_text(self.tia, "<- STAIRS DOWN", 6, 14, CYAN, scale=1)
        elif self.perfect_clear_streak and self.is_current_room_cleared():
            draw_atari_text(self.tia, "100% CLEAR!", 6, 14, GREEN, scale=1)
        elif self.room_effect == "WIND_RIGHT":
            draw_atari_text(self.tia, "WIND >>>", 6, 14, CYAN, scale=1)
        elif self.room_effect == "WIND_LEFT":
            draw_atari_text(self.tia, "<<< WIND", 6, 14, CYAN, scale=1)
        elif self.room_effect == "MAGNETIC":
            draw_atari_text(self.tia, "MAGNETIC FIELD!", 6, 14, PINK, scale=1)
        elif self.room_effect == "FIRE":
            draw_atari_text(self.tia, "FLOOR IS FIRE!", 6, 14, (232, 72, 32), scale=1)

        for w in self.walls:
            if not w["broken"]:
                wx = int(w["x"] - self.cam_x)
                if wx + w["w"] >= -10 and wx <= TIA_W + 10:
                    pygame.draw.rect(self.tia, pal["wall"], (wx, w["y"], w["w"], w["h"]))
                    for sy in range(w["y"] + 4, w["y"] + w["h"], 6):
                        pygame.draw.line(self.tia, pal["bg"], (wx, sy), (wx + w["w"], sy))
                    if w["boss"]:
                        for vx in range(wx + 11, wx + w["w"], 11):
                            pygame.draw.line(self.tia, BLACK, (vx, w["y"]), (vx, w["y"] + w["h"]))
                        draw_atari_text(self.tia, f"HP:{w['hp']}", max(2, wx + 2), 13, GOLD, scale=1)

        for hz in self.hazards:
            hx = int(hz["x"] - self.cam_x)
            if hx + hz["w"] >= -10 and hx <= TIA_W + 10:
                pygame.draw.rect(self.tia, STEEL_GRAY, (hx, hz["y"], hz["w"], hz["h"]))
                pygame.draw.rect(self.tia, WHITE, (hx + 1, hz["y"] + 1, 2, hz["h"] - 2))
                pygame.draw.rect(self.tia, BLACK, (hx, hz["y"], hz["w"], hz["h"]), 1)

        for bn in self.bananas:
            if not bn["used"]:
                bx = int(bn["x"] - self.cam_x)
                if -8 <= bx <= TIA_W + 8:
                    pygame.draw.rect(self.tia, GOLD, (bx, bn["y"] + 20, 6, 3))
                    pygame.draw.rect(self.tia, GOLD, (bx + 2, bn["y"] + 18, 2, 2))

        if self.room_effect in ("WIND_RIGHT", "WIND_LEFT"):
            wind_dir = 1 if self.room_effect == "WIND_RIGHT" else -1
            for i in range(16):
                wx = (i * 23 + self.frame * 5 * wind_dir) % TIA_W
                wy = 28 + (i * 17) % 128
                pygame.draw.line(self.tia, CYAN, (wx, wy), (wx + 10 * wind_dir, wy), 1)
        elif self.room_effect == "MAGNETIC" and (self.frame // 6) % 2 == 0:
            for hz in self.hazards:
                hx = int(hz["x"] - self.cam_x)
                if -12 <= hx <= TIA_W + 12:
                    pygame.draw.rect(self.tia, PINK, (hx - 3, hz["y"] - 3, hz["w"] + 6, hz["h"] + 6), 1)
        elif self.room_effect == "FIRE":
            for fp in self.fire_patches:
                fx = int(fp["x"] - self.cam_x)
                if -16 <= fx <= TIA_W + 16:
                    flicker = (self.frame // 4) % 2
                    pygame.draw.rect(self.tia, (232, 72, 32), (fx, fp["y"] + 4, fp["w"], fp["h"] - 4))
                    pygame.draw.rect(self.tia, GOLD, (fx + 2 + flicker, fp["y"] + 1, fp["w"] - 4, 6))
                    pygame.draw.rect(self.tia, WHITE, (fx + 5, fp["y"] + 6, 4, 4))

        for cw in self.coworkers:
            self.draw_coworker(cw)
        self.draw_tall_dave()

        for pt in self.particles:
            px = int(pt["x"] - self.cam_x)
            if -6 <= px <= TIA_W + 6:
                pygame.draw.rect(self.tia, pt["color"], (px, int(pt["y"]), pt["w"], pt["h"]))

        if self.room_effect == "FIRE":
            for i in range(28):
                sx = int((i * 29 + self.frame * 1.1) % (TIA_W + 40)) - 20
                sy = 24 + (i * 13 + int(math.sin(self.frame * 0.06 + i) * 8)) % 126
                sw = 22 + (i % 3) * 10
                sh = 12 + (i % 2) * 8
                smoke_col = (44, 44, 52) if i % 2 == 0 else (76, 76, 86)
                pygame.draw.rect(self.tia, smoke_col, (sx, sy, sw, sh))

        self.render_popups()

        if self.flash_frames > 0:
            flash = pygame.Surface((TIA_W, TIA_H), pygame.SRCALPHA)
            flash.fill((255, 255, 255, 55))
            self.tia.blit(flash, (0, 0))

        pygame.draw.rect(self.tia, BLACK, (0, 166, 160, 26))
        bar_label = f"GLOO CHARGE ACTIVE! ({charges} SAVED)" if charged else (f"SPACE: USE CHARGE ({charges}/3)" if ready else f"GLOO METER ({charges}/3)")
        draw_atari_text(self.tia, bar_label, 0, 170, GREEN if ready else GOLD, scale=1, center=True)

        bar_x, bar_y, bar_w, bar_h = 27, 179, 105, 8
        pygame.draw.rect(self.tia, (58, 34, 16), (bar_x, bar_y, bar_w, bar_h))
        max_pizza = MAX_GLOO_CHARGES * 100
        fill_col = GOLD if charged else (GREEN if ready else (232, 72, 32))
        pygame.draw.rect(self.tia, fill_col, (bar_x, bar_y, int((min(self.pizza, max_pizza) / max_pizza) * bar_w), bar_h))
        for seg in range(1, MAX_GLOO_CHARGES):
            pygame.draw.line(self.tia, BLACK, (bar_x + seg * 35, bar_y), (bar_x + seg * 35, bar_y + bar_h), 1)
        pygame.draw.rect(self.tia, WHITE, (bar_x, bar_y, bar_w, bar_h), 1)

    def render_pong(self):
        p = self.pong
        charges = self.held_charges()
        p1_w = self.p1_paddle_width()
        ce = p.get("court_effect", "NONE")
        self.tia.fill((24, 56, 24))
        pygame.draw.rect(self.tia, (136, 216, 136), (0, 20, 4, 146))
        pygame.draw.rect(self.tia, (136, 216, 136), (156, 20, 4, 146))
        pygame.draw.rect(self.tia, (72, 128, 72), (4, 20, 152, 3))
        pygame.draw.rect(self.tia, (72, 128, 72), (4, 163, 152, 3))

        if ce in ("WIND_RIGHT", "WIND_LEFT"):
            wind_dir = 1 if ce == "WIND_RIGHT" else -1
            for i in range(14):
                wx = (i * 23 + self.frame * 5 * wind_dir) % TIA_W
                wy = 26 + (i * 19) % 132
                pygame.draw.line(self.tia, CYAN, (wx, wy), (wx + 10 * wind_dir, wy), 1)

        if not p.get("net_broken"):
            pygame.draw.ellipse(self.tia, BLACK, NET_RIM_RECT)
            pygame.draw.ellipse(self.tia, WHITE, NET_RIM_RECT, 2)
            pygame.draw.line(self.tia, (180, 220, 180), (66, 92), (94, 92), 1)
            pygame.draw.line(self.tia, (180, 220, 180), (80, 86), (80, 98), 1)
            for lx, ly in ((64, 98), (79, 100), (94, 98)):
                pygame.draw.rect(self.tia, (180, 180, 180), (lx, ly, 2, 5))

        if p.get("gem") is not None:
            gx, gy = int(p["gem"]["x"]), int(p["gem"]["y"])
            pygame.draw.rect(self.tia, CYAN if p["gem"]["kind"] == "WIDE" else PINK, (gx, gy, 6, 6))
            pygame.draw.rect(self.tia, WHITE, (gx + 2, gy + 2, 2, 2))

        if p.get("effect_icon") is not None:
            ic = p["effect_icon"]
            ix, iy = int(ic["x"]), int(ic["y"])
            is_smoke = (ic["kind"] == "SMOKE")
            ic_col = (160, 160, 175) if is_smoke else CYAN
            pygame.draw.rect(self.tia, ic_col, (ix, iy, 7, 7))
            pygame.draw.rect(self.tia, BLACK, (ix, iy, 7, 7), 1)
            draw_atari_text(self.tia, "S" if is_smoke else "W", ix + 2, iy + 1, BLACK, scale=1)

        draw_atari_text(self.tia, f"YOU:{p['p1']}", 10, 6, WHITE, scale=1)
        draw_atari_text(self.tia, format_clock(self.time_left), 0, 6, GOLD, scale=1, center=True)
        draw_atari_text(self.tia, f"CPU:{p['cpu']}", 116, 6, WHITE, scale=1)

        self.draw_spike_player(p["cpu_x"], p["cpu_y"], is_p1=False)
        self.draw_spike_player(
            p["p1_x"], p["p1_y"], is_p1=True,
            wide_active=(p.get("wide_timer", 0) > 0),
            magnet_active=(p.get("magnet_timer", 0) > 0),
            spike_active=(self.spike_boost_timer > 0),
        )

        p1_has_ball = any(b["holder"] == "p1" for b in p["balls"])
        for b in p["balls"]:
            b_col = GOLD if (b["trick"] or self.spike_boost_timer > 0) else WHITE
            pygame.draw.rect(self.tia, b_col, (int(b["bx"]), int(b["by"]), 4, 4))

        if ce == "SMOKE":
            for i in range(22):
                sx = int((i * 29 + self.frame * 1.1) % (TIA_W + 40)) - 20
                sy = 24 + (i * 15 + int(math.sin(self.frame * 0.06 + i) * 8)) % 130
                sw = 20 + (i % 3) * 8
                sh = 10 + (i % 2) * 8
                smoke_col = (44, 44, 52) if i % 2 == 0 else (76, 76, 86)
                pygame.draw.rect(self.tia, smoke_col, (sx, sy, sw, sh))

        if p.get("rampage_warn", 0) > 0 and (self.frame // 4) % 2 == 0:
            draw_atari_text(self.tia, "OH NO... DAVE!", 0, 114, (232, 72, 32), scale=1, center=True)
        elif p.get("rampage_active") or (self.court_plow_active and self.gloo_charge_timer > 0):
            self.draw_tall_dave(screen_x=self.dave["x"])
        elif charges > 0 and (self.frame // 14) % 2 == 0:
            draw_atari_text(self.tia, f"SPACE: SPIKE (X{charges})", 0, 114, GOLD, scale=1, center=True)
        elif p1_has_ball and (self.frame // 14) % 2 == 0:
            draw_atari_text(self.tia, "SPACE: SERVE TO NET", 0, 114, GOLD, scale=1, center=True)

        for pt in self.particles:
            pygame.draw.rect(self.tia, pt["color"], (int(pt["x"]), int(pt["y"]), pt["w"], pt["h"]))

        self.render_popups()

        pygame.draw.rect(self.tia, BLACK, (0, 166, 160, 26))
        if p.get("rampage_active"):
            draw_atari_text(self.tia, "DAVE WRECKING THE COURT!", 0, 169, (232, 72, 32), scale=1, center=True)
        elif self.court_plow_active and self.gloo_charge_timer > 0:
            draw_atari_text(self.tia, "GLOO CHARGE COURT PLOW!", 0, 169, GOLD, scale=1, center=True)
        elif p.get("magnet_timer", 0) > 0:
            draw_atari_text(self.tia, "MAGNET GLOVE ACTIVE!", 0, 169, CYAN, scale=1, center=True)
        elif p.get("wide_timer", 0) > 0:
            draw_atari_text(self.tia, "WIDE PADDLE ACTIVE!", 0, 169, CYAN, scale=1, center=True)
        elif ce == "WIND_RIGHT":
            draw_atari_text(self.tia, "COURT WIND >>>", 0, 169, CYAN, scale=1, center=True)
        elif ce == "WIND_LEFT":
            draw_atari_text(self.tia, "<<< COURT WIND", 0, 169, CYAN, scale=1, center=True)
        elif ce == "SMOKE":
            draw_atari_text(self.tia, "SMOKE SCREEN!", 0, 169, (180, 180, 190), scale=1, center=True)
        elif charges > 0:
            draw_atari_text(self.tia, f"SPACE: SPIKE CHARGE x{charges}", 0, 169, GOLD, scale=1, center=True)
        elif self.trick_shot_unlocked:
            draw_atari_text(self.tia, "TRICK SHOT MULTIBALL!", 0, 169, GOLD if (self.frame // 10) % 2 == 0 else CYAN, scale=1, center=True)
        else:
            draw_atari_text(self.tia, "RALLY SCORE (FIRST TO 5)", 0, 169, PINK, scale=1, center=True)
        draw_atari_text(self.tia, "SPIKEBALL", 0, 178, WHITE, scale=2, center=True)

    def render_gameover(self):
        cycle_len = 180
        quip_idx = (self.frame // cycle_len) % len(GAME_OVER_QUIPS)
        pos = self.frame % cycle_len
        fade = (pos / 30.0) if pos < 30 else (((180 - pos) / 30.0) if pos > 150 else 1.0)
        fade_color = (int(136 * fade), int(216 * fade), int(255 * fade))

        draw_atari_text(self.tia, "GET WREKED SCRUB", 0, 24, (232, 72, 32), scale=2, center=True)
        draw_atari_text(self.tia, self.loss_reason, 0, 46, WHITE, scale=1, center=True)
        draw_atari_text(self.tia, f"WALLS BUSTED: {self.score:04d}", 0, 58, GOLD, scale=1, center=True)
        if (self.frame // 10) % 2 == 0:
            draw_atari_text(self.tia, "TOOBIGTOFAIL!", 0, 71, PINK, scale=1, center=True)

        pygame.draw.rect(self.tia, (24, 24, 34), (6, 86, 148, 28))
        draw_atari_text(self.tia, GAME_OVER_QUIPS[quip_idx], 0, 97, fade_color, scale=1, center=True)

        if (self.frame // 20) % 2 == 0:
            draw_atari_text(self.tia, "PRESS ENTER FOR GLOOWALL", 0, 154, GREEN, scale=1, center=True)
        draw_atari_text(self.tia, "OR Q TO QUIT", 0, 168, WHITE, scale=1, center=True)

    def render_win(self):
        bars = [(64,184,64), (224,184,64), (56,120,216), (216,104,176)]
        for i in range(4):
            col = bars[(i + self.frame // 8) % len(bars)]
            pygame.draw.rect(self.tia, col, (0, 12 + i * 3, 160, 2))
            pygame.draw.rect(self.tia, col, (0, 142 + i * 3, 160, 2))

        draw_atari_text(self.tia, "YOU WIN!", 0, 30, GOLD, scale=2, center=True)
        draw_atari_text(self.tia, f"TIME LEFT: {format_clock(self.time_left)}", 0, 50, WHITE, scale=1, center=True)
        draw_atari_text(self.tia, f"FINAL SCORE: {self.score:04d}", 0, 60, GREEN, scale=1, center=True)

        pygame.draw.rect(self.tia, (24, 36, 28), (6, 78, 148, 48))
        draw_atari_text(self.tia, "MESSAGE FROM", 0, 84, CYAN, scale=1, center=True)
        draw_atari_text(self.tia, "Foe Jiddle:", 0, 94, WHITE, scale=1, center=True)
        draw_atari_text(self.tia, '"Go to the Sto"', 0, 108, PINK, scale=1, center=True)

        if (self.frame // 20) % 2 == 0:
            draw_atari_text(self.tia, "PRESS ENTER FOR INITALS", 0, 160, GREEN, scale=1, center=True)
        draw_atari_text(self.tia, "OR Q TO QUIT", 0, 172, WHITE, scale=1, center=True)

    def render_gloowall(self):
        self.tia.fill((36, 16, 16))
        for sy in range(0, TIA_H, 12):
            pygame.draw.line(self.tia, (20, 8, 8), (0, sy), (TIA_W, sy))

        pygame.draw.rect(self.tia, BLACK, (8, 8, 144, 74))
        pygame.draw.rect(self.tia, GOLD, (8, 8, 144, 74), 1)
        draw_atari_text(self.tia, "PROJECT GLOO WALL", 0, 14, GOLD, scale=2, center=True)

        for idx, entry in enumerate(self.high_scores):
            draw_atari_text(self.tia, f"{idx + 1}. {entry['name']}  {entry['score']:04d}", 0, 36 + idx * 14, GREEN if idx == 0 else WHITE, scale=1, center=True)

        pygame.draw.rect(self.tia, BLACK, (8, 90, 144, 74))
        pygame.draw.rect(self.tia, PINK, (8, 90, 144, 74), 1)
        draw_atari_text(self.tia, "ENTER YOUR INITIALS", 0, 97, CYAN, scale=1, center=True)

        for i in range(3):
            slot_x = 56 + i * 18
            is_active = (not self.initial_saved) and (i == self.initial_cursor)
            draw_atari_text(self.tia, self.initials[i], slot_x, 114, GOLD if is_active else WHITE, scale=2)
            if not is_active or (self.frame // 12) % 2 == 0:
                pygame.draw.rect(self.tia, PINK if is_active else GREEN, (slot_x, 126, 8, 2))

        if not self.initial_saved:
            draw_atari_text(self.tia, "UP/DN: LETTER  ENTER: OK", 0, 142, WHITE, scale=1, center=True)
        else:
            draw_atari_text(self.tia, "SAVED TO THE WALL!", 0, 140, GREEN, scale=1, center=True)
            draw_atari_text(self.tia, "ENTER: PLAY   Q: QUIT", 0, 152, GOLD, scale=1, center=True)
        draw_atari_text(self.tia, "PRESS Q ANYTIME TO QUIT", 0, 176, WHITE, scale=1, center=True)

    def render_bezel(self):
        pygame.draw.rect(self.window, WOOD_DARK, (0, SCREEN_H, SCREEN_W, 56))
        pygame.draw.rect(self.window, WOOD_LIGHT, (0, SCREEN_H, SCREEN_W, 4))
        font = pygame.font.SysFont("Courier", 14, bold=True)
        labels = [
            (f"[POWER: {'ON' if self.power_on else 'OFF'}]", GREEN if self.power_on else (220, 80, 80), 20),
            (f"[MODE: {self.diff}]", GOLD, 210),
            ("[RESET / ENTER]", WHITE, 440),
            ("[Q: QUIT]", PINK, 670),
        ]
        for text, col, x in labels:
            self.window.blit(font.render(text, True, col), (x, SCREEN_H + 19))

    def run(self):
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    return
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    self.handle_switch_click(event.pos)
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_q and self.scene != "GLOOWALL":
                        pygame.quit()
                        return
                    if not self.power_on:
                        continue
                    if self.scene == "GLOOWALL":
                        self.handle_gloowall_key(event.key)
                    elif self.scene in ("GAMEOVER", "WIN") and event.key == pygame.K_RETURN:
                        self.open_gloowall()
                    elif event.key == pygame.K_RETURN:
                        self.start_new_game()

            self.update()
            self.render()
            self.clock.tick(FPS)

if __name__ == "__main__":
    Atari2600Cartridge().run()