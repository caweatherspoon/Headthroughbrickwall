import pygame
import numpy as np
import random
import json
import os

# ==========================================================
# 1. TRUE 1977 ATARI 2600 TIA HARDWARE SPECS
# ==========================================================
TIA_W, TIA_H = 160, 192       # Authentic Atari 2600 resolution
SCREEN_W, SCREEN_H = 800, 480 # Stretched 5x wide x 2.5x tall (classic wide pixels)
FPS = 60
ROUND_SECONDS = 300.0         # 5-minute master timer (300 seconds)
PONG_WIN_SCORE = 5            # First to 5 points wins Spikeball!
WALL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gloowall.json")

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
WOOD_DARK  = (56, 32, 16)
WOOD_LIGHT = (112, 64, 32)

COWORKER_SHIRTS = [(216, 88, 168), (80, 184, 80), (224, 184, 64), (136, 216, 255)]

ROOMS = [
    {"bg": (20, 12, 44),  "wall": (184, 72, 40),  "trim": (104, 68, 168)},
    {"bg": (12, 36, 20),  "wall": (200, 128, 36), "trim": (52, 120, 72)},
    {"bg": (44, 16, 16),  "wall": (176, 44, 44),  "trim": (136, 80, 36)},
]

DIFF_SPEEDS = {"SLOW": 0.75, "FAST": 1.0, "HYPER": 1.35}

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

