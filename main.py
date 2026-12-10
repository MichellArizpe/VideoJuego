import math
import os
import random
import struct
import sys
import wave
from pathlib import Path

import pygame
import pytmx

ROOT = Path(__file__).resolve().parent
WIDTH, HEIGHT = 960, 640
TILE = 32
MAP_WIDTH, MAP_HEIGHT = 80, 20
FPS = 60
AUDIO_VERSION = "rush"
LEVELS = [
    {"name": "Muelle de llegada", "subtitle": "Una señal sigue activa entre los restos.", "sky": (11, 27, 38), "ground": (43, 91, 91), "glow": (91, 229, 184), "music": 110},
    {"name": "Jardines de micelio", "subtitle": "La colonia crecio donde no debia.", "sky": (22, 35, 40), "ground": (54, 105, 75), "glow": (177, 235, 119), "music": 146},
    {"name": "Fundicion solar", "subtitle": "El calor atrae a los centinelas.", "sky": (42, 27, 25), "ground": (112, 66, 49), "glow": (255, 180, 90), "music": 82},
    {"name": "Archivo sumergido", "subtitle": "Encuentra la llave antes de que suba el agua.", "sky": (15, 34, 52), "ground": (43, 85, 111), "glow": (100, 201, 238), "music": 174},
    {"name": "Nucleo de la aurora", "subtitle": "Una ultima puerta separa la tripulacion del hogar.", "sky": (31, 26, 48), "ground": (85, 67, 117), "glow": (238, 120, 171), "music": 98},
]
DIFFICULTIES = ["Cadete", "Explorador", "Veterano"]
RESOLUTIONS = [(800, 600), (960, 640), (1280, 720)]


