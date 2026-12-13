import asyncio
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
import pygame

W, H = 960, 540
FLOOR_Y = 460
GRAVITY = 2200.0
MIN_JUMP = 500.0
MAX_JUMP = 1100.0
MAX_CHARGE = 0.6

SPRING_K = 400.0
SPRING_D = 12.0

MOVE_SPEED = 320.0
GROUND_ACCEL = 14.0
AIR_ACCEL = 5.0

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent
SAVE_FILE = BASE_DIR / "save.json"

SLIME_COLOR = (64, 168, 96)
OUTLINE_COLOR = (14, 44, 34)

GEM_COLOR = (90, 210, 240)
GEM_OUTLINE = (20, 60, 90)

SAMPLE_RATE = 44100

LEVELS = [
    {
        "start": (80, 100),
        "goal": (790, 210),
        "platforms": [(140, 370, 180, 16), (420, 290, 180, 16), (700, 210, 180, 16)],
        "gems": [(230, 330), (330, 290), (510, 250), (740, 170)],
        "par": (5.0, 7.0),
    },
    {
        "start": (100, 100),
        "goal": (500, 150),
        "platforms": [(700, 390, 160, 16), (460, 310, 140, 16), (200, 230, 140, 16), (440, 150, 120, 16)],
        "gems": [(780, 350), (530, 270), (270, 190), (880, 420)],
        "par": (5.0, 7.0),
    },
    {
        "start": (30, 100),
        "goal": (780, 140),
        "platforms": [(60, 360, 120, 16), (280, 290, 100, 16), (500, 210, 100, 16), (730, 140, 100, 16)],
        "gems": [(120, 320), (330, 250), (550, 170), (660, 100)],
        "par": (6.0, 8.0),
    },
]

def build_level(index):
    level = LEVELS[index]
    platforms = [pygame.Rect(0, FLOOR_Y, W, H - FLOOR_Y)]
    platforms += [pygame.Rect(*p) for p in level["platforms"]]
    goal = pygame.Rect(0, 0, 36, 36)
    goal.midbottom = level["goal"]
    gems = [Gem(*g) for g in level["gems"]]
    return platforms, goal, level["start"], gems

def make_sound(f0, f1, duration, volume=0.4, noise=0.0, decay=5.0):
    n = int(SAMPLE_RATE * duration)
    t = np.linspace(0, duration, n, endpoint=False)
    freq = np.linspace(f0, f1, n)
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    wave = np.sin(phase)
    if noise > 0:
        wave = wave * (1 - noise) + np.random.uniform(-1, 1, n) * noise
    if decay > 0:
        envelope = np.exp(-decay * t / duration)
    else:
        envelope = np.minimum(t / 0.02, 1.0)
    data = (wave * envelope * volume * 32767).astype(np.int16)
    return pygame.mixer.Sound(buffer=data.tobytes())

def build_sounds():
    return {
        "jump": [make_sound(280 * r, 520 * r, 0.18, 0.35) for r in (0.9, 0.95, 1.0, 1.05, 1.1)],
        "land": [make_sound(180 * r, 50, 0.22, 0.6, noise=0.25) for r in (0.9, 1.0, 1.1)],
        "goal": [make_sound(520, 1040, 0.5, 0.4)],
        "charge": [make_sound(200, 700, MAX_CHARGE, 0.2, decay=0)],
        "gem": [make_sound(660 * 2 ** (s / 12), 990 * 2 ** (s / 12), 0.22, 0.3) for s in (0, 2, 4, 7, 9, 12, 14, 16)],
        "star": [make_sound(523 * 2 ** (s / 12), 784 * 2 ** (s / 12), 0.4, 0.35) for s in (0, 4, 7)],
    }

def midi_to_freq(m):
    return 440.0 * 2 ** ((m - 69) / 12)

