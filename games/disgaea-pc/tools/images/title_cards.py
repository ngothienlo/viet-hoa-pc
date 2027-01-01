"""Ảnh tiêu đề tập: `NEW_BG051`–`068` và ảnh «Next Episode» `NEW_BG071` trong `SUBDATA.DAT`.

File `.TX2`: header 16 byte (rộng, cao, kiểu nén 0 = DXT1, 2 = DXT5), rồi dữ liệu ảnh, không có
ảnh thu nhỏ. 18 ảnh tiêu đề chung một nền. Nền sạch lấy bằng trung vị từng điểm ảnh, sau khi bỏ
các điểm là chữ hoặc viền sáng quanh chữ. Chỉ khối 4×4 nào có thay đổi mới nén lại, nên phần nền
còn lại giữ nguyên chất lượng.
"""

from __future__ import annotations

import io
import struct
import warnings

import black_letters
import game_letters
import numpy as np
import picture
from PIL import Image, ImageChops, ImageFilter

MAIN = {
    51: ("Tập 1", "Hoàng tử", "Ma giới"),
    52: ("Tập 2", "Flonne xuất hiện"),
    53: ("Tập 3", "Một chút lòng tốt"),
    54: ("Tập 4", "Món quà", "của thiên thần"),
    55: ("Tập 5", "Bí mật của Etna"),
    56: ("Tập 6", "Thử thách", "của Laharl"),
    57: ("Tập 7", "Thế nào là", "Ma Vương"),
    58: ("Tập 8", "Chuyển sinh"),
    59: ("Tập 9", "Đội trưởng Gordon,", "Người Bảo Vệ", "Trái Đất"),
    60: ("Tập 10", "Thiên thần, ác ma", "và con người"),
    61: ("Tập 11", "Ý chí anh hùng,", "đạo Ma Vương"),
    62: ("Tập 12", "Đại chiến Ma giới,", "phần 1"),
    63: ("Tập 13", "Đại chiến Ma giới,", "phần 2"),
    64: ("Tập cuối", "Phía sau", "trận chiến"),
}
ETNA = {
    65: ("Tập 1", "Etna", "siêu thứ nguyên"),
    66: ("Tập 2", "Thám Tử Vũ Trụ", "Etna"),
    67: ("Tập cuối", "Biên niên sử", "Etnarnia"),
    68: ("Tập cuối (tiếp)", "Biên niên sử", "Etnarnia"),
}
NEXT = 71
NEXT_BASE = 281  # chân chữ «Next Episode»
BOX = (228, 16, 732, 520)  # vùng vòng tròn, chỉ tính và vẽ trong vùng này
CENTER = (251, 252)  # tâm vòng tròn, tính trong BOX
RADIUS = 250  # chữ và viền sáng quanh chữ nằm gọn trong bán kính này
WIDTH = 372  # bề rộng lớn nhất của một dòng
BODY_ETNA = 56
HEAD, BODY = 33, 44  # chiều cao chữ hoa: dòng «Tập N», dòng tên tập
NARROW = 0.74  # bề ngang của dòng tên tập so với font gốc
ZOOM = 4


def name(number: int) -> str:
    return f"NEW_BG{number:03}.TX2"


def names() -> list[str]:
    return [name(number) for number in (*MAIN, *ETNA, NEXT)]


def decode(raw: bytes) -> Image.Image:
    width, height, kind = struct.unpack_from("<HHH", raw)
    return Image.frombytes("RGBA", (width, height), raw[16:], "bcn", {0: 1, 2: 3}[kind]).convert("RGB")


def encode(raw: bytes, image: Image.Image, changed: Image.Image) -> bytes:
    """Nén lại những khối 4×4 có điểm ảnh đổi, khối khác chép từ file gốc."""
    width, height, kind = struct.unpack_from("<HHH", raw)
    buffer = io.BytesIO()
    image.convert("RGBA").save(buffer, "DDS", pixel_format={0: "DXT1", 2: "DXT5"}[kind])
    size = 8 if kind == 0 else 16
    columns, rows = width // 4, height // 4
    new = np.frombuffer(buffer.getvalue(), np.uint8, columns * rows * size, 128).reshape(rows, columns, size)
    old = np.frombuffer(raw, np.uint8, columns * rows * size, 16).reshape(rows, columns, size)
    mask = np.asarray(changed).reshape(rows, 4, columns, 4).max(axis=(1, 3)) > 0
    return raw[:16] + np.where(mask[..., None], new, old).tobytes() + raw[16 + old.size :]


