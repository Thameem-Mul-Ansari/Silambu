"""Re-creates the sample screenshots in backend/app/mock_shots. Needs requirements-live.txt."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

from app.services import mockworld as mw  # noqa: E402

OUT = ROOT / "backend" / "app" / "mock_shots"
OUT.mkdir(exist_ok=True)


def main(browser_path: str | None = None):
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=browser_path)
        phone, desk = b.new_page(viewport=dict(width=390, height=760)), b.new_page(viewport=dict(width=1100, height=640))
        for d in mw.SITES:
            jobs = [(phone, "phone", 0, d)]
            if mw.SITES[d]["cloak"]:
                jobs.append((desk, "desktop", 0, f"{d}-desktop"))
            if mw.page(d, "phone", 1)["html"] != mw.page(d)["html"]:
                jobs.append((phone, "phone", 1, f"{d}-v1"))
            for tab, view, check, name in jobs:
                html = mw.page(d, view, check)["html"]
                if not html:
                    continue
                tab.set_content(html)
                f = OUT / f"{name}.png"
                tab.screenshot(path=f, full_page=view == "phone")
                Image.open(f).convert("P", palette=Image.Palette.ADAPTIVE, colors=128).save(f)
        b.close()
    print(len(list(OUT.glob("*.png"))), "pictures saved")


if __name__ == "__main__":
    main(*sys.argv[1:2])