def note_wave(freq, duration, volume, decay, harmonics=(1.0,)):
    n = int(SAMPLE_RATE * duration)
    t = np.arange(n) / SAMPLE_RATE
    wave = np.zeros(n)
    for k, amp in enumerate(harmonics, start=1):
        wave += amp * np.sin(2 * np.pi * freq * k * t)
    attack = np.minimum(t / 0.005, 1.0)
    release = np.minimum((duration - t) / 0.01, 1.0)
    return wave * attack * release * np.exp(-decay * t) * volume

def make_music():
    bpm = 100
    beat = 60.0 / bpm
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 63)]
    total = int(SAMPLE_RATE * beat * 4 * len(chords))
    track = np.zeros(total)

    def place(wave, start_s):
        i = int(start_s * SAMPLE_RATE)
        end = min(i + len(wave), total)
        track[i:end] += wave[: end - i]

    for bar, chord in enumerate(chords):
        bar_start = bar * beat * 4
        bass = midi_to_freq(chord[0] - 12)
        for b in (0, 2):
            place(note_wave(bass, beat * 2, 0.5, 1.5, (1.0, 0.35)), bar_start + b * beat)
        for i, idx in enumerate((0, 1, 2, 1, 0, 1, 2, 1)):
            f = midi_to_freq(chord[idx] + 12)
            place(note_wave(f, beat / 2, 0.2, 8.0, (1.0, 0.2)), bar_start + i * beat / 2)

    track /= np.max(np.abs(track))
    data = (track * 0.6 * 32767).astype(np.int16)
    return pygame.mixer.Sound(buffer=data.tobytes())



def make_background():
    bg = pygame.Surface((W, H))
    top, bottom = (24, 20, 40), (60, 40, 90)
    for y in range(H):
        t = y / H
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        pygame.draw.line(bg, color, (0, y), (W, y))
    return bg

def make_hills(color, base_y, amp, freq, phase):
    surf = pygame.Surface((W + 120, H), pygame.SRCALPHA)
    pts = [(0, H)]
    for x in range(0, W + 121, 8):
        y = base_y + amp * math.sin(x * freq + phase) + amp * 0.5 * math.sin(x * freq * 2.3 + phase * 2)
        pts.append((x,y))
    pts.append((W + 120, H))
    pygame.draw.polygon(surf, color, pts)
    return surf

def load_best():
    try:
        data = json.loads(SAVE_FILE.read_text())
        return float(data["best_time"])
    except (OSError, ValueError, KeyError, TypeError):
        return None

def save_best(value):
    try:
        SAVE_FILE.write_text(json.dumps({"best_time": value}))
    except OSError:
        pass

def star_points(cx, cy, r):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rad = r if i % 2 == 0 else r * 0.45
        pts.append((cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    return pts

def draw_speaker(surf, x, y, on):
    colo = (230, 225, 255) if on else (140, 130, 170)
    body = [(x, y - 4), (x + 6, y - 4), (x + 13, y - 11), (x + 13, y + 11), (x + 6, y + 4), (x, y +4)]
    pygame.draw.polygon(surf, colo, body)
    if on:
        pygame.draw.arc(surf, colo, (x + 2, y - 8, 16, 16), -0.9, 0.9, 2)
        pygame.draw.arc(surf, colo, (x - 4, y - 14, 28, 28), -0.9, 0.9, 2)
    else:
        pygame.draw.line(surf, (255, 110, 120), (x + 18, y - 6), (x + 28, y +6), 3)
        pygame.draw.line(surf, (255, 110, 120), (x + 28, y - 6), (x + 18, y +6), 3)

class Particle:
    def __init__(self, x, y, vx, vy, life, size, color, gravity=900.0, shape="circle"):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = life
        self.max_life = life
        self.size = size
        self.color = color
        self.gravity = gravity
        self.shape = shape
        self.angle = random.uniform(0, 6.28)
        self.spin = random.uniform(-12, 12)

    def update(self, dt):
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        self.angle += self.spin * dt

    def draw(self, surf):
        t = max(self.life / self.max_life, 0.0)
        r = max(self.size * t, 1.0)
        if self.shape == "square":
            c, s = math.cos(self.angle), math.sin(self.angle)
            pts = [
                (self.x + (dx * c - dy * s) * r, self.y + (dx * s + dy * c) * r)
                for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
            ]
            pygame.draw.polygon(surf, self.color, pts)
        else:
            pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), int(r))


