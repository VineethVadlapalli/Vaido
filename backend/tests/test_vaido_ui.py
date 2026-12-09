"""UI redesign: the new stylesheet, icon set and screens are served, and the safety copy is still on the page."""
import os
import re

os.environ["SARVAM_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402

client = TestClient(app)
LINE = "Vaido does not give medical advice. It repeats what your doctor and pharmacist decided."


def test_index_loads_design_system_and_icons_and_keeps_footer():
    html = client.get("/").text
    assert 'href="vaido.css"' in html
    assert html.index('src="icons.js"') < html.index('src="phone-widget.js"') < html.index('src="screens/staff.js"')
    assert LINE in html
    assert 'id="banner"' in html  # "Sarvam key not set" stays visible on every screen


def test_assets_are_served():
    for path in ["/vaido.css", "/icons.js", "/screens/home.js", "/screens/counter.js",
                 "/screens/inbox.js", "/screens/vphone.js", "/screens/staff.js"]:
        r = client.get(path)
        assert r.status_code == 200, path
        assert len(r.text) > 500, path


def test_staff_screens_use_no_emoji_icons():
    # Staff UI uses the stroke icon set; emoji render differently on every device.
    emoji = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
    for path in ["/screens/home.js", "/screens/counter.js", "/screens/inbox.js", "/screens/vphone.js", "/screens/staff.js"]:
        found = emoji.findall(client.get(path).text)
        assert not found, (path, found)


def test_design_tokens_present():
    css = client.get("/vaido.css").text
    for token in ["--v-brand: #0A7C59", "--v-accent: #FFC233", "--v-danger: #D92D20", "prefers-reduced-motion"]:
        assert token in css


def test_counter_keeps_safety_copy():
    js = client.get("/screens/counter.js").text
    assert "Vaido does not read the photo" in js            # no pretend OCR
    assert "suggested" in js                                # flags are suggestions, the pharmacist decides
    assert "pressing 9 on any call" in js                   # how to withdraw consent