def make_wav(path, frequency, duration, volume=0.25, ambient=False, sound_name=""):
    rate = 22050
    frames = int(rate * duration)
    rng = random.Random(int(frequency * 100 + duration * 100))
    music_notes = (
        1, 1.122, 1.26, 1.498, 1.26, 1.122, 1.335, 1.498,
        1, 1.26, 1.498, 1.682, 1.498, 1.26, 1.122, 1.26,
    )
    effect_notes = {
        "start": (1, 1.25, 1.5, 2),
        "pickup": (1, 1.5, 2),
        "switch": (1, .8, 1.5),
        "exit": (1, 1.25, 1.5, 2),
        "win": (1, 1.25, 1.5, 2),
        "lose": (1, .8, .65, .5),
    }
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        samples = bytearray()
        for index in range(frames):
            time = index / rate
            progress = time / duration
            envelope = min(1.0, time / .012, (duration - time) / .025)
            if ambient:
                beat = time / .115
                beat_number = int(beat)
                beat_phase = beat % 1
                step = beat_number % 16
                note_index = (step * 3) % len(music_notes)
                lead_pitch = frequency * music_notes[note_index] * 3
                lead_phase = (time * lead_pitch) % 1
                lead = (.46 if lead_phase < .5 else -.46) if beat_phase < .72 else 0
                bass_index = (beat_number // 4) % 4
                bass_ratios = (1, 1.26, 1.5, 1.12)
                bass_pitch = frequency * bass_ratios[bass_index] * 1.3
                bass_phase = (time * bass_pitch) % 1
                bass = (.3 if bass_phase < .5 else -.3) if beat_phase < .85 else 0
                kick = 0
                if beat_number % 4 == 0:
                    kick = math.sin(2 * math.pi * (92 - beat_phase * 42) * time)
                    kick *= math.exp(-beat_phase * 13) * .36
                snare = 0
                if step % 8 == 4 and beat_phase < .18:
                    snare = rng.uniform(-.42, .42) * math.exp(-beat_phase * 22)
                hat = rng.uniform(-.12, .12) * math.exp(-beat_phase * 35)
                tone = lead + bass + kick + snare + hat
            elif sound_name == "shot":
                pitch = frequency * (1 - .65 * progress)
                phase = (time * pitch) % 1
                pulse = .65 if phase < .5 else -.65
                tone = pulse * .72 + rng.uniform(-.28, .28)
                envelope *= math.exp(-7 * progress)
            elif sound_name == "hit":
                pitch = frequency * (1 - .5 * progress)
                phase = (time * pitch) % 1
                tone = (phase * 2 - 1) * .72 + rng.uniform(-.16, .16)
            elif sound_name == "jump":
                pitch = frequency * (1 + 1.8 * progress)
                phase = (time * pitch) % 1
                tone = .65 if phase < .5 else -.65
                envelope *= 1 - .55 * progress
            elif sound_name == "alert":
                notes = (1, 1.5, 1.2, 1.8)
                note_index = int(time / .08) % len(notes)
                pitch = frequency * notes[note_index]
                phase = (time * pitch) % 1
                tone = .68 if phase < .5 else -.68
            elif sound_name in effect_notes:
                notes = effect_notes[sound_name]
                note_index = min(int(progress * len(notes)), len(notes) - 1)
                note_phase = (progress * len(notes)) % 1
                pitch = frequency * notes[note_index]
                phase = (time * pitch) % 1
                pulse = .65 if phase < .5 else -.65
                tone = pulse * min(1, note_phase * 12, (1 - note_phase) * 12)
            else:
                phase = (time * frequency) % 1
                tone = .6 if phase < .5 else -.6
                envelope *= 1 - progress
            value = int(max(-1, min(1, tone * volume * envelope)) * 32767)
            samples.extend(struct.pack("<h", value))
        output.writeframes(samples)


def create_spritesheets():
    player_path = ROOT / "assets" / "player_spritesheet_5f.png"
    if not player_path.exists():
        sheet = pygame.Surface((32 * 5, 48 * 5), pygame.SRCALPHA)
        states = ("idle", "walk", "jump", "shoot", "hurt")
        for row, state in enumerate(states):
            for frame_index in range(5):
                frame = pygame.Surface((32, 48), pygame.SRCALPHA)
                stride = (-2, -1, 0, 1, 2)[frame_index] if state == "walk" else 0
                bob = (0, -1, -1, 0, 1)[frame_index] if state == "idle" else 0
                suit = (221, 231, 217) if state != "hurt" else (239, 116, 100)
                pygame.draw.rect(frame, (48, 73, 76), (5, 17 + bob, 6, 18), border_radius=2)
                pygame.draw.rect(frame, suit, (8, 15 + bob, 17, 22), border_radius=5)
                pygame.draw.rect(frame, (71, 133, 129), (10, 21 + bob, 12, 9), border_radius=3)
                pygame.draw.rect(frame, (47, 69, 73), (8, 34 + bob, 7, 11), border_radius=2)
                pygame.draw.rect(frame, (47, 69, 73), (18, 34 + bob, 7, 11), border_radius=2)
                if state == "walk":
                    pygame.draw.rect(frame, (35, 54, 60), (7 + stride, 39, 8, 6), border_radius=2)
                    pygame.draw.rect(frame, (35, 54, 60), (18 - stride, 39, 8, 6), border_radius=2)
                elif state == "jump":
                    pygame.draw.rect(frame, (35, 54, 60), (6 + frame_index % 2, 34, 8, 6), border_radius=2)
                    pygame.draw.rect(frame, (35, 54, 60), (18 - frame_index % 2, 34, 8, 6), border_radius=2)
                    pygame.draw.line(frame, suit, (8, 21), (3, 15 + frame_index % 2), 4)
                    pygame.draw.line(frame, suit, (23, 21), (28, 15 + frame_index % 2), 4)
                pygame.draw.rect(frame, suit, (5, 19 + bob, 5, 12), border_radius=2)
                pygame.draw.rect(frame, suit, (23, 19 + bob, 5, 12), border_radius=2)
                pygame.draw.rect(frame, (91, 154, 156), (7, 7 + bob, 18, 12), border_radius=5)
                pygame.draw.rect(frame, (45, 80, 87), (10, 10 + bob, 12, 6), border_radius=3)
                pygame.draw.rect(frame, (245, 196, 111), (12, 2 + bob, 9, 6), border_radius=3)
                if state == "shoot":
                    pygame.draw.rect(frame, (62, 75, 78), (24, 23, 7, 4))
                    if frame_index in (0, 2):
                        pygame.draw.rect(frame, (255, 219, 112), (29, 21, 3, 8))
                elif state == "hurt":
                    for spark_x, spark_y in ((3, 9), (27, 16), (4, 31), (26, 34)):
                        pygame.draw.rect(frame, (255, 91, 86), (spark_x, spark_y, 3, 3))
                sheet.blit(frame, (frame_index * 32, row * 48))
        pygame.image.save(sheet, player_path)

    enemy_path = ROOT / "assets" / "enemy_spritesheet_5f.png"
    if not enemy_path.exists():
        sheet = pygame.Surface((32 * 5, 40 * 3), pygame.SRCALPHA)
        enemy_colors = ((220, 111, 82), (242, 185, 87), (148, 162, 222))
        for row, color in enumerate(enemy_colors):
            for frame_index in range(5):
                frame = pygame.Surface((32, 40), pygame.SRCALPHA)
                bob = (0, -1, 0, 1, 2)[frame_index]
                if row == 0:
                    pygame.draw.rect(frame, color, (5, 9 + bob, 22, 25), border_radius=6)
                    pygame.draw.rect(frame, (63, 47, 51), (8, 15 + bob, 16, 7), border_radius=3)
                    pygame.draw.rect(frame, (248, 231, 189), (11, 17 + bob, 3, 3))
                    pygame.draw.rect(frame, (248, 231, 189), (19, 17 + bob, 3, 3))
                    pygame.draw.rect(frame, (48, 52, 59), (7 + frame_index % 2, 32, 7, 7))
                    pygame.draw.rect(frame, (48, 52, 59), (19 - frame_index % 2, 32, 7, 7))
                elif row == 1:
                    pygame.draw.rect(frame, color, (6, 11 + bob, 20, 23), border_radius=5)
                    pygame.draw.polygon(frame, color, ((7, 13 + bob), (3, 5 + bob), (12, 11 + bob)))
                    pygame.draw.polygon(frame, color, ((25, 13 + bob), (29, 5 + bob), (20, 11 + bob)))
                    pygame.draw.rect(frame, (63, 47, 51), (9, 17 + bob, 14, 7), border_radius=3)
                    pygame.draw.rect(frame, (255, 236, 170), (12, 19 + bob, 3, 3))
                    pygame.draw.rect(frame, (255, 236, 170), (19, 19 + bob, 3, 3))
                else:
                    pygame.draw.ellipse(frame, color, (4, 11 + bob, 24, 19))
                    pygame.draw.rect(frame, color, (1, 19 + bob, 7, 3))
                    pygame.draw.rect(frame, color, (24, 19 + bob, 7, 3))
                    pygame.draw.rect(frame, (58, 60, 82), (9, 16 + bob, 14, 7), border_radius=3)
                    pygame.draw.rect(frame, (242, 236, 190), (13, 18 + bob, 6, 3))
                    pygame.draw.rect(frame, (118, 135, 192), (11, 31 + bob, 10, 2))
                sheet.blit(frame, (frame_index * 32, row * 40))
        pygame.image.save(sheet, enemy_path)


def write_tmx(path, level_index):
    rng = random.Random(912 + level_index)
    grid = [[0 for _ in range(MAP_WIDTH)] for _ in range(MAP_HEIGHT)]
    for x in range(MAP_WIDTH):
        grid[18][x] = grid[19][x] = 1
    for start in range(8, MAP_WIDTH - 8, 11):
        for x in range(start, min(start + 4, MAP_WIDTH - 3)):
            grid[13 - (start // 11 % 2)][x] = 2
    for _ in range(23):
        x, y = rng.randrange(3, MAP_WIDTH - 3), rng.randrange(5, 12)
        if grid[y][x] == 0:
            grid[y][x] = 3
    objects = []
    object_id = 1

    def add(name, x, y, width, height, properties=None):
        nonlocal object_id
        objects.append((object_id, name, x, y, width, height, properties or {}))
        object_id += 1

    enemy_types = ["walker", "scout", "drone"]
    for enemy_index, x in enumerate((430, 790, 1120, 1630, 2030)):
        kind = enemy_types[(enemy_index + level_index) % len(enemy_types)]
        add(f"enemy_{kind}", x, 18 * TILE - 38, 30, 38, {"patrol": str(95 + (enemy_index % 2) * 55)})
    for item_index, (name, x) in enumerate((("medkit", 350), ("ammo", 670), ("key", 1280), ("cell", 1780), ("ammo", 2230))):
        add(f"item_{name}", x + level_index * 13, 18 * TILE - 42 - (item_index % 2) * 92, 24, 24)
    add("switch", 1350 + level_index * 8, 18 * TILE - 40, 30, 40)
    add("door", 1430, 18 * TILE - 112, 42, 112)
    add("mover", 900, 12 * TILE, 112, 16, {"range": "150"})
    add("exit", (MAP_WIDTH - 4) * TILE, 18 * TILE - 70, 52, 70)
    add("spawn", 72, 18 * TILE - 42, 30, 42)
    csv = ",".join(str(gid) for row in grid for gid in row)
    xml = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<map version="1.10" tiledversion="1.10.2" orientation="orthogonal" renderorder="right-down" width="{MAP_WIDTH}" height="{MAP_HEIGHT}" tilewidth="{TILE}" tileheight="{TILE}" infinite="0">',
        f'<tileset firstgid="1" name="bruma_tiles" tilewidth="{TILE}" tileheight="{TILE}" tilecount="4" columns="4"><image source="../assets/tiles.png" width="{TILE * 4}" height="{TILE}"/></tileset>',
        f'<layer id="1" name="ground" width="{MAP_WIDTH}" height="{MAP_HEIGHT}"><data encoding="csv">{csv}</data></layer>',
        '<objectgroup id="2" name="entities">',
    ]
    for obj_id, name, x, y, width, height, properties in objects:
        props = ""
        if properties:
            props = "<properties>" + "".join(f'<property name="{key}" value="{value}"/>' for key, value in properties.items()) + "</properties>"
        xml.append(f'<object id="{obj_id}" name="{name}" x="{x}" y="{y}" width="{width}" height="{height}">{props}</object>')
    xml.extend(["</objectgroup>", "</map>"])
    path.write_text("\n".join(xml), encoding="utf-8")


def ensure_assets():
    (ROOT / "assets" / "audio").mkdir(parents=True, exist_ok=True)
    (ROOT / "maps").mkdir(exist_ok=True)
    create_spritesheets()
    atlas_path = ROOT / "assets" / "tiles.png"
    if not atlas_path.exists():
        atlas = pygame.Surface((TILE * 4, TILE), pygame.SRCALPHA)
        colors = [(53, 78, 82), (83, 123, 108), (33, 48, 57), (210, 183, 108)]
        for tile_id, color in enumerate(colors):
            area = pygame.Rect(tile_id * TILE, 0, TILE, TILE)
            pygame.draw.rect(atlas, color, area)
            if tile_id == 0:
                pygame.draw.rect(atlas, (111, 153, 135), (area.x, area.y, TILE, 5))
                for dot_x in (7, 23):
                    pygame.draw.circle(atlas, (34, 54, 59), (area.x + dot_x, 19), 2)
            elif tile_id == 1:
                pygame.draw.rect(atlas, (145, 189, 142), (area.x, area.y, TILE, 4))
                pygame.draw.line(atlas, (55, 88, 72), (area.x + 5, 15), (area.x + 27, 15), 2)
            elif tile_id == 2:
                pygame.draw.rect(atlas, (69, 92, 99), (area.x + 4, 5, 24, 23), 2, border_radius=5)
                pygame.draw.circle(atlas, (129, 176, 176), (area.x + 16, 16), 3)
            else:
                pygame.draw.rect(atlas, (247, 224, 153), (area.x + 5, 5, 22, 22), 2)
        pygame.image.save(atlas, atlas_path)
    audio_dir = ROOT / "assets" / "audio"
    menu_path = audio_dir / f"menu_{AUDIO_VERSION}.wav"
    if not menu_path.exists():
        make_wav(menu_path, 196, 4.0, 0.1, ambient=True)
    for index, level in enumerate(LEVELS):
        path = audio_dir / f"level_{index + 1}_{AUDIO_VERSION}.wav"
        if not path.exists():
            make_wav(path, level["music"], 3.0, 0.12, ambient=True)
    for name, frequency, duration in [("start", 880, .28), ("alert", 740, .32), ("jump", 440, .18), ("shot", 260, .12), ("hit", 125, .27), ("pickup", 720, .16), ("switch", 560, .3), ("exit", 880, .5), ("win", 660, .8), ("lose", 95, .9)]:
        path = audio_dir / f"{name}_{AUDIO_VERSION}.wav"
        if not path.exists():
            make_wav(path, frequency, duration, sound_name=name)
    for index in range(len(LEVELS)):
        path = ROOT / "maps" / f"level_{index + 1}.tmx"
        if not path.exists():
            write_tmx(path, index)


class Audio:
    def __init__(self):
        self.enabled = False
        self.sounds = {}
        try:
            pygame.mixer.init()
            self.enabled = True
            for name in ("start", "alert", "jump", "shot", "hit", "pickup", "switch", "exit", "win", "lose"):
                self.sounds[name] = pygame.mixer.Sound(
                    str(ROOT / "assets" / "audio" / f"{name}_{AUDIO_VERSION}.wav")
                )
        except pygame.error:
            self.enabled = False

    def effect(self, name):
        if self.enabled and name in self.sounds:
            self.sounds[name].play()

    def set_effects_volume(self, volume):
        if self.enabled:
            for sound in self.sounds.values():
                sound.set_volume(volume)

    def stop_music(self):
        if self.enabled:
            pygame.mixer.music.stop()

    def menu_music(self, volume, enabled=True):
        if not enabled:
            self.stop_music()
            return
        if self.enabled:
            try:
                pygame.mixer.music.load(
                    str(ROOT / "assets" / "audio" / f"menu_{AUDIO_VERSION}.wav")
                )
                pygame.mixer.music.set_volume(volume)
                pygame.mixer.music.play(-1)
            except pygame.error:
                pass

    def music(self, index, volume, enabled=True):
        if not enabled:
            self.stop_music()
            return
        if self.enabled:
            try:
                pygame.mixer.music.load(
                    str(ROOT / "assets" / "audio" / f"level_{index + 1}_{AUDIO_VERSION}.wav")
                )
                pygame.mixer.music.set_volume(volume)
                pygame.mixer.music.play(-1)
            except pygame.error:
                pass


class Player:
    def __init__(self, x, y):
        self.rect = pygame.Rect(x, y, 25, 42)
        self.vx = self.vy = 0
        self.grounded = True
        self.facing = 1
        self.health = 3
        self.invulnerable = 0
        self.state = "idle"
        self.frame = 0
        self.shoot_flash = 0

    def animate(self, state):
        self.state = state
        self.frame = 0 if state == "idle" else (self.frame + .25) % 4


class Enemy:
    def __init__(self, obj, difficulty):
        self.kind = obj.name.replace("enemy_", "")
        self.rect = pygame.Rect(int(obj.x), int(obj.y), max(25, int(obj.width)), max(32, int(obj.height)))
        self.origin_x = self.rect.x
        self.patrol = int(obj.properties.get("patrol", 120))
        self.speed = {"Cadete": 1.7, "Explorador": 2.1, "Veterano": 2.5}[difficulty]
        self.detection_range = 520
        self.direction = -1 if self.kind == "scout" else 1
        self.frame = random.random() * 4
        self.state = "patrol"
        self.health = 2 if self.kind == "drone" else 1

    def update(self, player, dt):
        self.frame = (self.frame + dt * 7) % 4
        distance = player.rect.centerx - self.rect.centerx
        speed_factor = 1
        if abs(distance) < self.detection_range:
            self.direction = 1 if distance > 0 else -1
            if self.kind == "drone":
                self.state = "alert"
                speed_factor = 1.25
                self.rect.y += math.sin(self.frame * 1.7) * .8
            elif self.kind == "scout":
                self.state = "charge"
                speed_factor = 1.8
            else:
                self.state = "chase"
                speed_factor = 1.45
        else:
            self.state = "patrol"
            if abs(self.rect.x - self.origin_x) > self.patrol:
                self.direction *= -1
        self.rect.x += round(self.direction * self.speed * speed_factor)


class Projectile:
    def __init__(self, x, y, direction):
        self.rect = pygame.Rect(x, y, 14, 5)
        self.vx = direction * 11
        self.life = 80


class Game:
    def __init__(self, self_test=False):
        pygame.init()
        self.screen = pygame.display.set_mode(RESOLUTIONS[1], pygame.RESIZABLE)
        pygame.display.set_caption("BRUMA CERO | Protocolo de rescate")
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 24)
        self.small = pygame.font.Font(None, 18)
        self.title_font = pygame.font.Font(None, 72)
        self.player_frames = self.load_sprite_frames(
            ROOT / "assets" / "player_spritesheet_5f.png", 32, 48, 5
        )
        self.enemy_frames = self.load_sprite_frames(
            ROOT / "assets" / "enemy_spritesheet_5f.png", 32, 40, 3
        )
        self.audio = Audio()
        self.config = {
            "volume": .65,
            "resolution": 1,
            "difficulty": 0,
            "controls": 0,
            "music": False,
        }
        self.audio.set_effects_volume(self.config["volume"])
        self.game_started = False
        self.mode = "menu"
        self.menu_choice = self.options_choice = 0
        self.level_index = self.score = self.deaths = self.elapsed = 0
        self.lives = 3
        self.inventory = []
        self.inventory_selected = 0
        self.projectiles = []
        self.alert_cooldown = 0
        self.transition = 0
        self.message = ""
        self.message_timer = 0
        self.load_level(0)
        self.audio.menu_music(self.config["volume"], self.config["music"])
        if not self_test:
            self.run()

    @staticmethod
    def load_sprite_frames(path, frame_width, frame_height, rows):
        sheet = pygame.image.load(str(path)).convert_alpha()
        columns = sheet.get_width() // frame_width
        return [
            [
                sheet.subsurface(
                    (column * frame_width, row * frame_height, frame_width, frame_height)
                ).copy()
                for column in range(columns)
            ]
            for row in range(rows)
        ]

    def load_level(self, index):
        self.level_index = index
        self.level = LEVELS[index]
        self.tmx = pytmx.load_pygame(str(ROOT / "maps" / f"level_{index + 1}.tmx"))
        self.world_width = self.tmx.width * TILE
        self.world_height = self.tmx.height * TILE
        self.tiles, self.platform_tiles = [], []
        for layer in self.tmx.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer):
                for y, row in enumerate(layer.data):
                    for x, gid in enumerate(row):
                        if gid:
                            target = self.platform_tiles if gid == 2 else self.tiles
                            target.append((x * TILE, y * TILE, self.tmx.get_tile_image_by_gid(gid), gid))
        self.enemies, self.pickups = [], []
        self.switch_rect = self.door_rect = self.mover = self.exit_rect = None
        spawn = (72, 18 * TILE - 42)
        for obj in self.tmx.objects:
            if obj.name.startswith("enemy_"):
                self.enemies.append(Enemy(obj, DIFFICULTIES[self.config["difficulty"]]))
            elif obj.name.startswith("item_"):
                self.pickups.append({"name": obj.name[5:], "rect": pygame.Rect(obj.x, obj.y, obj.width, obj.height), "phase": random.random() * 6})
            elif obj.name == "switch":
                self.switch_rect = pygame.Rect(obj.x, obj.y, obj.width, obj.height)
            elif obj.name == "door":
                self.door_rect = pygame.Rect(obj.x, obj.y, obj.width, obj.height)
            elif obj.name == "mover":
                self.mover = {"rect": pygame.Rect(obj.x, obj.y, obj.width, obj.height), "origin": obj.x, "range": int(obj.properties.get("range", 140)), "direction": 1}
            elif obj.name == "exit":
                self.exit_rect = pygame.Rect(obj.x, obj.y, obj.width, obj.height)
            elif obj.name == "spawn":
                spawn = (int(obj.x), int(obj.y))
        self.player = Player(*spawn)
        self.projectiles = []
        self.switch_on = False
        self.camera_x = self.level_time = 0
        self.alert_cooldown = 0
        if self.game_started:
            self.audio.music(index, self.config["volume"], self.config["music"])

    def solid_rects(self):
        rects = [
            pygame.Rect(x, y, TILE, TILE)
            for x, y, _, _ in self.tiles
            if y >= 18 * TILE
        ]
        if self.door_rect and not self.switch_on:
            rects.append(self.door_rect)
        return rects

    def move_player(self, dx, dy):
        self.player.rect.x += dx
        for block in self.solid_rects():
            if self.player.rect.colliderect(block):
                if dx > 0:
                    self.player.rect.right = block.left
                else:
                    self.player.rect.left = block.right
                self.player.vx = 0
        self.player.rect.y += dy
        self.player.grounded = False
        for block in self.solid_rects():
            if self.player.rect.colliderect(block):
                if dy > 0:
                    self.player.rect.bottom = block.top
                    self.player.grounded = True
                elif dy < 0:
                    self.player.rect.top = block.bottom
                self.player.vy = 0
        if dy == 0 and not self.player.grounded:
            for block in self.solid_rects():
                horizontal_overlap = (
                    self.player.rect.right > block.left
                    and self.player.rect.left < block.right
                )
                if self.player.rect.bottom == block.top and horizontal_overlap:
                    self.player.grounded = True
                    self.player.vy = 0
                    break
        for x, y, _, _ in self.platform_tiles:
            block = pygame.Rect(x, y, TILE, TILE)
            if self.player.rect.colliderect(block) and dy >= 0 and self.player.rect.bottom - dy <= block.top + 6:
                self.player.rect.bottom, self.player.vy, self.player.grounded = block.top, 0, True
            elif dy == 0 and self.player.rect.bottom == block.top and self.player.rect.right > block.left and self.player.rect.left < block.right:
                self.player.grounded = True
                self.player.vy = 0
        if self.mover:
            block = self.mover["rect"]
            if self.player.rect.colliderect(block) and dy >= 0 and self.player.rect.bottom - dy <= block.top + 8:
                self.player.rect.bottom, self.player.vy, self.player.grounded = block.top, 0, True
            elif dy == 0 and self.player.rect.bottom == block.top and self.player.rect.right > block.left and self.player.rect.left < block.right:
                self.player.grounded = True
                self.player.vy = 0

    def nearest(self, rect, maximum=78):
        return rect and self.player.rect.inflate(maximum * 2, maximum * 2).colliderect(rect)

    def interact(self):
        for item in self.pickups[:]:
            if self.nearest(item["rect"], 25):
                self.inventory.append(item["name"])
                self.pickups.remove(item)
                self.message, self.message_timer = f"{item['name'].upper()} guardado | Tab para inventario", 2.4
                self.audio.effect("pickup")
                return
        if self.switch_rect and not self.switch_on and self.nearest(self.switch_rect):
            self.switch_on = True
            self.message, self.message_timer = "Cerrojo abierto. La plataforma vuelve a tener energia.", 2.8
            self.audio.effect("switch")
            return
        if self.exit_rect and self.nearest(self.exit_rect, 40):
            if self.enemies:
                self.message = f"Zona hostil: quedan {len(self.enemies)} centinelas."
            elif not self.switch_on:
                self.message = "El portal requiere activar el interruptor."
            else:
                self.advance_level()
                return
            self.message_timer = 2.4

        if self.door_rect and not self.switch_on and self.nearest(self.door_rect, 24):
            self.message = "Barrera cerrada: activa la consola junto a la puerta con E."
            self.message_timer = 2.4

    def use_item(self):
        if not self.inventory:
            return
        self.inventory_selected %= len(self.inventory)
        item = self.inventory[self.inventory_selected]
        used = False
        if item == "medkit" and self.player.health < 3:
            self.player.health = min(3, self.player.health + 2)
            used = True
        elif item == "ammo":
            self.ammo = getattr(self, "ammo", 12) + 8
            used = True
        elif item == "cell" and self.player.health < 3:
            self.player.health += 1
            used = True
        elif item == "key" and not self.switch_on:
            self.switch_on = True
            used = True
        if used:
            self.inventory.pop(self.inventory_selected)
            self.inventory_selected = max(0, self.inventory_selected - 1)
            self.message, self.message_timer = f"Usaste: {item}", 1.8
            self.audio.effect("switch" if item == "key" else "pickup")

    def drop_item(self):
        if self.inventory:
            item = self.inventory.pop(self.inventory_selected % len(self.inventory))
            self.pickups.append({"name": item, "rect": pygame.Rect(self.player.rect.centerx, self.player.rect.centery, 24, 24), "phase": 0})
            self.inventory_selected = 0

    def shoot(self):
        self.ammo = getattr(self, "ammo", 12)
        if self.ammo <= 0:
            self.message, self.message_timer = "Sin municion. Busca una caja de suministros.", 1.5
            return
        self.ammo -= 1
        self.projectiles.append(Projectile(self.player.rect.centerx + self.player.facing * 12, self.player.rect.centery, self.player.facing))
        self.player.shoot_flash = .12
        self.audio.effect("shot")

    def hurt_player(self):
        if self.player.invulnerable > 0:
            return
        self.player.health -= 1
        self.player.invulnerable = 1.8 if self.config["difficulty"] == 0 else 1.2
        self.audio.effect("hit")
        if self.player.health <= 0:
            self.deaths += 1
            self.lives -= 1
            if self.lives <= 0:
                self.mode = "gameover"
                if self.audio.enabled:
                    pygame.mixer.music.stop()
                self.audio.effect("lose")
            else:
                spawn = next((obj for obj in self.tmx.objects if obj.name == "spawn"), None)
                self.player = Player(int(spawn.x), int(spawn.y)) if spawn else Player(72, 18 * TILE - 42)
                self.message, self.message_timer = "Reinicio de emergencia: perdiste una vida.", 2.8

    def advance_level(self):
        self.audio.effect("exit")
        if self.level_index == len(LEVELS) - 1:
            self.mode = "victory"
            self.audio.effect("win")
        else:
            self.transition, self.mode = 1.2, "transition"

    def start_game(self):
        self.game_started = True
        self.mode = "playing"
        self.audio.effect("start")
        self.audio.music(
            self.level_index, self.config["volume"], self.config["music"]
        )

    def tick(self, dt, keys):
        if self.mode not in ("playing", "transition"):
            return
        self.elapsed += dt
        self.level_time += dt
        self.message_timer = max(0, self.message_timer - dt)
        if self.mode == "transition":
            self.transition -= dt
            if self.transition <= 0:
                self.load_level(self.level_index + 1)
                self.mode = "playing"
            return
        left_key, right_key = (pygame.K_a, pygame.K_d) if self.config["controls"] == 0 else (pygame.K_LEFT, pygame.K_RIGHT)
        left, right = keys[left_key], keys[right_key]
        self.player.vx = (right - left) * 4.1
        if self.player.vx:
            self.player.facing = 1 if self.player.vx > 0 else -1
        self.player.vy = min(12, self.player.vy + .58)
        self.move_player(int(self.player.vx), int(self.player.vy))
        if self.player.rect.top > self.world_height:
            self.hurt_player()
        self.player.invulnerable = max(0, self.player.invulnerable - dt)
        self.player.shoot_flash = max(0, self.player.shoot_flash - dt)
        self.player.animate("jump" if not self.player.grounded else "run" if self.player.vx else "idle")
        if self.mover:
            mover = self.mover
            previous_x = mover["rect"].x
            mover["rect"].x += int(mover["direction"] * 1.5)
            if self.player.grounded and self.player.rect.bottom == mover["rect"].top and self.player.rect.right > previous_x and self.player.rect.left < previous_x + mover["rect"].width:
                self.player.rect.x += mover["rect"].x - previous_x
            if abs(mover["rect"].x - mover["origin"]) > mover["range"]:
                mover["direction"] *= -1
        self.alert_cooldown = max(0, self.alert_cooldown - dt)
        for enemy in self.enemies[:]:
            previous_state = enemy.state
            enemy.update(self.player, dt)
            if previous_state == "patrol" and enemy.state != "patrol" and self.alert_cooldown <= 0:
                self.audio.effect("alert")
                self.alert_cooldown = 1.4
            if self.player.rect.colliderect(enemy.rect):
                self.hurt_player()
        for projectile in self.projectiles[:]:
            projectile.rect.x += projectile.vx
            projectile.life -= 1
            hit = next((enemy for enemy in self.enemies if projectile.rect.colliderect(enemy.rect)), None)
            if hit:
                hit.health -= 1
                self.projectiles.remove(projectile)
                if hit.health <= 0:
                    self.enemies.remove(hit)
                    self.score += 100
            elif projectile.life <= 0 or not 0 <= projectile.rect.x <= self.world_width:
                self.projectiles.remove(projectile)
        self.camera_x = max(0, min(self.world_width - WIDTH, self.player.rect.centerx - WIDTH // 2))

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self.handle_click(event.pos)
        if event.type != pygame.KEYDOWN:
            return True
        if self.mode == "menu":
            if event.key in (pygame.K_UP, pygame.K_w):
                self.menu_choice = (self.menu_choice - 1) % 3
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.menu_choice = (self.menu_choice + 1) % 3
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.menu_choice == 0:
                    self.mode, self.ammo = "tutorial", 20
                elif self.menu_choice == 1:
                    self.previous_mode, self.mode = "menu", "options"
                else:
                    return False
        elif self.mode == "playing":
            if event.key == pygame.K_ESCAPE:
                self.mode = "pause"
            elif event.key == (pygame.K_w if self.config["controls"] == 0 else pygame.K_UP) and self.player.grounded:
                self.player.vy, self.player.grounded = -11.5, False
                self.audio.effect("jump")
            elif event.key in (pygame.K_x, pygame.K_f):
                self.shoot()
            elif event.key == pygame.K_e:
                self.interact()
            elif event.key == pygame.K_TAB:
                self.previous_mode = "playing"
                self.mode = "inventory"
            elif event.key == pygame.K_q:
                self.drop_item()
            elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5):
                self.inventory_selected = event.key - pygame.K_1
        elif self.mode == "pause":
            if event.key == pygame.K_ESCAPE:
                self.mode = "playing"
            elif event.key == pygame.K_TAB:
                self.previous_mode = "pause"
                self.mode = "inventory"
            elif event.key == pygame.K_o:
                self.previous_mode, self.mode = "pause", "options"
        elif self.mode == "inventory":
            if event.key in (pygame.K_ESCAPE, pygame.K_TAB):
                self.mode = getattr(self, "previous_mode", "playing")
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self.inventory_selected = max(0, self.inventory_selected - 1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.inventory_selected += 1
            elif event.key == pygame.K_RETURN:
                self.use_item()
            elif event.key == pygame.K_q:
                self.drop_item()
        elif self.mode == "options":
            if event.key == pygame.K_ESCAPE:
                self.mode = self.previous_mode
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.options_choice = (self.options_choice - 1) % 5
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.options_choice = (self.options_choice + 1) % 5
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_RETURN, pygame.K_SPACE):
                self.change_option(-1 if event.key == pygame.K_LEFT else 1)
        elif self.mode in ("gameover", "victory") and event.key in (pygame.K_RETURN, pygame.K_ESCAPE):
            self.reset_game()
        elif self.mode == "tutorial" and event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self.start_game()
        return True

    def handle_click(self, position):
        width, height = self.screen.get_size()
        canvas_position = (position[0] * WIDTH / width, position[1] * HEIGHT / height)
        for name, rect in self.ui_buttons.items():
            if not rect.collidepoint(canvas_position):
                continue
            if name == "start":
                self.mode, self.ammo = "tutorial", 20
            elif name == "begin_game":
                self.start_game()
            elif name == "settings":
                self.previous_mode, self.mode = self.mode, "options"
            elif name == "quit":
                return False
            elif name == "pause":
                self.mode = "pause"
            elif name == "inventory":
                self.previous_mode = self.mode
                self.mode = "inventory"
            elif name == "pause_inventory":
                self.previous_mode = "pause"
                self.mode = "inventory"
            elif name == "pause_settings":
                self.previous_mode, self.mode = "pause", "options"
            elif name == "resume":
                self.mode = "playing"
            elif name == "menu":
                self.reset_game()
            elif name == "back":
                self.mode = getattr(self, "previous_mode", "playing")
            elif name == "use_item":
                self.use_item()
            elif name == "restart":
                self.reset_game()
            break
        return True

    def change_option(self, direction):
        if self.options_choice == 0:
            self.config["volume"] = max(0, min(1, self.config["volume"] + direction * .1))
            self.audio.set_effects_volume(self.config["volume"])
        elif self.options_choice == 1:
            self.config["resolution"] = (self.config["resolution"] + direction) % len(RESOLUTIONS)
            self.screen = pygame.display.set_mode(RESOLUTIONS[self.config["resolution"]], pygame.RESIZABLE)
        elif self.options_choice == 2:
            self.config["difficulty"] = (self.config["difficulty"] + direction) % len(DIFFICULTIES)
        elif self.options_choice == 3:
            self.config["controls"] = 1 - self.config["controls"]
        else:
            self.config["music"] = not self.config["music"]
            if self.previous_mode == "menu":
                self.audio.menu_music(self.config["volume"], self.config["music"])
            else:
                self.audio.music(
                    self.level_index, self.config["volume"], self.config["music"]
                )

    def reset_game(self):
        self.score = self.deaths = self.elapsed = 0
        self.lives = 3
        self.inventory = []
        self.ammo = 12
        self.game_started = False
        self.load_level(0)
        self.mode = "menu"
        self.audio.menu_music(self.config["volume"], self.config["music"])

    def draw_text(self, surface, text, x, y, color=(230, 239, 230), font=None):
        surface.blit((font or self.font).render(str(text), True, color), (int(x), int(y)))

    def draw_background(self, surface):
        surface.fill(self.level["sky"])
        glow = self.level["glow"]
        for layer, speed in ((0, .12), (1, .25)):
            parallax = int(self.camera_x * speed)
            for i in range(-1, 8):
                x = (i * 190 - parallax) % (WIDTH + 210) - 100
                y = 130 + (i * 71 % 180) + layer * 50
                pygame.draw.circle(surface, glow, (x, y), 2 + layer)
        for i in range(8):
            x = i * 155 - (self.camera_x * .18) % 155
            height = 100 + (i * 47 % 115)
            pygame.draw.rect(surface, (18, 38, 46), (x, 470 - height, 94, height))
            pygame.draw.line(surface, glow, (x + 20, 470 - height + 18), (x + 71, 470 - height + 18), 2)

    def draw_player(self, surface, player, camera):
        rect = player.rect.move(-camera, 0)
        state = "hurt" if player.invulnerable > 0 else player.state
        if player.shoot_flash > 0 and state != "hurt":
            state = "shoot"
        row = {"idle": 0, "run": 1, "jump": 2, "shoot": 3, "hurt": 4}[state]
        frame_index = int(player.frame) % 5
        if state == "shoot":
            frame_index = int((.12 - player.shoot_flash) * 42) % 5
        elif state == "hurt":
            frame_index = int(player.invulnerable * 8) % 5
        sprite = self.player_frames[row][frame_index]
        if player.facing < 0:
            sprite = pygame.transform.flip(sprite, True, False)
        sprite_rect = sprite.get_rect(midbottom=rect.midbottom)
        pygame.draw.ellipse(surface, (5, 14, 18), (sprite_rect.x - 2, sprite_rect.bottom - 4, 36, 8))
        outline = (255, 104, 96) if state == "hurt" and frame_index % 2 == 0 else (99, 239, 195)
        pygame.draw.rect(surface, outline, sprite_rect.inflate(4, 3), 2, border_radius=9)
        surface.blit(sprite, sprite_rect)
        badge = pygame.Rect(rect.centerx - 18, rect.top - 22, 36, 17)
        pygame.draw.rect(surface, (11, 31, 33), badge, border_radius=5)
        self.draw_text(surface, "TU", badge.x + 9, badge.y + 2, (132, 255, 207), self.small)
        if player.shoot_flash:
            pygame.draw.circle(surface, (255, 217, 115), (rect.centerx + player.facing * 23, rect.centery), 5)

    def draw_enemy(self, surface, enemy, camera):
        rect = enemy.rect.move(-camera, 0)
        row = {"walker": 0, "scout": 1, "drone": 2}[enemy.kind]
        sprite = self.enemy_frames[row][int(enemy.frame) % 5]
        if enemy.direction < 0:
            sprite = pygame.transform.flip(sprite, True, False)
        sprite_rect = sprite.get_rect(center=rect.center)
        pygame.draw.ellipse(surface, (6, 17, 20), (sprite_rect.x - 3, sprite_rect.bottom - 2, 38, 7))
        surface.blit(sprite, sprite_rect)

    def draw_world(self, surface):
        camera = self.camera_x
        self.draw_background(surface)
        for x, y, image, _ in self.tiles + self.platform_tiles:
            if -TILE < x - camera < WIDTH:
                surface.blit(image, (x - camera, y))
        if self.mover:
            rect = self.mover["rect"].move(-camera, 0)
            pygame.draw.rect(surface, (102, 190, 177), rect, border_radius=7)
            pygame.draw.line(surface, (199, 236, 194), (rect.left + 9, rect.top + 4), (rect.right - 9, rect.top + 4), 2)
        if self.door_rect and not self.switch_on:
            rect = self.door_rect.move(-camera, 0)
            pygame.draw.rect(surface, (60, 67, 75), rect, border_radius=5)
            pygame.draw.rect(surface, (224, 105, 83), (rect.x + 8, rect.y + 8, 6, rect.height - 16), border_radius=3)
            pygame.draw.rect(surface, (110, 125, 127), rect, 2, border_radius=5)
            self.draw_text(surface, "CERRADA", rect.x - 8, rect.y - 22, (255, 158, 126), self.small)
        if self.switch_rect:
            rect = self.switch_rect.move(-camera, 0)
            pygame.draw.rect(surface, (62, 82, 81), rect, border_radius=5)
            pygame.draw.circle(surface, (117, 230, 175) if self.switch_on else (239, 170, 88), rect.center, 8)
            if not self.switch_on and self.nearest(self.switch_rect):
                self.draw_text(surface, "E ABRIR", rect.x - 12, rect.y - 22, (255, 224, 151), self.small)
        colors = {"medkit": (240, 114, 100), "ammo": (240, 192, 88), "key": (109, 210, 196), "cell": (163, 159, 238)}
        for item in self.pickups:
            rect = item["rect"].move(-camera, int(math.sin(self.level_time * 3 + item["phase"]) * 5))
            pygame.draw.rect(surface, colors.get(item["name"], (220, 220, 220)), rect, border_radius=5)
            pygame.draw.rect(surface, (250, 245, 220), rect, 2, border_radius=5)
            if item["name"] == "medkit":
                pygame.draw.line(surface, (255, 255, 255), rect.center, (rect.centerx + 6, rect.centery), 3)
                pygame.draw.line(surface, (255, 255, 255), rect.center, (rect.centerx, rect.centery + 6), 3)
        if self.exit_rect:
            rect = self.exit_rect.move(-camera, 0)
            pygame.draw.ellipse(surface, (23, 45, 54), rect.inflate(18, 6))
            pygame.draw.ellipse(surface, self.level["glow"] if not self.enemies and self.switch_on else (94, 103, 111), rect, 4)
            pygame.draw.ellipse(surface, (27, 66, 68), rect.inflate(-12, -8), 2)
        for enemy in self.enemies:
            self.draw_enemy(surface, enemy, camera)
        for projectile in self.projectiles:
            pygame.draw.rect(surface, (255, 223, 134), projectile.rect.move(-camera, 0), border_radius=3)
        self.draw_player(surface, self.player, camera)

    def draw_hud(self, surface):
        pygame.draw.rect(surface, (7, 17, 22), (0, 0, WIDTH, 66))
        pygame.draw.line(surface, self.level["glow"], (0, 65), (WIDTH, 65), 2)
        self.draw_text(surface, f"SECTOR {self.level_index + 1}/5  |  {self.level['name'].upper()}", 22, 12, self.level["glow"])
        self.draw_text(surface, f"VIDAS {self.lives}   SALUD", 22, 39, (224, 232, 222), self.small)
        for i in range(3):
            color = (240, 109, 99) if i < self.player.health else (78, 82, 84)
            x = 132 + i * 22
            pygame.draw.polygon(surface, color, [(x, 39), (x - 8, 32), (x - 14, 39), (x, 53), (x + 14, 39), (x + 8, 32)])
        self.draw_text(surface, f"AMMO {getattr(self, 'ammo', 12):02d}   {len(self.enemies)} HOSTILES   PTS {self.score}", 230, 39, (214, 225, 218), self.small)
        progress = self.player.rect.centerx / max(1, self.world_width)
        pygame.draw.rect(surface, (49, 64, 69), (WIDTH - 170, 26, 135, 5), border_radius=3)
        pygame.draw.rect(surface, self.level["glow"], (WIDTH - 170, 26, int(135 * progress), 5), border_radius=3)
        self.draw_text(surface, "SEÑAL", WIDTH - 170, 36, (169, 185, 179), self.small)
        if self.message_timer > 0:
            msg = self.font.render(self.message, True, (245, 238, 210))
            panel = pygame.Rect(WIDTH // 2 - msg.get_width() // 2 - 18, 116, msg.get_width() + 36, 36)
            pygame.draw.rect(surface, (14, 29, 34), panel, border_radius=7)
            pygame.draw.rect(surface, (105, 143, 133), panel, 1, border_radius=7)
            surface.blit(msg, (panel.x + 18, panel.y + 9))
        if self.mode == "playing":
            if self.enemies:
                target = min(self.enemies, key=lambda enemy: abs(enemy.rect.centerx - self.player.rect.centerx))
                objective = f"1/3  Elimina los centinelas: quedan {len(self.enemies)}. Dispara con X."
                target_x = target.rect.centerx
            elif not self.switch_on:
                objective = "2/3  Activa la consola amarilla con E."
                target_x = self.switch_rect.centerx
            else:
                objective = "3/3  Entra al portal para salir de este sector."
                target_x = self.exit_rect.centerx
            objective_panel = pygame.Rect(160, 74, 640, 28)
            pygame.draw.rect(surface, (10, 25, 30), objective_panel, border_radius=7)
            pygame.draw.rect(surface, (90, 139, 127), objective_panel, 1, border_radius=7)
            label = self.small.render(objective, True, (234, 239, 218))
            surface.blit(label, label.get_rect(center=objective_panel.center))
            target_screen_x = target_x - self.camera_x
            if target_screen_x < 0:
                marker = [(12, 88), (25, 81), (25, 95)]
            elif target_screen_x > WIDTH:
                marker = [(WIDTH - 12, 88), (WIDTH - 25, 81), (WIDTH - 25, 95)]
            else:
                marker_x = int(target_screen_x)
                marker = [(marker_x, 110), (marker_x - 8, 102), (marker_x + 8, 102)]
            pygame.draw.polygon(surface, (255, 207, 103), marker)
        pygame.draw.rect(surface, (9, 20, 25), (16, HEIGHT - 54, 650, 38), border_radius=6)
        move_keys = "A/D mover  W saltar" if self.config["controls"] == 0 else "Flechas mover/saltar"
        self.draw_text(surface, f"{move_keys}   X disparar   E recoger/activar   TAB mochila", 28, HEIGHT - 43, (225, 231, 213), self.small)

    def draw_panel(self, title, lines, selected=None):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 10, 15, 180))
        self.canvas.blit(overlay, (0, 0))
        panel = pygame.Rect(245, 124, 470, 390)
        pygame.draw.rect(self.canvas, (16, 31, 37), panel, border_radius=12)
        pygame.draw.rect(self.canvas, (86, 145, 132), panel, 2, border_radius=12)
        self.draw_text(self.canvas, title, panel.x + 35, panel.y + 28, self.level["glow"], self.title_font)
        for index, line in enumerate(lines):
            color = self.level["glow"] if selected == index else (220, 228, 218)
            self.draw_text(self.canvas, (">  " if selected == index else "   ") + line, panel.x + 38, panel.y + 128 + index * 47, color)

    def draw_options(self):
        resolution = RESOLUTIONS[self.config["resolution"]]
        lines = [
            f"Volumen de efectos: {int(self.config['volume'] * 100)}%",
            f"Resolucion: {resolution[0]} x {resolution[1]}",
            f"Dificultad: {DIFFICULTIES[self.config['difficulty']]}",
            f"Controles: {'WASD' if self.config['controls'] == 0 else 'Flechas'}",
            f"Musica de fondo: {'activada' if self.config['music'] else 'desactivada'}",
        ]
        self.draw_panel("CONFIGURACION", lines, self.options_choice)
        self.draw_text(self.canvas, "Flechas para elegir y cambiar. Usa el boton Volver para salir.", 280, 467, (172, 190, 183), self.small)

    def statistics_lines(self):
        minutes = int(self.elapsed // 60)
        seconds = int(self.elapsed % 60)
        return [
            f"Nivel actual: {self.level_index + 1} / {len(LEVELS)}",
            f"Vidas: {self.lives}  |  Salud: {self.player.health} / 3",
            f"Muertes: {self.deaths}",
            f"Enemigos restantes: {len(self.enemies)}",
            f"Puntaje: {self.score}",
            f"Tiempo: {minutes:02d}:{seconds:02d}",
        ]

    def draw_button(self, label, name, rect, primary=False):
        self.ui_buttons[name] = rect
        fill = (41, 101, 82) if primary else (25, 48, 53)
        border = (132, 241, 190) if primary else (109, 151, 145)
        pygame.draw.rect(self.canvas, fill, rect, border_radius=8)
        pygame.draw.rect(self.canvas, border, rect, 2, border_radius=8)
        text = self.font.render(label, True, (239, 245, 230))
        self.canvas.blit(text, text.get_rect(center=rect.center))

    def draw_inventory(self):
        self.draw_world(self.canvas)
        self.draw_hud(self.canvas)
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((5, 13, 17, 205))
        self.canvas.blit(shade, (0, 0))
        self.draw_text(self.canvas, "INVENTARIO DE CAMPO", 286, 166, self.level["glow"], self.title_font)
        names = {"medkit": "Botiquin  |  recuperar 2 salud", "ammo": "Municion  |  +8 disparos", "key": "Llave  |  activar el cerrojo", "cell": "Celda  |  recuperar 1 salud"}
        if not self.inventory:
            self.draw_text(self.canvas, "Vacio. Explora la zona y recoge suministros con E.", 286, 270, (216, 224, 215), self.font)
        for index, item in enumerate(self.inventory):
            selected = index == self.inventory_selected % max(1, len(self.inventory))
            self.draw_text(self.canvas, ("> " if selected else "  ") + names.get(item, item), 300, 240 + index * 42, self.level["glow"] if selected else (220, 227, 218))
        self.draw_text(self.canvas, "Selecciona un objeto y pulsa Usar. Tambien puedes descartarlo con Q.", 300, 458, (170, 190, 183), self.small)

    def render(self):
        self.ui_buttons = {}
        self.draw_world(self.canvas)
        if self.mode in ("playing", "pause", "transition"):
            self.draw_hud(self.canvas)
        if self.mode == "menu":
            shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            shade.fill((3, 11, 17, 165))
            self.canvas.blit(shade, (0, 0))
            self.draw_text(self.canvas, "BRUMA", 80, 136, (229, 238, 219), self.title_font)
            self.draw_text(self.canvas, "CERO", 80, 190, self.level["glow"], self.title_font)
            self.draw_text(self.canvas, "PROTOCOLO DE RESCATE  /  ESTACION ORBITAL 09", 84, 265, (186, 202, 190), self.small)
            for index, (label, name) in enumerate((("JUGAR", "start"), ("CONFIGURACION", "settings"), ("SALIR", "quit"))):
                self.draw_button(label, name, pygame.Rect(82, 342 + index * 52, 250, 42), index == self.menu_choice)
            self.draw_text(self.canvas, "Objetivo: rescata a la tripulacion en 5 sectores.", 84, 522, (153, 177, 169), self.small)
        elif self.mode == "pause":
            self.draw_panel("EN PAUSA", self.statistics_lines())
        elif self.mode == "options":
            self.draw_options()
        elif self.mode == "tutorial":
            lines = [
                "A/D caminar. X dispara hacia donde miras.",
                "Elimina 5 centinelas y activa la consola con E.",
                "Luego entra al portal para pasar de sector.",
                "W salta a plataformas; no hace falta para avanzar.",
            ]
            self.draw_panel("COMO JUGAR", lines)
        elif self.mode == "inventory":
            self.draw_inventory()
        elif self.mode == "transition":
            self.canvas.fill((8, 17, 22))
            self.draw_text(self.canvas, f"SECTOR {self.level_index + 2}", 330, 260, self.level["glow"], self.title_font)
            self.draw_text(self.canvas, LEVELS[self.level_index + 1]["name"], 360, 342, (228, 236, 222))
        elif self.mode == "gameover":
            self.draw_panel("SEÑAL PERDIDA", self.statistics_lines())
        elif self.mode == "victory":
            self.draw_panel("RESCATE COMPLETO", self.statistics_lines())
        if self.mode == "playing":
            self.draw_button("MOCHILA", "inventory", pygame.Rect(672, HEIGHT - 52, 104, 38))
            self.draw_button("PAUSAR", "pause", pygame.Rect(782, HEIGHT - 52, 76, 38))
            self.draw_button("MENU", "menu", pygame.Rect(864, HEIGHT - 52, 80, 38))
        elif self.mode == "pause":
            self.draw_button("CONTINUAR", "resume", pygame.Rect(230, HEIGHT - 58, 140, 42), True)
            self.draw_button("MOCHILA", "pause_inventory", pygame.Rect(382, HEIGHT - 58, 120, 42))
            self.draw_button("AJUSTES", "pause_settings", pygame.Rect(514, HEIGHT - 58, 120, 42))
            self.draw_button("VOLVER AL MENU", "menu", pygame.Rect(646, HEIGHT - 58, 180, 42))
        elif self.mode in ("options", "inventory"):
            self.draw_button("VOLVER", "back", pygame.Rect(790, HEIGHT - 58, 150, 42), True)
            if self.mode == "inventory":
                self.draw_button("USAR OBJETO", "use_item", pygame.Rect(615, HEIGHT - 58, 160, 42))
        elif self.mode in ("gameover", "victory"):
            self.draw_button("VOLVER AL MENU", "restart", pygame.Rect(385, HEIGHT - 58, 190, 42), True)
        elif self.mode == "tutorial":
            self.draw_button("COMENZAR", "begin_game", pygame.Rect(390, HEIGHT - 58, 180, 42), True)
        self.screen.blit(pygame.transform.scale(self.canvas, self.screen.get_size()), (0, 0))
        pygame.display.flip()

    def run(self):
        running = True
        while running:
            dt = min(.04, self.clock.tick(FPS) / 1000)
            for event in pygame.event.get():
                if not self.handle_event(event):
                    running = False
            if self.mode in ("playing", "transition"):
                self.tick(dt, pygame.key.get_pressed())
            self.render()
        pygame.quit()


def self_test():
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    ensure_assets()
    for index, level in enumerate(LEVELS):
        loaded = pytmx.load_pygame(str(ROOT / "maps" / f"level_{index + 1}.tmx"))
        assert loaded.width == MAP_WIDTH and loaded.height == MAP_HEIGHT
        assert len([obj for obj in loaded.objects if obj.name.startswith("enemy_")]) == 5
        assert any(obj.name == "switch" for obj in loaded.objects)
        assert any(obj.name == "exit" for obj in loaded.objects)
        object_count = sum(1 for _ in loaded.objects)
        print(f"OK: sector {index + 1} - {level['name']} - {object_count} objetos")
    game = Game(self_test=True)
    assert not game.config["music"]
    assert "shot" in game.audio.sounds and "alert" in game.audio.sounds
    assert not pygame.mixer.music.get_busy()
    game.previous_mode = "menu"
    game.options_choice = 4
    game.change_option(1)
    assert game.config["music"] and pygame.mixer.music.get_busy()
    game.change_option(-1)
    assert not game.config["music"] and not pygame.mixer.music.get_busy()
    print("OK: musica apagada por defecto; efectos activos; opcion para reactivarla")
    assert len(game.enemies) == 5 and game.exit_rect and game.switch_rect and game.mover
    assert len(game.player_frames) == 5 and all(len(row) == 5 for row in game.player_frames)
    assert len(game.enemy_frames) == 3 and all(len(row) == 5 for row in game.enemy_frames)
    chased_types = set()
    for enemy in game.enemies:
        enemy.rect.centerx = game.player.rect.centerx + 200
        old_x = enemy.rect.x
        enemy.update(game.player, 1 / FPS)
        assert enemy.state in ("chase", "charge", "alert")
        assert enemy.rect.x < old_x
        chased_types.add(enemy.kind)
    assert chased_types == {"walker", "scout", "drone"}
    assert "alert" in game.audio.sounds
    print("OK: los tres tipos de enemigo persiguen y tienen sonido de alerta")
    for state in ("idle", "run", "jump", "shoot", "hurt"):
        game.player.state = state
        game.player.shoot_flash = .1 if state == "shoot" else 0
        game.player.invulnerable = 1 if state == "hurt" else 0
        game.draw_player(game.canvas, game.player, game.camera_x)
    game.player.invulnerable = 0
    game.player.shoot_flash = 0
    for enemy in game.enemies:
        game.draw_enemy(game.canvas, enemy, game.camera_x)
    print("OK: spritesheets jugador 5 estados y enemigos 3 tipos")
    game.render()
    game.mode = "transition"
    game.transition = .01
    game.tick(.02, pygame.key.get_pressed())
    assert game.level_index == 1 and game.mode == "playing"
    game.mode = "pause"
    game.render()
    game.mode = "inventory"
    game.render()
    game.mode = "options"
    game.render()
    print("OK: renderizado de vistas y transicion al siguiente sector")
    game.mode = "menu"
    game.render()
    game.handle_click(game.ui_buttons["start"].center)
    assert game.mode == "tutorial"
    game.render()
    game.handle_click(game.ui_buttons["begin_game"].center)
    assert game.mode == "playing"
    game.render()
    game.handle_click(game.ui_buttons["inventory"].center)
    assert game.mode == "inventory"
    game.render()
    game.handle_click(game.ui_buttons["back"].center)
    assert game.mode == "playing"
    game.render()
    game.handle_click(game.ui_buttons["pause"].center)
    assert game.mode == "pause"
    game.render()
    game.handle_click(game.ui_buttons["resume"].center)
    assert game.mode == "playing"
    print("OK: botones de jugar, mochila, volver y pausar")
    keys = [False] * 512
    start_position = game.player.rect.topleft
    for _ in range(5):
        game.tick(1 / FPS, keys)
    assert game.player.rect.topleft == start_position
    assert game.player.grounded and game.player.frame == 0
    keys[pygame.K_d] = True
    game.tick(1 / FPS, keys)
    assert game.player.rect.x > start_position[0]
    keys[pygame.K_d] = False
    game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_w))
    assert game.player.vy == -11.5 and not game.player.grounded
    game.tick(1 / FPS, keys)
    assert game.player.rect.y < start_position[1]
    assert (ROOT / "assets" / "audio" / f"menu_{AUDIO_VERSION}.wav").exists()
    assert (ROOT / "assets" / "audio" / f"start_{AUDIO_VERSION}.wav").exists()
    game.enemies.clear()
    game.player.rect.left = game.door_rect.left - game.player.rect.width
    game.player.rect.bottom = 18 * TILE
    game.player.grounded = True
    assert game.nearest(game.switch_rect)
    game.interact()
    assert game.switch_on and game.door_rect not in game.solid_rects()
    print("OK: consola junto a la puerta la abre con E")
    assert len(game.statistics_lines()) == 6
    assert any("Muertes:" in line for line in game.statistics_lines())
    assert any("Enemigos restantes:" in line for line in game.statistics_lines())
    game.mode = "gameover"
    game.render()
    print("OK: tablero completo de estadisticas y animacion de daño")
    print("OK: quieto sin teclas, movimiento y salto manual; sonidos menu/inicio")
    print("OK: PyGame inicio y entidades cargadas")
    pygame.quit()


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
    else:
        ensure_assets()
        Game()