def spawn_splat(particles, x, y, power):
    count = int(8 + 20 * power)
    for _ in range(count):
        angle = random.uniform(math.pi, 2 * math.pi)
        speed = random.uniform(150, 450) * (0.5 + power)
        shade = random.randint(-30, 30)
        color = (64 + shade, 168, 96 + shade)
        particles.append(Particle(
            x, y,
            math.cos(angle) * speed, math.sin(angle) * speed,
            random.uniform(0.3, 0.7), random.uniform(3, 7), color,
        ))

def spawn_confetti(particles, x, y):
    colors = [(255, 220, 80), (255, 120, 160), (120, 230, 140), (120, 180, 255)]
    for _ in range(70):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(150, 650)
        particles.append(Particle(
            x, y,
            math.cos(angle) * speed, math.sin(angle) * speed - 200,
            random.uniform(0.6, 1.4), random.uniform(4, 8),
            random.choice(colors),
            shape=random.choice(("circle", "square", "square")),
        ))

def spawn_dust(particles, x, y, power):
    count = int(6 + 8 * power)
    for _ in range(count):
        side = random.choice((-1, 1))
        speed = random.uniform(60, 200) * (0.6 + power)
        shade = random.randint(-15, 15)
        particles.append(Particle(
            x + side * random.uniform(4, 16), y - 2,
            side * speed, random.uniform(-60, -10),
            random.uniform(0.25, 0.5), random.uniform(3, 6),
            (150 + shade, 140 + shade, 185 + shade),
            gravity=120.0,
        ))

def spawn_sparkle(particles, x, y):
    for _ in range(14):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(80, 260)
        particles.append(Particle(
            x, y,
            math.cos(angle) * speed, math.sin(angle) * speed,
            random.uniform(0.3, 0.6), random.uniform(3, 6),
            random.choice(((170, 235, 255), (255, 255, 255), GEM_COLOR)),
            gravity=100.0,
            shape="square",
        ))

class Stain:
    def __init__(self, x, y, power, platform):
        self.x = x
        self.y = y
        self.w = 18 + 22 * power
        self.platform = platform
        self.life = 4.0
        self.max_life = 4.0
        self.shade = random.randint(-10, 10)

    def update(self, dt):
        self.life -= dt

    def draw(self, surf):
       t = max(self.life / self.max_life, 0.0)
       r = max(int(self.w * (0.7 + 0.3 * t) / 2), 2)
       alpha = int(110 * min(t / 0.5, 1.0))
       stain = pygame.Surface((r * 2, 0.5 * r), pygame.SRCALPHA)
       color = (SLIME_COLOR[0] + self.shade, SLIME_COLOR[1], SLIME_COLOR[2] + self.shade, alpha)
       pygame.draw.circle(stain, color, (r, 0), r, draw_bottom_left=True, draw_bottom_right=True)
       surf.set_clip(self.platform)
       surf.blit(stain, stain.get_rect(midtop=(self.x, self.y)))
       surf.set_clip(None)

class Gem:
    def __init__(self, x, y):
        self.x = x
        self.y = y + 10
        self.phase = random.uniform(0, 6.28)

    def draw(self, surf, t):
        bob = 4 * math.sin(t * 3 + self.phase)
        r = 11 * (1.0 + 0.1 * math.sin(t * 5 + self.phase))
        cx, cy = self.x, self.y + bob
        pts = [(cx, cy -r), (cx + r * 0.8, cy), (cx, cy + r), (cx - r * 0.8, cy)]
        pygame.draw.polygon(surf, GEM_COLOR, pts)
        pygame.draw.polygon(surf, GEM_OUTLINE, pts, 2)
        pygame.draw.line(surf, (235, 250, 255), (cx - r * 0.3, cy - r * 0.15), (cx, cy -r * 0.55), 2)