def make_tia_sound(freq, duration_sec, wave="square", volume=0.18):
    sample_rate = 22050
    n_samples = int(sample_rate * duration_sec)
    t = np.linspace(0, duration_sec, n_samples, endpoint=False)
    if wave == "square":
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
    "bonk":   make_tia_sound(95,  0.15, "saw",    0.20),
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
    '"':["101","101","000","000","000"],' ':["000","000","000","000","000"]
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
        pygame.display.set_caption("HEAD THROUGH A BRICK WALL - 9THDAYSOFTWARE")
        self.tia = pygame.Surface((TIA_W, TIA_H))
        self.clock = pygame.time.Clock()

        # Pre-render CRT scanline overlay
        self.scanlines = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        for y in range(0, SCREEN_H, 3):
            pygame.draw.line(self.scanlines, (0, 0, 0, 75), (0, y), (SCREEN_W, y))

        # Hardware Switches (Auto-Power ON!)
        self.power_on = True
        self.diff = "SLOW"
        self.scene = "SPLASH"
        self.frame = 0

        # Game State
        self.score = 0
        self.pizza = 0
        self.room = 0
        self.time_left = ROUND_SECONDS
        self.loss_reason = "TIME EXPIRED"
        self.perfect_clear_streak = True
        self.trick_shot_unlocked = False
        self.dave = {"x": 14.0, "y": 76.0, "speed": 0.0, "stun": 0}
        self.walls = []
        self.coworkers = []
        self.desks = []
        self.particles = []
        self.shake_frames = 0
        self.flash_frames = 0
        self.pong = {"p1_y": 78.0, "cpu_y": 78.0, "balls": [], "p1": 0, "cpu": 0}

        # Project Gloowall High-Score State
        self.high_scores = self.load_gloowall()
        self.initials = ["D", "A", "V"]
        self.initial_cursor = 0
        self.initial_saved = False

    def load_gloowall(self):
        default_wall = [
            {"name": "LAV", "score": 25},
            {"name": "NIC", "score": 15},
            {"name": "9TH", "score": 10},
        ]
        if os.path.exists(WALL_FILE):
            try:
                with open(WALL_FILE, "r") as f:
                    return json.load(f)
            except Exception:
                return default_wall
        return default_wall

    def save_gloowall(self):
        name = "".join(self.initials)
        self.high_scores.append({"name": name, "score": self.score})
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

    def start_new_game(self):
        self.score = 0
        self.pizza = 0
        self.time_left = ROUND_SECONDS
        self.loss_reason = "TIME EXPIRED"
        self.perfect_clear_streak = True
        self.trick_shot_unlocked = False
        self.particles.clear()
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
        walls_done = all(w["broken"] for w in self.walls)
        people_done = all(cw["knocked"] for cw in self.coworkers)
        return walls_done and people_done

    def setup_brick_room(self, room_idx):
        self.scene = "BRICK"
        self.room = room_idx
        self.dave["x"] = 14.0
        self.dave["stun"] = 0
        if room_idx == 0:
            self.dave["speed"] = 0.0
        self.walls.clear()
        self.coworkers.clear()

        if room_idx == 0:
            self.desks = [
                {"x": 42, "y": 54, "screen_on": True},
                {"x": 76, "y": 96, "screen_on": False},
                {"x": 48, "y": 138, "screen_on": True},
            ]
        elif room_idx == 1:
            self.desks = [
                {"x": 64, "y": 54, "screen_on": True},
                {"x": 38, "y": 96, "screen_on": True},
                {"x": 72, "y": 138, "screen_on": False},
            ]
        else:
            self.desks = [
                {"x": 36, "y": 54, "screen_on": True},
                {"x": 48, "y": 138, "screen_on": True},
            ]

        lane_ys = [36, 78, 120]

        if room_idx < 2:
            wall_x = 114 if room_idx == 0 else 104
            width = 6 if room_idx == 0 else 10
            gap = 0 if room_idx == 0 else 2
            for idx, lane_y in enumerate(lane_ys):
                if idx != gap:
                    self.walls.append({"x": wall_x, "y": lane_y - 2, "w": width, "h": 34, "boss": False, "hp": 1, "broken": False})
                cw_x = wall_x if idx == gap else random.randint(52, 86)
                self.coworkers.append({
                    "x": float(cw_x),
                    "y": float(lane_y),
                    "shirt": random.choice(COWORKER_SHIRTS),
                    "knocked": False,
                    "slide_vx": 0.0,
                })
        else:
            self.walls.append({"x": 114, "y": 26, "w": 30, "h": 134, "boss": True, "hp": 3, "broken": False})
            for lane_y in (36, 120):
                self.coworkers.append({
                    "x": float(random.randint(60, 88)),
                    "y": float(lane_y),
                    "shirt": random.choice(COWORKER_SHIRTS),
                    "knocked": False,
                    "slide_vx": 0.0,
                })

    def make_pong_ball(self, bx=17.0, by=88.0, dir_x=1, vy_offset=0.9, is_trick=False, holder="p1"):
        mult = DIFF_SPEEDS[self.diff]
        return {
            "bx": float(bx),
            "by": float(by),
            "vx": 1.8 * dir_x * mult,
            "vy": vy_offset * mult,
            "trick": is_trick,
            "holder": holder,          # "p1" | "cpu" | None (in play)
            "hold_timer": 180 if holder == "p1" else 65,
            "y_offset": 10.0,          # Where on the paddle the ball was caught
        }

    def start_pong(self):
        self.scene = "PONG"
        # Player starts holding the first serve on their paddle!
        balls = [self.make_pong_ball(bx=17.0, by=88.0, dir_x=1, vy_offset=0.8, is_trick=False, holder="p1")]
        if self.trick_shot_unlocked:
            balls.append(self.make_pong_ball(bx=17.0, by=94.0, dir_x=1, vy_offset=-1.1, is_trick=True, holder="p1"))
            SFX["win"].play()
        self.pong = {"p1_y": 78.0, "cpu_y": 78.0, "balls": balls, "p1": 0, "cpu": 0}

    def release_p1_serves(self, move_dir=0):
        # Launch any ball currently caught on the player's paddle
        mult = DIFF_SPEEDS[self.diff]
        served_any = False
        for b in self.pong["balls"]:
            if b["holder"] == "p1":
                b["holder"] = None
                b["bx"] = 17.0
                b["vx"] = 1.9 * mult
                # Aim serve based on paddle movement or catch position
                if move_dir != 0:
                    b["vy"] = move_dir * 1.4 * mult
                else:
                    offset = (b["y_offset"] - 12.0) / 12.0
                    b["vy"] = (offset * 1.6 if abs(offset) > 0.15 else -0.8) * mult
                served_any = True
        if served_any:
            SFX["serve"].play()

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

        if key == pygame.K_UP:
            code = (ord(self.initials[self.initial_cursor]) - 65 + 1) % 26 + 65
            self.initials[self.initial_cursor] = chr(code)
            SFX["step"].play()
        elif key == pygame.K_DOWN:
            code = (ord(self.initials[self.initial_cursor]) - 65 - 1) % 26 + 65
            self.initials[self.initial_cursor] = chr(code)
            SFX["step"].play()
        elif key == pygame.K_LEFT and self.initial_cursor > 0:
            self.initial_cursor -= 1
            SFX["paddle"].play()
        elif key == pygame.K_RIGHT:
            if self.initial_cursor < 2:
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

    def update(self):
        self.frame += 1
        if self.shake_frames > 0:
            self.shake_frames -= 1
        if self.flash_frames > 0:
            self.flash_frames -= 1

        for pt in self.particles[:]:
            pt["x"] += pt["vx"]
            pt["y"] += pt["vy"]
            pt["vy"] += 0.16
            pt["life"] -= 1
            if pt["life"] <= 0:
                self.particles.remove(pt)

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
            d = self.dave
            if d["stun"] > 0:
                d["stun"] -= 1
                d["speed"] = 0.0
                return

            if keys[pygame.K_UP] and d["y"] > 28:
                d["y"] -= 1.8 * mult
            if keys[pygame.K_DOWN] and d["y"] < 130:
                d["y"] += 1.8 * mult

            if keys[pygame.K_RIGHT]:
                d["speed"] = min(100.0, d["speed"] + 1.6 * mult)
                d["x"] += (0.5 + (d["speed"] / 100.0) * 1.6) * mult
                if self.frame % 10 == 0:
                    (SFX["fast"] if d["speed"] >= 65 else SFX["step"]).play()
            elif keys[pygame.K_LEFT] and d["x"] > 8:
                d["x"] -= 1.4 * mult
                d["speed"] = max(0.0, d["speed"] - 2.0)
            else:
                d["speed"] = max(0.0, d["speed"] - 0.8)

            dave_rect = pygame.Rect(int(d["x"]), int(d["y"]), 8, 26)
            pal = ROOMS[self.room]

            for cw in self.coworkers:
                if cw["knocked"]:
                    if cw["slide_vx"] > 0.1:
                        cw["x"] = min(144.0, cw["x"] + cw["slide_vx"])
                        cw["slide_vx"] *= 0.86
                    continue

                cw_rect = pygame.Rect(int(cw["x"]), int(cw["y"]), 7, 24)
                if dave_rect.colliderect(cw_rect):
                    cw["knocked"] = True
                    cw["slide_vx"] = max(1.8, (d["speed"] / 100.0) * 3.8)
                    self.score += 1
                    self.shake_frames = 4
                    self.spawn_brick_debris(cw["x"], cw["y"], 7, 10, GOLD, count=6)
                    SFX["knock"].play()

            for w in self.walls:
                if not w["broken"] and dave_rect.colliderect(pygame.Rect(w["x"], w["y"], w["w"], w["h"])):
                    needed = 90 if w["boss"] else 50
                    if d["speed"] >= needed:
                        w["hp"] -= 1
                        if w["hp"] > 0:
                            w["w"] = w["hp"] * 10
                            w["x"] += 10
                            d["x"] = max(14.0, w["x"] - 48)
                            d["speed"] = 25.0
                            self.score += 2
                            self.shake_frames = 10
                            self.flash_frames = 2
                            self.spawn_brick_debris(w["x"] - 6, d["y"], 10, 26, pal["wall"], count=18)
                            SFX["chip"].play()
                        else:
                            w["broken"] = True
                            self.score += 5 if w["boss"] else 1
                            self.pizza = min(100, self.pizza + (40 if w["boss"] else 25))
                            self.shake_frames = 16 if w["boss"] else 8
                            self.flash_frames = 3 if w["boss"] else 2
                            self.spawn_brick_debris(w["x"], w["y"], w["w"], w["h"], pal["wall"], count=36 if w["boss"] else 16)
                            if w["boss"]:
                                if self.perfect_clear_streak and self.is_current_room_cleared():
                                    self.trick_shot_unlocked = True
                                SFX["boss"].play()
                                self.start_pong()
                                return
                            else:
                                SFX["smash"].play()
                    else:
                        d["x"] = w["x"] - 9
                        d["speed"] = 0.0
                        d["stun"] = 14
                        self.shake_frames = 4
                        SFX["bonk"].play()

            if d["x"] > 152:
                if not self.is_current_room_cleared():
                    self.perfect_clear_streak = False
                SFX["score"].play()
                self.setup_brick_room((self.room + 1) % len(ROOMS))

        elif self.scene == "PONG":
            p = self.pong
            p1_move_dir = 0
            if keys[pygame.K_UP] and p["p1_y"] > 24:
                p["p1_y"] -= 2.8 * mult
                p1_move_dir = -1
            if keys[pygame.K_DOWN] and p["p1_y"] < 138:
                p["p1_y"] += 2.8 * mult
                p1_move_dir = 1
                
            # Press SPACE or RIGHT ARROW to serve any ball you caught!
            if keys[pygame.K_SPACE] or keys[pygame.K_RIGHT]:
                self.release_p1_serves(p1_move_dir)
                
            # Fair CPU AI: only tracks once ball crosses center net, and moves slower than you
            cpu_holding = [b for b in p["balls"] if b["holder"] == "cpu"]
            active_balls = [b for b in p["balls"] if b["holder"] is None]
            
            if cpu_holding:
                aim_y = 55.0 if (self.frame // 35) % 2 == 0 else 100.0
                if p["cpu_y"] < aim_y and p["cpu_y"] < 138:
                    p["cpu_y"] += 1.3 * mult
                elif p["cpu_y"] > aim_y and p["cpu_y"] > 24:
                    p["cpu_y"] -= 1.3 * mult
            elif active_balls:
                incoming = [b for b in active_balls if b["vx"] > 0 and b["bx"] > 68]
                if incoming:
                    focus_ball = max(incoming, key=lambda b: b["bx"])
                    target_y = focus_ball["by"] + (6 if (self.frame // 50) % 2 == 0 else -6)
                    if p["cpu_y"] + 12 < target_y - 2 and p["cpu_y"] < 138:
                        p["cpu_y"] += 1.25 * mult
                    elif p["cpu_y"] + 12 > target_y + 2 and p["cpu_y"] > 24:
                        p["cpu_y"] -= 1.25 * mult
                        
            # Update every ball
            max_vx = 2.6 * mult
            for b in p["balls"]:
                if b["holder"] == "p1":
                    b["bx"] = 17.0
                    b["by"] = p["p1_y"] + b["y_offset"]
                    b["hold_timer"] -= 1
                    if b["hold_timer"] <= 0:
                        self.release_p1_serves(p1_move_dir)
                    continue
                
                if b["holder"] == "cpu":
                    b["bx"] = 139.0
                    b["by"] = p["cpu_y"] + b["y_offset"]
                    b["hold_timer"] -= 1
                    if b["hold_timer"] <= 0:
                        b["holder"] = None
                        b["bx"] = 139.0
                        b["vx"] = -1.55 * mult
                        b["vy"] = random.choice([-1.1, -0.7, 0.7, 1.1]) * mult
                        SFX["serve"].play()
                    continue
                
                b["bx"] += b["vx"]
                b["by"] += b["vy"]
                
                if b["by"] <= 24:
                    b["by"] = 24
                    b["vy"] = abs(b["vy"])
                    SFX["net"].play()
                elif b["by"] >= 158:
                    b["by"] = 158
                    b["vy"] = -abs(b["vy"])
                    SFX["net"].play()
                    
                ball_rect = pygame.Rect(int(b["bx"]), int(b["by"]), 4, 4)
                if ball_rect.colliderect(pygame.Rect(78, 128, 4, 34)):
                    b["bx"] = 74.0 if b["vx"] > 0 else 82.0
                    b["vx"] *= -1
                    b["vy"] = -max(1.1, abs(b["vy"]))
                    SFX["net"].play()
                    
                if b["vx"] < 0 and ball_rect.colliderect(pygame.Rect(12, int(p["p1_y"]), 4, 24)):
                    offset = ((b["by"] + 2) - (p["p1_y"] + 12)) / 12.0
                    b["bx"] = 16.0
                    b["vx"] = min(max_vx, abs(b["vx"]) * 1.02)
                    b["vy"] = offset * 1.9 * mult
                    SFX["paddle"].play()
                    
                if b["vx"] > 0 and ball_rect.colliderect(pygame.Rect(144, int(p["cpu_y"]), 4, 24)):
                    offset = ((b["by"] + 2) - (p["cpu_y"] + 12)) / 12.0
                    b["bx"] = 140.0
                    b["vx"] = -min(max_vx, abs(b["vx"]) * 1.01)
                    b["vy"] = offset * 1.9 * mult
                    SFX["paddle"].play()
                    
                if b["bx"] < 0:
                    p["cpu"] += 1
                    SFX["bonk"].play()
                    b["holder"] = "cpu"
                    b["hold_timer"] = 60
                    b["y_offset"] = 10.0
                    b["bx"] = 139.0
                    b["by"] = p["cpu_y"] + 10.0
                elif b["bx"] > 160:
                    p["p1"] += 1
                    self.score += 5 if b["trick"] else 3
                    SFX["score"].play()
                    b["holder"] = "p1"
                    b["hold_timer"] = 180
                    b["y_offset"] = 14.0 if b["trick"] else 8.0
                    b["bx"] = 17.0
                    b["by"] = p["p1_y"] + b["y_offset"]
                    
            if p["p1"] >= PONG_WIN_SCORE:
                self.trigger_victory()
            elif p["cpu"] >= PONG_WIN_SCORE:
                self.trigger_game_over("DEFEATED IN SPIKEBALL")
                

    def draw_desk_and_pc(self, x, y, screen_on):
        desk_col = (92, 56, 32)
        case_col = (140, 136, 124)
        pygame.draw.rect(self.tia, desk_col, (x, y + 6, 16, 3))
        pygame.draw.rect(self.tia, desk_col, (x + 1, y + 9, 2, 7))
        pygame.draw.rect(self.tia, desk_col, (x + 13, y + 9, 2, 7))
        pygame.draw.rect(self.tia, case_col, (x + 3, y, 8, 6))
        pygame.draw.rect(self.tia, case_col, (x + 11, y + 4, 4, 2))
        if screen_on:
            crt_col = (72, 200, 120) if (self.frame // 25) % 2 == 0 else (56, 168, 184)
        else:
            crt_col = (32, 44, 44)
        pygame.draw.rect(self.tia, crt_col, (x + 4, y + 1, 6, 4))

    def draw_coworker(self, cw):
        x, y = int(cw["x"]), int(cw["y"])
        if not cw["knocked"]:
            pygame.draw.rect(self.tia, DAVE_SKIN, (x + 1, y, 5, 5))
            pygame.draw.rect(self.tia, cw["shirt"], (x, y + 5, 7, 10))
            pygame.draw.rect(self.tia, (64, 64, 80), (x + 1, y + 15, 2, 9))
            pygame.draw.rect(self.tia, (64, 64, 80), (x + 4, y + 15, 2, 9))
        else:
            floor_y = y + 18
            pygame.draw.rect(self.tia, (64, 64, 80), (x - 4, floor_y + 1, 8, 4))
            pygame.draw.rect(self.tia, cw["shirt"], (x + 4, floor_y, 9, 5))
            pygame.draw.rect(self.tia, DAVE_SKIN, (x + 13, floor_y + 1, 5, 4))

    def draw_tall_dave(self):
        d = self.dave
        if d["stun"] > 0 and (self.frame // 3) % 2 == 0:
            return
        x, y = int(d["x"]), int(d["y"])
        lean = 3 if d["speed"] >= 65 else 0
        pygame.draw.rect(self.tia, DAVE_SKIN,  (x + 2 + lean, y, 5, 6))
        pygame.draw.rect(self.tia, DAVE_SHIRT, (x + 1 + lean // 2, y + 6, 6, 11))
        leg = (self.frame // 4) % 2 == 0
        pygame.draw.rect(self.tia, DAVE_PANTS, (x + (1 if leg else 4), y + 17, 2, 9))
        pygame.draw.rect(self.tia, DAVE_PANTS, (x + (5 if leg else 2), y + 17, 2, 9))

    def render(self):
        self.tia.fill(BLACK)

        if self.scene == "SPLASH":
            bars = [(216,64,32), (232,152,32), (216,216,48), (64,184,64), (56,120,216), (152,64,200)]
            for i in range(6):
                col = bars[(i + self.frame // 6) % len(bars)]
                pygame.draw.rect(self.tia, col, (0, 14 + i * 4, 160, 3))
                pygame.draw.rect(self.tia, col, (0, 134 + i * 4, 160, 3))
            draw_atari_text(self.tia, "HEAD THROUGH", 0, 46, WHITE, scale=2, center=True)
            draw_atari_text(self.tia, "A BRICK WALL", 0, 62, GOLD, scale=2, center=True)
            draw_atari_text(self.tia, "MADE BY", 0, 90, CYAN, scale=1, center=True)
            draw_atari_text(self.tia, "9THDAYSOFTWARE", 0, 102, GREEN, scale=2, center=True)
            draw_atari_text(self.tia, "RIP PROJECT GLOO", 0, 166, CYAN, scale=1, center=True)
            if (self.frame // 20) % 2 == 0:
                draw_atari_text(self.tia, "PRESS ENTER OR Q TO QUIT", 0, 178, WHITE, scale=1, center=True)

        elif self.scene == "BRICK":
            pal = ROOMS[self.room]
            self.tia.fill(pal["bg"])
            pygame.draw.rect(self.tia, pal["trim"], (0, 20, 160, 6))
            pygame.draw.rect(self.tia, pal["trim"], (0, 160, 160, 6))

            for desk in self.desks:
                self.draw_desk_and_pc(desk["x"], desk["y"], desk["screen_on"])

            draw_atari_text(self.tia, f"{self.score:04d}", 6, 6, GOLD, scale=2)
            draw_atari_text(self.tia, format_clock(self.time_left), 74, 8, WHITE, scale=1)
            pygame.draw.rect(self.tia, (40, 40, 40), (104, 7, 50, 7))
            spd_col = (255, 50, 50) if self.dave["speed"] >= 90 else (GOLD if self.dave["speed"] >= 50 else GREEN)
            pygame.draw.rect(self.tia, spd_col, (104, 7, int((self.dave["speed"] / 100.0) * 50), 7))

            if self.perfect_clear_streak and self.is_current_room_cleared():
                draw_atari_text(self.tia, "100% CLEAR!", 6, 14, GREEN, scale=1)

            for w in self.walls:
                if not w["broken"]:
                    pygame.draw.rect(self.tia, pal["wall"], (w["x"], w["y"], w["w"], w["h"]))
                    for sy in range(w["y"] + 4, w["y"] + w["h"], 6):
                        pygame.draw.line(self.tia, pal["bg"], (w["x"], sy), (w["x"] + w["w"], sy))
                    if w["boss"]:
                        for vx in range(w["x"] + 10, w["x"] + w["w"], 10):
                            pygame.draw.line(self.tia, BLACK, (vx, w["y"]), (vx, w["y"] + w["h"]))
                        draw_atari_text(self.tia, f"HP:{w['hp']}", w["x"] + 2, 13, GOLD, scale=1)

            for cw in self.coworkers:
                self.draw_coworker(cw)

            self.draw_tall_dave()

            for pt in self.particles:
                pygame.draw.rect(self.tia, pt["color"], (int(pt["x"]), int(pt["y"]), pt["w"], pt["h"]))

            if self.flash_frames > 0:
                flash = pygame.Surface((TIA_W, TIA_H), pygame.SRCALPHA)
                flash.fill((255, 255, 255, 110))
                self.tia.blit(flash, (0, 0))

            pygame.draw.rect(self.tia, BLACK, (0, 166, 160, 26))
            draw_atari_text(self.tia, "PIZZA TRACKER/GLOO REQUIREMENTS", 0, 171, GOLD, scale=1, center=True)
            pygame.draw.rect(self.tia, (58, 34, 16), (8, 179, 144, 8))
            pygame.draw.rect(self.tia, (232, 72, 32), (8, 179, int((self.pizza / 100.0) * 144), 8))

        elif self.scene == "PONG":
            p = self.pong
            self.tia.fill((24, 56, 24))
            pygame.draw.rect(self.tia, (136, 216, 136), (0, 20, 160, 4))
            pygame.draw.rect(self.tia, (136, 216, 136), (0, 162, 160, 4))
            pygame.draw.rect(self.tia, WHITE, (78, 128, 4, 34))

            draw_atari_text(self.tia, str(p["p1"]), 34, 5, WHITE, scale=2)
            draw_atari_text(self.tia, format_clock(self.time_left), 0, 8, GOLD, scale=1, center=True)
            draw_atari_text(self.tia, str(p["cpu"]), 118, 5, WHITE, scale=2)

            pygame.draw.rect(self.tia, (248, 184, 72), (12, int(p["p1_y"]), 4, 24))
            pygame.draw.rect(self.tia, (104, 184, 248), (144, int(p["cpu_y"]), 4, 24))

            p1_has_ball = False
            for b in p["balls"]:
                if b["holder"] == "p1":
                    p1_has_ball = True
                b_col = GOLD if b["trick"] else WHITE
                pygame.draw.rect(self.tia, b_col, (int(b["bx"]), int(b["by"]), 4, 4))

            # Show quick serve prompt when you catch the ball!
            if p1_has_ball and (self.frame // 14) % 2 == 0:
                draw_atari_text(self.tia, "SPACE/RIGHT TO SERVE", 0, 30, GOLD, scale=1, center=True)

            for pt in self.particles:
                pygame.draw.rect(self.tia, pt["color"], (int(pt["x"]), int(pt["y"]), pt["w"], pt["h"]))

            pygame.draw.rect(self.tia, BLACK, (0, 166, 160, 26))
            if self.trick_shot_unlocked:
                banner_col = GOLD if (self.frame // 10) % 2 == 0 else CYAN
                draw_atari_text(self.tia, "TRICK SHOT MULTIBALL!", 0, 169, banner_col, scale=1, center=True)
            else:
                draw_atari_text(self.tia, "DIRTY DOVA (FIRST TO 5)", 0, 169, PINK, scale=1, center=True)
            draw_atari_text(self.tia, "SPIKEBALL", 0, 178, WHITE, scale=2, center=True)

        elif self.scene == "GAMEOVER":
            cycle_len = 180
            quip_idx = (self.frame // cycle_len) % len(GAME_OVER_QUIPS)
            pos = self.frame % cycle_len

            if pos < 30:
                fade = pos / 30.0
            elif pos > 150:
                fade = (180 - pos) / 30.0
            else:
                fade = 1.0

            fade_color = (int(136 * fade), int(216 * fade), int(255 * fade))

            draw_atari_text(self.tia, "GAME OVER", 0, 24, (232, 72, 32), scale=2, center=True)
            draw_atari_text(self.tia, self.loss_reason, 0, 46, WHITE, scale=1, center=True)
            draw_atari_text(self.tia, f"WALLS BUSTED: {self.score:04d}", 0, 58, GOLD, scale=1, center=True)

            pygame.draw.rect(self.tia, (24, 24, 34), (6, 86, 148, 28))
            draw_atari_text(self.tia, GAME_OVER_QUIPS[quip_idx], 0, 97, fade_color, scale=1, center=True)

            if (self.frame // 20) % 2 == 0:
                draw_atari_text(self.tia, "PRESS ENTER FOR GLOOWALL", 0, 154, GREEN, scale=1, center=True)
            draw_atari_text(self.tia, "OR Q TO QUIT", 0, 168, WHITE, scale=1, center=True)

        elif self.scene == "WIN":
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
            draw_atari_text(self.tia, "Foey Jiddler:", 0, 94, WHITE, scale=1, center=True)
            draw_atari_text(self.tia, '"Go to the Sto"', 0, 108, PINK, scale=1, center=True)

            if (self.frame // 20) % 2 == 0:
                draw_atari_text(self.tia, "PRESS ENTER FOR INITALS", 0, 160, GREEN, scale=1, center=True)
            draw_atari_text(self.tia, "OR Q TO QUIT", 0, 172, WHITE, scale=1, center=True)

        elif self.scene == "GLOOWALL":
            self.tia.fill((36, 16, 16))
            for sy in range(0, TIA_H, 12):
                pygame.draw.line(self.tia, (20, 8, 8), (0, sy), (TIA_W, sy))

            pygame.draw.rect(self.tia, BLACK, (8, 8, 144, 74))
            pygame.draw.rect(self.tia, GOLD, (8, 8, 144, 74), 1)
            draw_atari_text(self.tia, "PROJECT GLOO WALL", 0, 14, GOLD, scale=2, center=True)

            for idx, entry in enumerate(self.high_scores):
                row_y = 36 + idx * 14
                row_col = GREEN if idx == 0 else WHITE
                draw_atari_text(self.tia, f"{idx + 1}. {entry['name']}  {entry['score']:04d}", 0, row_y, row_col, scale=1, center=True)

            pygame.draw.rect(self.tia, BLACK, (8, 90, 144, 74))
            pygame.draw.rect(self.tia, PINK, (8, 90, 144, 74), 1)
            draw_atari_text(self.tia, "ENTER YOUR INITIALS", 0, 97, CYAN, scale=1, center=True)

            start_x = 56
            for i in range(3):
                slot_x = start_x + i * 18
                is_active = (not self.initial_saved) and (i == self.initial_cursor)
                letter_col = GOLD if is_active else WHITE
                draw_atari_text(self.tia, self.initials[i], slot_x, 114, letter_col, scale=2)
                if not is_active or (self.frame // 12) % 2 == 0:
                    pygame.draw.rect(self.tia, PINK if is_active else GREEN, (slot_x, 126, 8, 2))

            if not self.initial_saved:
                draw_atari_text(self.tia, "UP/DN: LETTER  ENTER: OK", 0, 142, WHITE, scale=1, center=True)
            else:
                draw_atari_text(self.tia, "SAVED TO THE WALL!", 0, 140, GREEN, scale=1, center=True)
                draw_atari_text(self.tia, "ENTER: PLAY   Q: QUIT", 0, 152, GOLD, scale=1, center=True)

            draw_atari_text(self.tia, "PRESS Q ANYTIME TO QUIT", 0, 176, WHITE, scale=1, center=True)

        shake_x = random.randint(-6, 6) if self.shake_frames > 0 else 0
        shake_y = random.randint(-4, 4) if self.shake_frames > 0 else 0
        self.window.fill(BLACK)
        scaled = pygame.transform.scale(self.tia, (SCREEN_W, SCREEN_H))
        self.window.blit(scaled, (shake_x, shake_y))
        self.window.blit(self.scanlines, (0, 0))

        # Woodgrain Atari Switch Bar at Bottom
        pygame.draw.rect(self.window, WOOD_DARK, (0, SCREEN_H, SCREEN_W, 56))
        pygame.draw.rect(self.window, WOOD_LIGHT, (0, SCREEN_H, SCREEN_W, 4))
        font = pygame.font.SysFont("Courier", 14, bold=True)
        pwr_txt = font.render(f"[POWER: {'ON' if self.power_on else 'OFF'}]", True, GREEN if self.power_on else (220, 80, 80))
        mod_txt = font.render(f"[MODE: {self.diff}]", True, GOLD)
        rst_txt = font.render("[RESET / ENTER]", True, WHITE)
        quit_txt = font.render("[Q: QUIT]", True, PINK)
        self.window.blit(pwr_txt, (20, SCREEN_H + 19))
        self.window.blit(mod_txt, (210, SCREEN_H + 19))
        self.window.blit(rst_txt, (440, SCREEN_H + 19))
        self.window.blit(quit_txt, (670, SCREEN_H + 19))

        pygame.display.flip()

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
    