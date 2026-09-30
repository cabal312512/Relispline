"""Small, self-contained identity for live and offline views."""
import base64
from pathlib import Path
_SVG = Path(__file__).with_name("assets").joinpath("icon.svg").read_bytes()
ICON_URI = "data:image/svg+xml;base64," + base64.b64encode(_SVG).decode("ascii")
MARK = '<img src="' + ICON_URI + '" width="27" height="27" alt="" style="display:block">'
FAVICON = '<link rel="icon" type="image/svg+xml" href="' + ICON_URI + '">'
