"""Art direction for the two upright desktop companions, in source-sprite pixels."""
from pathlib import Path

from PIL import Image, ImageDraw


def grounded(image, size, height):
    sprite = image.crop(image.getbbox())
    width = round(sprite.width * height / sprite.height)
    sprite = sprite.resize((width, height), Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", size)
    canvas.alpha_composite(sprite, ((size[0] - width) // 2, round(size[1] * .96) - height))
    return canvas


def save(directory: Path, folder: str, frames):
    dest = directory / folder
    dest.mkdir(parents=True, exist_ok=True)
    for index, frame in enumerate(frames):
        frame.save(dest / f"{folder}-{index:02d}.png")
    for path in dest.glob(f"{folder}-*.png"):
        if int(path.stem.rsplit("-", 1)[1]) >= len(frames):
            path.unlink()


def build_start_stop(directory: Path, sizes):
    def pose(folder, index):
        with Image.open(directory / folder / f"{folder}-{index:02d}.png") as image:
            return image.convert("RGBA")

    idle = pose("sit", 0)
    stride = pose("walk", 0)
    idle_h = idle.getbbox()[3] - idle.getbbox()[1]
    stride_h = stride.getbbox()[3] - stride.getbbox()[1]
    # Compress and lean above planted feet before lifting the first foot.
    body = idle.crop(idle.getbbox())
    ankle = round(body.height * .85)
    anticipate = Image.new("RGBA", (body.width + 10, body.height))
    anticipate.alpha_composite(body.crop((0, ankle, body.width, body.height)), (4, ankle))
    upper = body.crop((0, 0, body.width, ankle))
    upper = upper.transform((body.width + 10, ankle), Image.Transform.AFFINE,
                            (1, .022, -7, 0, ankle / (ankle - 3), -3), Image.Resampling.NEAREST)
    anticipate.alpha_composite(upper)
    launch = [idle, anticipate, pose("run_down", 0), pose("walk", 2), pose("walk", 3), stride]
    heights = [idle_h, idle_h - 2, round(idle_h * .68 + stride_h * .32),
               round(idle_h * .32 + stride_h * .68), stride_h, stride_h]
    for folder in ("stand_to_walk", "sit_to_walk", "walk_to_sit", "walk_to_stand"):
        frames = [grounded(frame, sizes[folder], h) for frame, h in zip(launch, heights)]
        if folder.startswith("walk_to_"):
            frames.reverse()
        save(directory, folder, frames)


def lesson_scene(master, phase, reveal=1.):
    # Preserve the original cap, face, binding, feet and sprockets. The panel rides on
    # its own layer so it can emerge from behind the book without shrinking Timo.
    body = master.copy()
    clear = ImageDraw.Draw(body)
    clear.rectangle((0, 46, 27, 94), fill=0)
    clear.rectangle((0, 70, 36, 94), fill=0)
    clear.rectangle((107, 30, 144, 100), fill=0)
    panel = master.crop((107, 38, 144, 98))
    paint = ImageDraw.Draw(panel)
    for i, (top, onset) in enumerate(((7, 2), (25, 6), (43, 10))):
        if phase < onset:
            continue
        paint.rectangle((12, top, 25, top + 9), fill=("#f7d274", "#9ce1c1", "#95cbde")[i])
        if i == 0:
            paint.ellipse((16, top + 2, 21, top + 7), fill="#305753")
        elif i == 1:
            paint.polygon(((15, top + 7), (19, top + 2), (23, top + 7)), fill="#305753")
        else:
            paint.line(((15, top + 5), (18, top + 7), (22, top + 2)), fill="#305753", width=2)
    canvas = Image.new("RGBA", master.size)
    canvas.alpha_composite(panel, (107 - round(34 * (1 - reveal)), 38))
    canvas.alpha_composite(body)
    draw = ImageDraw.Draw(canvas)
    # An elbow bend carries the free hand upward as the last panel finishes.
    lift = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 6, 11, 17, 21, 23)[phase]
    grip = (27 - min(4, lift // 4), 83 - lift)
    draw.line([(39, 79), (34, 85 - lift // 2), grip], fill="#142c2b", width=9)
    draw.line([(39, 79), (34, 84 - lift // 2), grip], fill="#277555", width=5)
    x, y = grip
    draw.ellipse((x - 6, y - 7, x + 5, y + 6), fill="#f9cb58", outline="#302a24", width=2)
    draw.line((x - 3, y - 4, x, y - 5), fill="#ffdf85", width=2)
    # Stylus aims at the active panel, then telescopes back beside the board.
    tips = [(109, 71), (114, 58), (122, 48), (123, 48), (123, 48), (122, 54),
            (123, 66), (123, 66), (123, 66), (123, 74), (123, 84), (123, 84),
            (123, 84), (120, 80), (116, 75), (111, 72), (109, 74), (109, 76),
            (108, 78), (108, 78)]
    tx, ty = tips[phase]
    tip = (107 + round((tx - 107) * reveal), 83 + round((ty - 83) * reveal))
    draw.line(((107, 83), tip), fill="#382e26", width=4)
    draw.line(((107, 83), tip), fill="#e4ad5a", width=2)
    draw.ellipse((103, 79, 111, 87), fill="#f9cb58", outline="#302a24", width=2)
    return canvas


def build_lesson(directory: Path, source_sheet, remove_magenta, size):
    source = Image.open(source_sheet).convert("RGBA")
    # Coordinates refer to the first cell of the v3 sheet's original lesson artwork.
    master = remove_magenta(source.crop((30, 1098, 175, 1218)), keep_small_parts=True)
    def stage(scene):
        scale = 1.68
        render = scene.resize((round(scene.width * scale), round(scene.height * scale)), Image.Resampling.NEAREST)
        canvas = Image.new("RGBA", size)
        canvas.alpha_composite(render, (size[0] // 2 - round(72 * scale), round(size[1] * .96) - round(115 * scale)))
        return canvas

    idle = Image.open(directory / "sit/sit-00.png").convert("RGBA")
    idle = grounded(idle, size, idle.getbbox()[3] - idle.getbbox()[1])
    frames = [stage(lesson_scene(master, i)) for i in range(20)]
    entrance = [idle] + [stage(lesson_scene(master, 0, i / 4)) for i in range(5)]
    exit_frames = [frames[-1]] + [stage(lesson_scene(master, phase, reveal))
                                   for phase, reveal in ((17, .85), (16, .65), (15, .35), (14, 0))]
    save(directory, "play", frames)
    save(directory, "sit_to_play", entrance)
    save(directory, "play_to_sit", exit_frames + [idle])


def build_workspace(directory: Path, work, size):
    idle = Image.open(directory / "sit/sit-00.png").convert("RGBA")
    height = idle.getbbox()[3] - idle.getbbox()[1]
    idle = grounded(idle, size, height)
    # The original first cell has the phone at x=30..89, flanked by UI tiles.
    # Reveal each side around the same screen; keep its glass and casing fully intact.
    first = work[0]
    def reveal(amount):
        sprite = Image.new("RGBA", first.size)
        left = first.crop((0, 0, 30, first.height))
        right = first.crop((90, 0, first.width, first.height))
        if amount:
            left = left.resize((max(1, round(left.width * amount)), left.height), Image.Resampling.NEAREST)
            right = right.resize((max(1, round(right.width * amount)), right.height), Image.Resampling.NEAREST)
            sprite.alpha_composite(left, (30 - left.width, 0))
            sprite.alpha_composite(right, (90, 0))
        sprite.alpha_composite(first.crop((30, 0, 90, first.height)), (30, 0))
        return grounded(sprite, size, height)

    # Nine original poses include click, blink and release. Return to the reveal pose before closing.
    indices = (0, 1, 2, 3, 4, 5, 6, 7, 8, 8, 7, 6, 5, 4, 3, 2, 1, 1, 0, 0)
    frames = [grounded(work[i], size, height) for i in indices]
    entrance = [idle] + [reveal(fraction) for fraction in (.12, .34, .62, .88, 1.)]
    save(directory, "play", frames)
    save(directory, "sit_to_play", entrance)
    save(directory, "play_to_sit", list(reversed(entrance)))
