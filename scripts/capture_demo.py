"""Script automatizado (Playwright + Pillow) para gerar capturas de tela e GIF de demonstração."""

from __future__ import annotations

import io
import sys
import threading
import time
from pathlib import Path
from typing import List

from PIL import Image
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from frontend.web_app import arvore_web  # noqa: E402

DOCS_IMAGES_DIR = PROJECT_ROOT / "docs" / "images"
PORT = 5055
BASE_URL = f"http://127.0.0.1:{PORT}"


class _ServerThread(threading.Thread):
    def __init__(self, app, host: str, port: int):
        super().__init__(daemon=True)
        self.server = make_server(host, port, app)
        self.ctx = app.app_context()
        self.ctx.push()

    def run(self) -> None:
        self.server.serve_forever()

    def shutdown(self) -> None:
        self.server.shutdown()


def _capture_gif_frame(page, frames: List[Image.Image], width: int = 1120) -> None:
    raw = page.screenshot(type="png")
    img = Image.open(io.BytesIO(raw)).convert("RGBA")
    ratio = width / img.width
    resized = img.resize((width, int(img.height * ratio)), Image.Resampling.LANCZOS)
    frames.append(resized.convert("P", palette=Image.Palette.ADAPTIVE, colors=256))


def main() -> None:
    DOCS_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    server = _ServerThread(arvore_web.app, "127.0.0.1", PORT)
    server.start()
    time.sleep(0.5)

    console_errors: List[str] = []
    frames: List[Image.Image] = []

    try:
        with sync_playwright() as p:
            browser = None
            for channel in ("msedge", "chrome", None):
                try:
                    kwargs = {"headless": True}
                    if channel:
                        kwargs["channel"] = channel
                    browser = p.chromium.launch(**kwargs)
                    break
                except Exception:
                    continue
            if browser is None:
                raise RuntimeError("Nenhum navegador Chromium/Edge/Chrome disponível para Playwright.")
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.on(
                "pageerror",
                lambda err: console_errors.append(f"pageerror: {err}"),
            )
            page.on(
                "console",
                lambda msg: console_errors.append(f"console.{msg.type}: {msg.text}")
                if msg.type == "error"
                else None,
            )

            # 1. Abre aplicação em modo escuro (padrão)
            page.goto(BASE_URL, wait_until="networkidle")
            page.wait_for_timeout(300)

            # 2. Seleciona Árvore B+ e carrega exemplo rápido
            page.click('.tree-pill[data-tree="bplus"]')
            page.click("#btnPreset")
            page.wait_for_selector("#treeSvg:not(.hidden)")
            page.wait_for_timeout(450)
            _capture_gif_frame(page, frames)

            # 3. Executa busca por intervalo [6, 20] na B+ (destaca folhas e trace)
            page.fill("#rangeStart", "6")
            page.fill("#rangeEnd", "20")
            page.click('#formRange button[type="submit"]')
            page.wait_for_timeout(550)
            page.screenshot(path=str(DOCS_IMAGES_DIR / "visualizer_bplus_dark.png"))
            _capture_gif_frame(page, frames)

            # 4. Seleciona Árvore B* e carrega exemplo rápido
            page.click('.tree-pill[data-tree="bstar"]')
            page.click("#btnPreset")
            page.wait_for_selector("#treeSvg:not(.hidden)")
            page.wait_for_timeout(450)
            _capture_gif_frame(page, frames)

            # 5. Alterna para tema Claro e captura screenshot da Árvore B*
            page.click("#themeToggle")
            page.wait_for_timeout(400)
            page.screenshot(path=str(DOCS_IMAGES_DIR / "visualizer_bstar_light.png"))

            # Volta para tema Escuro
            page.click("#themeToggle")
            page.wait_for_timeout(300)

            # 6. Abre aba Benchmark e executa comparativo (1000 chaves, m=5)
            page.click("#tabBenchmark")
            page.wait_for_timeout(300)
            page.click("#btnRunBenchmark")
            page.wait_for_selector("#benchmarkResults:not(.hidden)")
            page.wait_for_timeout(600)
            page.screenshot(path=str(DOCS_IMAGES_DIR / "benchmark_dark.png"))
            _capture_gif_frame(page, frames)

            browser.close()
    finally:
        server.shutdown()

    if console_errors:
        raise RuntimeError(f"Erros detectados no navegador: {console_errors}")

    if frames:
        gif_path = DOCS_IMAGES_DIR / "demo.gif"
        frames[0].save(
            gif_path,
            save_all=True,
            append_images=frames[1:],
            duration=1800,
            loop=0,
            optimize=True,
        )
        print(f"GIF salvo em: {gif_path}")

    print("Capturas geradas com sucesso em:", DOCS_IMAGES_DIR)


if __name__ == "__main__":
    main()
