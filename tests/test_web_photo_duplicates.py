from PIL import Image, ImageDraw

from picsyncra.web.photo_checks import check_photos


def test_duplicate_pairs(tmp_path):
    image = Image.new("RGB", (128, 128), "white")
    ImageDraw.Draw(image).rectangle((20, 20, 100, 100), fill="red")
    paths = {k: tmp_path / k for k in ("a.png", "new.png", "pixels.bmp", "compressed.jpg", "blue.png")}
    image.save(paths["a.png"])
    paths["new.png"].write_bytes(paths["a.png"].read_bytes())
    image.save(paths["pixels.bmp"])
    image.save(paths["compressed.jpg"], quality=75)
    ImageDraw.Draw(image).rectangle((20, 20, 100, 100), fill="blue")
    image.save(paths["blue.png"])
    assert check_photos(paths, {}) == {}
    rules = {"duplicates": True}
    result = check_photos(paths, rules)
    assert set(result) == {"a.png", "new.png", "pixels.bmp"}
    assert "a.png" == result["new.png"][0]["other"]
    rules.update(similarity=True, threshold=98)
    from itertools import combinations
    expected = {frozenset(pair) for pair in combinations(set(paths) - {"blue.png"}, 2)}
    actual = {frozenset((prefix, item["other"]))
              for prefix, warnings in check_photos(paths, rules).items() for item in warnings}
    assert actual == expected