class Blob:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.vy = 0.0
        self.radius = 28
        self.on_ground = False
        self.charge = 0.0
        self.sx = 1.0
        self.sy = 1.0
        self.vsx = 0.0
        self.vsy = 0.0
        self.landed_speed = 0.0
        self.vx = 0.0
        self.lean = 0.0
        self.vlean = 0.0
        self.charge_started = False
        self.blink_timer = random.uniform(1.5, 3.5)
        self.blink_t = 0.0

    def handle_jump(self, holding, dt):
        self.charge_started = False
        self.jumped = False
        if self.on_ground and holding:
            if self.charge == 0:
                self.charge_started = True
            self.charge = min(self.charge + dt, MAX_CHARGE)
        elif self.charge > 0:
            if self.on_ground:
                t = self.charge / MAX_CHARGE
                self.vy = -(MIN_JUMP + (MAX_JUMP - MIN_JUMP) * t)
                self.jumped = True
            self.charge = 0.0

    def handle_move(self, direction, dt):
        if self.on_ground and self.charge > 0:
            direction = 0
        target = direction * MOVE_SPEED
        rate = GROUND_ACCEL if self.on_ground else AIR_ACCEL
        self.vx += (target - self.vx) * min(rate * dt, 1.0)

    def update(self, dt, platforms):
        was_grounded = self.on_ground
        self.landed_speed = 0.0
        prev_y = self.y
        self.vy += GRAVITY * dt
        self.y += self.vy * dt
        self.x += self.vx * dt
        self.x = max(self.radius, min(W - self.radius, self.x))
        self.jumped = False

        self.on_ground = False
        if self.vy >= 0:
            for p in platforms:
                over = p.left - self.radius * 0.5 < self.x < p.right + self.radius * 0.5
                if over and prev_y <= p.top <= self.y:
                    if not was_grounded:
                        self.landed_speed = self.vy
                    self.y = p.top
                    self.vy = 0.0
                    self.on_ground = True
                    break

    def update_squash(self, dt):
        if self.on_ground:
            t = self.charge / MAX_CHARGE
            target_y = 1.0 - 0.35 * t
        else:
            target_y = 1.0 + min(abs(self.vy) / 2500.0, 0.35)
        target_x = 1.0 / target_y

        self.vsx += (SPRING_K * (target_x - self.sx) - SPRING_D * self.vsx) * dt
        self.sx += self.vsx * dt
        self.vsy += (SPRING_K * (target_y - self.sy) - SPRING_D * self.vsy) * dt
        self.sy += self.vsy * dt

    def update_lean(self, dt):
        target = -self.vx * 0.009
        self.vlean += (250.0 * (target - self.lean) - 14.0 * self.vlean) * dt
        self.lean += self.vlean * dt

    def update_blink(self, dt):
        if self.blink_t > 0:
            self.blink_t -= dt
        else:
            self.blink_timer -= dt
            if self.blink_timer <= 0:
                self.blink_t = 0.12
                self.blink_timer = random.uniform(1.5, 4.0)

    def draw(self, surf):
        w = int(self.radius * 2 * self.sx)
        h = int(self.radius * 2 * self.sy)
        pts = []
        for i in range(24):
            a = 2 * math.pi * i / 24
            px = math.cos(a) * w / 2
            py = math.sin(a) * h / 2
            height_frac = (h / 2 - py) / h
            pts.append((self.x + px + self.lean * height_frac, self.y - h / 2 + py))
        pygame.draw.polygon(surf, SLIME_COLOR, pts)
        pygame.draw.polygon(surf, OUTLINE_COLOR, pts, 3)
        self.draw_eyes(surf, w, h)

    def draw_eyes(self, surf, w, h):
        frac = 0.62
        cy = self.y - h * frac
        cx = self.x + self.lean * frac
        look_x = max(-1.0, min(1.0, self.vx / MOVE_SPEED))
        look_y = max(-1.0, min(1.0, self.vy / 1000.0))
        open_amt = 0.15 if self.blink_t > 0 else 1.0
        ew = max(int(w * 0.2), 4)
        eh = max(int(h * 0.26 * open_amt), 2)
        for side in (-1, 1):
            ex = cx + side * w * 0.2 + look_x * 3
            ey = cy + look_y * 2
            eye = pygame.Rect(0, 0, ew, eh)
            eye.center = (ex, ey)
            pygame.draw.ellipse(surf, (240, 245, 240), eye)
            pygame.draw.ellipse(surf, OUTLINE_COLOR, eye, 2)
            if open_amt > 0.5:
                pr = max(int(ew * 0.23), 2)
                px = int(ex + look_x * ew * 0.3)
                py = int(ey + look_y * eh * 0.3)
                pygame.draw.circle(surf, OUTLINE_COLOR, (px, py), pr)

    def draw_charge_bar(self, surf):
        if self.charge <= 0:
            return
        t = self.charge / MAX_CHARGE
        w, h = 60, 8
        x = self.x - w // 2
        y = self.y - self.radius * 2 - 20
        pygame.draw.rect(surf, (50, 45, 80), (x, y, w, h), border_radius=4)
        color = (255, 220 - int(120 * t), 80)
        pygame.draw.rect(surf, color, (x, y, int(w * t), h), border_radius=4)