def clean_background(images: list[Image.Image]) -> tuple[Image.Image, Image.Image]:
    """Trả (nền không chữ, vùng có chữ ở ít nhất một ảnh)."""
    stack = np.stack([np.asarray(image, np.float32) for image in images])
    light = stack.mean(axis=3)
    usual = np.median(light, axis=0)
    # Chữ tối hơn nền, viền quanh chữ sáng hơn nền. Nơi chữ chiếm đa số thì so với mức sáng cao.
    usual = np.maximum(usual, np.percentile(light, 70, axis=0) - 6)
    inked = np.zeros(light.shape, bool)
    for i, plane in enumerate(light):
        dark = Image.fromarray(((usual - plane) > 28).astype(np.uint8) * 255)
        dark = dark.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
        inked[i] = np.asarray(dark.filter(ImageFilter.MaxFilter(25))) > 0
    y, x = np.ogrid[: light.shape[1], : light.shape[2]]
    inked &= ((x - CENTER[0]) ** 2 + (y - CENTER[1]) ** 2 < RADIUS**2)[None]
    hidden = np.where(inked[..., None], np.nan, stack)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # chỗ ảnh nào cũng có chữ cho ra NaN
        background = np.nanmedian(hidden, axis=0)
    empty = np.isnan(background[..., 0])
    if empty.any():
        # Chỗ ảnh nào cũng có chữ: lấy trung bình vùng quanh đó.
        known = Image.fromarray(np.where(empty[..., None], 0, background).astype(np.uint8))
        weight = Image.fromarray((~empty).astype(np.uint8) * 255)
        for radius in (4, 10, 24):
            kernel = ImageFilter.GaussianBlur(radius)
            share = np.asarray(weight.filter(kernel), np.float32)
            fill = np.asarray(known.filter(kernel), np.float32)
            usable = np.isnan(background[..., 0]) & (share > 12)
            background[usable] = np.minimum(fill[usable] * 255 / share[usable][:, None], 255)
        background = np.nan_to_num(background, nan=float(np.nanmean(background)))
    return Image.fromarray(background.round().astype(np.uint8)), Image.fromarray(inked.any(axis=0).astype(np.uint8) * 255)


