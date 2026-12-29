"""Images of the graphical editor: small ones are cached, large ones are drawn directly and look the same"""
import cairo
import pytest


def draw(cache, zoom, clear=False):
    """Draw a rectangle, which is larger than the image, at (10, 20) of a surface and return the pixels"""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 200, 200)
    context = cairo.Context(surface)
    context.scale(zoom, zoom)
    position = 10 / zoom, 20 / zoom
    from_cache, _, _ = cache.get_cached_image(100 / zoom, 50 / zoom, zoom, {"color": "red"}, clear=clear)
    if not from_cache:
        c = cache.get_context_for_image(zoom, context, position)
        c.rectangle(-10, -10, 1000, 1000)
        c.set_source_rgb(1, 0, 0)
        c.fill()
    cache.copy_image_to_context(context, position)
    # the context must be the same as before
    assert context.get_matrix() == cairo.Matrix(zoom, 0, 0, zoom, 0, 0)
    assert context.clip_extents() == pytest.approx((0, 0, 200 / zoom, 200 / zoom))
    surface.flush()
    return from_cache, bytes(surface.get_data())


def test_small_image_is_cached():
    from rafcon.gui.mygaphas.utils.cache.image_cache import ImageCache
    cache = ImageCache()
    from_cache, pixels = draw(cache, 1)
    assert not from_cache
    assert draw(cache, 1) == (True, pixels)
    assert draw(cache, 1, clear=True) == (False, pixels)


def test_large_image_is_drawn_directly(monkeypatch):
    from rafcon.gui.mygaphas.utils.cache import image_cache
    _, pixels = draw(image_cache.ImageCache(), 1)
    monkeypatch.setattr(image_cache, "MAX_ALLOWED_AREA", 100)
    cache = image_cache.ImageCache()
    assert cache.get_cached_image(100, 50, 1)[:2] == (False, None)
    for _ in range(2):
        assert draw(cache, 1) == (False, pixels)


def test_size_of_images_is_limited():
    from rafcon.gui.mygaphas.utils.cache import image_cache
    cache = image_cache.ImageCache()
    for zoom in (1, 5, 20, 1000):
        _, image, _ = cache.get_cached_image(100, 100, zoom)
        assert image is None or image.get_width() * image.get_height() <= image_cache.MAX_ALLOWED_AREA
    assert image is None


if __name__ == '__main__':
    pytest.main(['-s', __file__])