async def main():
    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Slime Bouncer")
    clock = pygame.time.Clock()
    sounds = build_sounds()
    music = make_music()
    music.set_volume(0.35)
    music.play(loops=-1)
    music_on = True
    stains = []

    gems_got = 0
    combo = 0
    combo_timer = 0.0
    gem_pop = 0.0

    level_time = 0.0
    stars_earned = 0
    stars_shown = 0

    bg = make_background()
    far_hills = make_hills((48, 36, 84), 360, 30, 0.006, 0.0)
    near_hills = make_hills((36, 28, 66), 420, 24, 0.009, 2.0)
    stars = [
        (random.uniform(0, W), random.uniform(0,300),
            random.choice((1, 2, 2, 3)), random.uniform(0, 6.28))
        for _ in range(70)
    ]

    scene = pygame.Surface((W, H))
    shake = 0.0
    trail_timer = 0.0
    particles = []
    level_index = 0
    platforms, goal, start, gems = build_level(level_index)
    blob = Blob(*start)
    goal_hit = False
    time_s = 0.0
    hitstop = 0.0

    font_big = pygame.font.Font(None, 96)
    font_small = pygame.font.Font(None, 32)
    win_text = font_big.render("Nice!", True, (255, 220, 80))
    run_time = 0.0
    win_t = 0.0
    best_time = load_best()

    trans = None
    trans_t = 0.0
    pending = None
    overlay = pygame.Surface((W, H), pygame.SRCALPHA)
    TRANS_TIME = 0.35

    state = "title"
    title_t = 0.0
    title_text = font_big.render("SLIME BOUNCER", True, (120, 230, 140))
    dim = pygame.Surface((W, H), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 110))

    cam_zoom = 1.0

    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 1 / 30)
        time_s += dt
        real_dt = dt

        if hitstop > 0:
            hitstop -= dt
            dt = 0

        if goal_hit:
            win_t += dt
        elif state == "play" and trans is None:
            run_time += dt
            level_time += dt

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False

            if event.type == pygame.KEYDOWN and event.key == pygame.K_m:
                music_on = not music_on
                music.set_volume(0.35 if music_on else 0.0)

            if event.type == pygame.KEYDOWN and trans is None:
                if event.key == pygame.K_r:
                    pending = "restart"
                elif event.key == pygame.K_RETURN and state == "title":
                    pending = "start"
                elif (event.key == pygame.K_RETURN and goal_hit and win_t > 0.8 and level_index < len(LEVELS) - 1):
                    pending = "next"
                if pending:
                    trans = "out"
                    trans_t = 0.0



        holding = pygame.key.get_pressed()[pygame.K_SPACE]

        if trans is not None:
            trans_t += real_dt / TRANS_TIME
            if trans == "out" and trans_t >= 1.0:
                if pending == "next":
                    level_index += 1
                elif pending == "start":
                    state = "play"
                    level_index = 0
                    run_time = 0.0
                elif pending == "restart" and (goal_hit and level_index == len(LEVELS) - 1):
                        level_index = 0
                        run_time = 0.0
                platforms, goal, start, gems = build_level(level_index)
                blob = Blob(*start)
                goal_hit = False
                win_t = 0.0
                stains.clear()
                particles.clear()
                gems_got = 0
                level_time = 0.0
                stars_shown = 0
                combo = 0
                pending = None
                trans = "in"
                trans_t = 0.0
            elif trans == "in" and trans_t >= 1.0:
                trans = None


        if state != "play" or trans is not None:
            holding = False
        blob.handle_jump(holding, dt)
        if blob.jumped:
            random.choice(sounds["jump"]).play()
            jump_power = (-blob.vy - MIN_JUMP) / (MAX_JUMP - MIN_JUMP)
            spawn_dust(particles, blob.x, blob.y, jump_power)
        if blob.charge_started:
            sounds["charge"][0].play()
        if blob.charge == 0:
            sounds["charge"][0].stop()
        keys = pygame.key.get_pressed()
        direction = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        if state != "play" or trans is not None:
            direction = 0
        blob.handle_move(direction, dt)
        blob.update(dt, platforms)
        blob.update_squash(dt)
        blob.update_lean(dt)
        blob.update_blink(dt)
        blob_rect = pygame.Rect(0, 0, 40, 50)
        blob_rect.midbottom = (blob.x, blob.y)
        combo_timer -= dt
        if combo_timer <= 0:
            combo = 0
        for g in gems[:]:
            if not goal_hit and math.hypot(blob.x - g.x, (blob.y - 25) - g.y) < 34:
                gems.remove(g)
                gems_got += 1
                combo += 1
                combo_timer = 1.5
                sounds["gem"][min(combo - 1, len(sounds["gem"]) - 1)].play()
                spawn_sparkle(particles, g.x, g.y)
                gem_pop = 1.0
        if not goal_hit and blob_rect.colliderect(goal):
            goal_hit = True
            spawn_confetti(particles, goal.centerx, goal.centery)
            sounds["goal"][0].play()
            shake = 18.0
            if level_index == len(LEVELS) - 1 and (best_time is None or run_time < best_time):
                    best_time = run_time
                    save_best(best_time)
            gold, silver = LEVELS[level_index]["par"]
            stars_earned = 3 if level_time <= gold else 2 if level_time <= silver else 1
            stars_shown = 0
        if goal_hit:
            for i in range(stars_earned):
                if stars_shown == i and win_t > 0.5 + i * 0.3:
                    sounds["star"][i].play()
                    spawn_sparkle(particles, W // 2 + (i - 1) * 70, H // 2 + 85)
                    stars_shown += 1
        if blob.landed_speed > 0:
            power = min(blob.landed_speed / 1500.0, 1.0)
            blob.sy = 1.0 - 0.4 * power
            blob.sx = 1.0 / blob.sy
            blob.vsy = 0.0
            blob.vsx = 0.0
            spawn_splat(particles, blob.x, blob.y, power)
            for plat in platforms:
                if abs(plat.top - blob.y) < 1 and plat.left - 14 < blob.x < plat.right + 14:
                    stains.append(Stain(blob.x, blob.y, power, plat))
                    stains = stains[-30:]
                    break
            snd = random.choice(sounds["land"])
            snd.set_volume(0.3 + 0.7 * power)
            snd.play()
            shake = max(shake, 14.0 * power)
            if power > 0.5:
                hitstop = 0.03 + 0.05 * power
        speed = math.hypot(blob.vx, blob.vy)
        trail_timer -= dt
        if speed > 120 and trail_timer <= 0:
            trail_timer = 0.025
            shade = random.randint(-20, 20)
            particles.append(Particle(
                blob.x + random.uniform(-6, 6),
                blob.y - random.uniform(4, 20),
                -blob.vx * 0.1, random.uniform(-30, 10),
                random.uniform(0.3, 0.6), random.uniform(4, 8),
                (56 + shade, 150, 84 + shade),
                gravity=250.0,
            ))

        for p in particles:
            p.update(dt)
        for s in stains:
            s.update(dt)
        stains  = [s for s in stains if s.life > 0]
        shake = max(shake - 50.0 * dt, 0.0)
        gem_pop = max(gem_pop - dt * 4.0, 0.0)
        particles = [p for p in particles if p.life > 0]
        zoom_target = 1.0 + 0.04 * (blob.charge / MAX_CHARGE)
        cam_zoom += (zoom_target - cam_zoom) * min(8.0 * dt, 1.0)
        scene.blit(bg, (0, 0))
        shift = blob.x - W / 2
        for star in stars:
            bright = 0.5 + 0.5 * math.sin(time_s * 2 + star[3])
            v = int(120 + 120 * bright)
            pygame.draw.rect(scene, (v, v, min(v + 30, 255)),
                (star[0] - shift * 0.02, star[1], star[2], star[2]))

        scene.blit(far_hills, (-60 - shift * 0.04, 0))
        scene.blit(near_hills, (-60 - shift * 0.1, 0))
        for p in platforms:
            pygame.draw.rect(scene, (60, 50, 90), p, border_radius=4)
        for s in stains:
            s.draw(scene)
        for g in gems:
            g.draw(scene, time_s)
        for p in particles:
            p.draw(scene)

        if not goal_hit:
            pulse = 1.0 + 0.12 * math.sin(time_s * 6)
            cx = goal.centerx
            cy = goal.centery + 4 * math.sin(time_s * 3)
            r = 16 * pulse
            diamond = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            pygame.draw.polygon(scene, (255, 220, 80), diamond)
        blob.draw(scene)
        blob.draw_charge_bar(scene)

        ox = 0
        oy = int(random.uniform(-shake, shake))

        if cam_zoom > 1.002:
            zw, zh = int(W * cam_zoom), int(H * cam_zoom)
            zoomed = pygame.transform.smoothscale(scene, (zw, zh))
            fx = max(0.0, min(1.0, blob.x / W))
            fy = max(0.0, min(1.0, (blob.y - 30) / H))
            screen.blit(zoomed, (ox - int((zw - W) * fx), oy - int((zh - H) * fy)))
        else:
            screen.blit(scene, (ox, oy))

        timer_img = font_small.render(f"{run_time:.2f}s", True, (230, 225, 255))
        screen.blit(timer_img, (20, 16))
        if best_time is not None:
            best_img = font_small.render(f"best {best_time:.2f}s", True, (255, 220, 80))
            screen.blit(best_img, (20, 44))
            lvl_img = font_small.render(f"level {level_index + 1}/{len(LEVELS)}", True, (230, 225, 255))
            screen.blit(lvl_img, (W - lvl_img.get_width() - 20, 16))

        gem_total = len(LEVELS[level_index]["gems"])
        gem_img = font_small.render(f"gems {gems_got}/{gem_total}", True, GEM_COLOR)
        if gem_pop > 0:
            k = 1.0 + 0.5 * gem_pop
            gem_img = pygame.transform.smoothscale(gem_img, (int(gem_img.get_width() * k), int(gem_img.get_height() * k)))
        screen.blit(gem_img, gem_img.get_rect(topright=(W - 20, 44)))
        draw_speaker(screen, 20, H - 28, music_on)

        if goal_hit:
            t = min(win_t / 0.8, 1.0)
            s = max(1 - math.exp(-6 * t) * math.cos(12 * t), 0.01)
            tw = max(int(win_text.get_width() * s), 1)
            th = max(int(win_text.get_height() * s), 1)
            img = pygame.transform.smoothscale(win_text, (tw, th))
            screen.blit(img, img.get_rect(center=(W // 2, H // 2 - 40)))
            if win_t > 0.8:
                if level_index < len(LEVELS) - 1:
                    msg = "press ENTER for the next level"
                else:
                    msg = "all clear! press R to play again"
                hint = font_small.render(msg, True, (230, 225, 255))
                screen.blit(hint, hint.get_rect(center=(W // 2, H // 2 + 20)))

            if win_t > 0.4:
                for i in range(3):
                    cx = W // 2 + (i - 1) * 70
                    cy = H // 2 + 85
                    pts = star_points(cx, cy, 28)
                    pygame.draw.polygon(screen, (50, 45, 80), pts)
                    pygame.draw.polygon(screen, (30, 24, 50), pts, 3)
                    pop_t = win_t - (0.5 + i * 0.35)
                    if i < stars_earned and pop_t > 0:
                        s = max(1 - math.exp(-8 * pop_t) * math.cos(14 * pop_t), 0.01)
                        pts = star_points(cx, cy, 28 * s)
                        pygame.draw.polygon(screen, (255, 220, 80), pts)
                        pygame.draw.polygon(screen, (30, 24, 50), pts, 3)
                        pop_t = win_t - (0.5 + i * 0.35)
                        if i < stars_earned and pop_t > 0:
                            s = max(1 - math.exp(-8 * pop_t) * math.cos(14 * pop_t), 0.01)
                            pts = star_points(cx, cy, 28 * s)
                            pygame.draw.polygon(screen, (255, 220, 80), pts)
                            pygame.draw.polygon(screen, (30, 24, 50), pts, 3)
                gold, silver = LEVELS[level_index]["par"]
                info = font_small.render(f"{level_time:.2f}s | Silver: {silver:.0f}s | Gold: {gold:.0f}s ", True, (230, 225, 255))
                screen.blit(info, info.get_rect(center=(W // 2, H // 2 + 140)))


        if state == "title":
            title_t += dt
            screen.blit(dim, (0, 0))
            hop = abs(math.sin(title_t * 3))
            squish = max(0.0, 1.0 - hop * 6) * 0.25
            tw = int(title_text.get_width() * (1 + squish))
            th = int(title_text.get_height() * (1 - squish))
            img = pygame.transform.smoothscale(title_text, (tw, th))
            screen.blit(img, img.get_rect(midbottom=(W // 2, H // 2 - hop * 50)))
            if int(title_t * 2) % 2 == 0:
                hint = font_small.render("press ENTER to start", True, (230, 225, 255))
                screen.blit(hint, hint.get_rect(center=(W // 2, H // 2 + 40)))

        if trans is not None:
            k = min(trans_t, 1.0)
            k = k * k * (3 - 2 * k)
            max_r = math.hypot(W, H)
            r = max_r * (1 - k) if trans == "out" else max_r * k
            overlay.fill((10, 8, 20, 255))
            pygame.draw.circle(overlay, (0, 0, 0, 0), (int(blob.x), int(blob.y - 30)), int(r))
            screen.blit(overlay, (0, 0))

        pygame.display.flip()
        await asyncio.sleep(0)

    pygame.quit()

asyncio.run(main())