def _letters(size: tuple[int, int], lines: tuple[str, ...], composer, rough: int) -> Image.Image:
    """Kênh alpha của cả khối chữ, canh giữa vòng tròn: dòng đầu thấp và rộng, các dòng sau cao và hẹp."""
    drawn = []
    for i, text in enumerate(lines):
        torn = rough + i if rough and i else 0
        image, base = game_letters.line(text, composer, ZOOM, 1, 0 if torn else 1, torn, 4 if torn else 6)
        drawn.append((game_letters.roughen(image, ZOOM, torn) if torn else image, base))
    head, body = HEAD / 30, (BODY_ETNA if rough else BODY) / 30  # chữ hoa trong font cao 30
    narrow = min(NARROW, *(WIDTH / (image.width / ZOOM * body) for image, _base in drawn[1:]))
    if narrow < NARROW * 0.8:  # dòng dài: thu cả chiều cao thay vì ép ngang quá
        body *= narrow / (NARROW * 0.8)
        narrow = NARROW * 0.8
    step = round(body * 30 * (1.35 if rough else 1.55))
    height = round(HEAD * 1.9) + step * (len(lines) - 1)
    baseline = CENTER[1] - height // 2 + HEAD
    layer = Image.new("L", size)
    for i, (image, base) in enumerate(drawn):
        scale, wide = (head, 1.0) if i == 0 else (body, narrow)
        target = (round(image.width / ZOOM * scale * wide), round(image.height / ZOOM * scale))
        image = image.resize(target, Image.Resampling.LANCZOS)
        part = Image.new("L", size)
        part.paste(image, (CENTER[0] - image.width // 2, baseline - round(base / ZOOM * scale)))
        layer = ImageChops.lighter(layer, part)
        baseline += round(HEAD * 0.9) + round(body * 30) if i == 0 else step
    return layer


def _halo(back: Image.Image, letters: Image.Image, color: tuple[int, int, int], radius: int) -> Image.Image:
    soft = picture.thicken(letters, radius).filter(ImageFilter.GaussianBlur(radius * 0.7))
    return Image.composite(Image.new("RGB", back.size, color), back, soft)


def _relief(letters: Image.Image, distance: int) -> tuple[np.ndarray, np.ndarray]:
    """Trả (mép hứng sáng ở trên bên trái, mép khuất ở dưới bên phải), từ 0 tới 1."""
    soft = np.asarray(letters.filter(ImageFilter.GaussianBlur(1)), np.float32) / 255
    lit = soft - np.roll(soft, (distance, distance), (0, 1))
    shade = soft - np.roll(soft, (-distance, -distance), (0, 1))
    return np.clip(lit, 0, 1), np.clip(shade, 0, 1)


def _paint_main(back: Image.Image, letters: Image.Image) -> Image.Image:
    """Chữ tím than nổi khối, quầng sáng màu kem."""
    lit, shade = _relief(letters, 2)
    color = np.full((*lit.shape, 3), (30, 12, 60), np.float32)
    color += lit[..., None] * (np.array((118, 100, 140), np.float32) - color) * 0.8
    color += shade[..., None] * (np.array((8, 2, 16), np.float32) - color)
    face = Image.fromarray(color.clip(0, 255).astype(np.uint8))
    return Image.composite(face, _halo(back, letters, (255, 250, 236), 6), letters)


def _paint_etna(back: Image.Image, letters: Image.Image, seed: int) -> Image.Image:
    """Chữ màu lửa loang lổ, viền nâu sẫm, quầng sáng trắng."""
    lit, shade = _relief(letters, 2)
    noise = np.random.default_rng(seed).random((20, 40)).astype(np.float32)
    small = Image.fromarray((noise * 255).astype(np.uint8))
    clouds = np.asarray(small.resize(letters.size, Image.Resampling.BICUBIC), np.float32) / 255
    rows = np.zeros(lit.shape, np.float32)  # 0 ở đầu dòng, 1 ở chân dòng
    filled = np.asarray(letters).max(axis=1) > 60
    start = None
    for y, on in enumerate([*filled, False]):
        if on and start is None:
            start = y
        elif not on and start is not None:
            rows[start:y] = np.linspace(0, 1, y - start)[:, None]
            start = None
    heat = np.clip(rows * 0.75 + clouds * 0.6 - 0.2, 0, 1)
    stops = np.array((0, 0.45, 0.8, 1))
    tones = np.array(((88, 40, 18), (170, 62, 14), (232, 134, 20), (255, 206, 70)), np.float32)
    color = np.stack([np.interp(heat, stops, tones[:, c]) for c in range(3)], 2)
    edge = np.clip(np.maximum(lit, shade) * 1.1, 0, 1)[..., None]
    color += edge * (np.array((58, 24, 12), np.float32) - color) * 0.8
    face = Image.fromarray(color.clip(0, 255).astype(np.uint8))
    return Image.composite(face, _halo(back, letters, (255, 252, 240), 5), letters)


def _next_episode(raw: bytes) -> bytes:
    """Ảnh chờ «Next Episode»: nền đen có hoa văn mờ, đối xứng bốn phía quanh tâm."""
    image = decode(raw)
    pixels = np.asarray(image).copy()
    text = Image.fromarray(((pixels.max(axis=2) > 60) & _inner(pixels.shape)).astype(np.uint8) * 255)
    hidden = np.asarray(text.filter(ImageFilter.MaxFilter(13))) > 0
    cx, cy = 480, 271
    y, x = np.nonzero(hidden)
    done = np.zeros(len(y), bool)
    out = pixels.copy()
    for to_x, to_y in ((x, 2 * cy - y), (cx + y - cy, cy + x - cx), (cx + y - cy, cy - x + cx)):
        inside = (to_x >= 62) & (to_x < 898) & (to_y >= 0) & (to_y < pixels.shape[0])
        good = ~done & inside
        good[good] &= ~hidden[to_y[good], to_x[good]]
        out[y[good], x[good]] = pixels[to_y[good], to_x[good]]
        done |= good
    for px, py in zip(x[~done], y[~done]):
        column = np.nonzero(~hidden[:, px])[0]
        out[py, px] = pixels[column[np.abs(column - py).argmin()], px]
    back = Image.fromarray(out)
    # Arial Black ép ngang; chữ đầu cao hơn và màu đỏ sẫm như ảnh gốc.
    first, first_base = black_letters.draw("T", 132)
    rest, base = black_letters.draw("ập tiếp theo", 112, tracking=-0.03)
    ratio = 740 / (first.width + rest.width)
    first = first.resize((round(first.width * ratio), first.height), Image.Resampling.LANCZOS)
    rest = rest.resize((round(rest.width * ratio), rest.height), Image.Resampling.LANCZOS)
    left = cx - 370
    red, white = Image.new("L", image.size), Image.new("L", image.size)
    red.paste(first, (left, NEXT_BASE - first_base))
    white.paste(rest, (left + first.width - 8, NEXT_BASE - base))
    back.paste((255, 255, 255), (0, 0), white)
    back.paste((165, 92, 102), (0, 0), red)
    letters = ImageChops.lighter(red, white)
    changed = ImageChops.lighter(Image.fromarray(hidden.astype(np.uint8) * 255), letters)
    return encode(raw, back, changed)


def _inner(shape) -> np.ndarray:
    area = np.zeros(shape[:2], bool)
    area[170:310, 70:890] = True
    return area


def draw(files: dict[str, bytes], composer) -> dict[str, bytes]:
    """Nhận các file gốc theo `names()`, trả file đã vẽ chữ Việt."""
    numbers = [*MAIN, *ETNA]
    images = {number: decode(files[name(number)]) for number in numbers}
    background, covered = clean_background([image.crop(BOX) for image in images.values()])
    out = {}
    for number in numbers:
        if number in MAIN:
            letters = _letters(background.size, MAIN[number], composer, 0)
            image = _paint_main(background, letters)
        else:
            letters = _letters(background.size, ETNA[number], composer, number)
            image = _paint_etna(background, letters, number)
        area = ImageChops.lighter(covered, letters.filter(ImageFilter.MaxFilter(25)))
        changed = Image.new("L", images[number].size)
        changed.paste(area, BOX[:2])
        images[number].paste(image, BOX[:2], area)
        out[name(number)] = encode(files[name(number)], images[number], changed)
    out[name(NEXT)] = _next_episode(files[name(NEXT)])
    return out
