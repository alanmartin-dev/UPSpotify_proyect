from app.tools.capture import render_png

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def test_render_png_writes_an_image_with_the_console_text(tmp_path):
    out = tmp_path / "salida.png"

    render_png("\x1b[32m3 passed\x1b[0m in 0.12s", out, title="pytest")

    assert out.read_bytes()[:8] == PNG_MAGIC
    assert out.stat().st_size > 1000
