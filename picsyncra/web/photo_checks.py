"""Advisory photo checks. Only called by the separate preview request."""

from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat


def thumbnail_warnings(image, rule):
    image.thumbnail((256, 256))
    rgb = image.convert("RGB")
    gray = rgb.convert("L")
    warnings = []
    if rule.get("brightness") and not 40 <= ImageStat.Stat(gray).mean[0] <= 245:
        warnings.append("Sprawdź jasność zdjęcia.")
    if min(rgb.size) < 4:
        return warnings
    if rule.get("blur"):
        edges = gray.filter(ImageFilter.FIND_EDGES)
        if ImageStat.Stat(edges.crop((1, 1, rgb.width - 1, rgb.height - 1))).var[0] < 60:
            warnings.append("Możliwe rozmycie.")
    white = Image.new("RGB", rgb.size, "white")
    mask = ImageChops.difference(rgb, white).convert("L").point(lambda x: 255 if x > 22 else 0)
    box = mask.getbbox()
    if box and rule.get("margins"):
        left, top, right, bottom = box
        if min(left / rgb.width, top / rgb.height, 1-right / rgb.width, 1-bottom / rgb.height) < .02:
            warnings.append("Sprawdź marginesy przy krawędzi.")
    if rule.get("background") and any(mask.getpixel(p) for p in [(0, 0), (-1, 0), (0, -1), (-1, -1)]):
        warnings.append("Tło w rogach odbiega od bieli.")
    return warnings


def quality_warnings(image, path, rule):
    width, height = image.size
    if image.getexif().get(274) in (5, 6, 7, 8):
        width, height = height, width
    warnings = []
    for key, actual, label in (("width", width, "Szerokość"), ("height", height, "Wysokość")):
        if actual < rule.get(key, 0):
            warnings.append(f"{label} {actual} px poniżej minimum {rule[key]:g} px.")
    ratio = width / height
    if ratio < rule.get("min_ratio", 0) or ratio > (rule.get("max_ratio") or float("inf")):
        warnings.append(f"Proporcje {ratio:.2f} poza zakresem.")
    formats = rule.get("formats", "").upper().replace(",", " ").split()
    if formats and image.format not in formats and not (image.format == "JPEG" and "JPG" in formats):
        warnings.append(f"Format {image.format}, oczekiwany {', '.join(formats)}.")
    if rule.get("max_kb") and path.stat().st_size > rule["max_kb"] * 1024:
        warnings.append(f"Plik przekracza {rule['max_kb']:g} KB.")
    if any(rule.get(k) for k in ("brightness", "blur", "margins", "background")):
        warnings.extend(thumbnail_warnings(ImageOps.exif_transpose(image), rule))
    return warnings


def check_photos(paths, settings, max_pixels=80_000_000):
    result = {}
    for prefix, source in paths.items():
        rule = settings.get("slots", {}).get(prefix, {})
        path = Path(source)
        if not rule or path.suffix.lower() == ".pdf":
            continue
        try:
            with Image.open(path) as image:
                if image.width * image.height > max_pixels:
                    raise ValueError("pixel limit")
                warnings = quality_warnings(image, path, rule)
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            warnings = ["Nie można odczytać obrazu do analizy."]
        if warnings:
            result[prefix] = warnings
    return result
