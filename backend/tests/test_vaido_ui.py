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
                 "/screens/inbox.js", "/screens/vphone.js", "/screens/staff.js", "/screens/pickups.js"]:
        r = client.get(path)
        assert r.status_code == 200, path
        assert len(r.text) > 500, path


def test_staff_screens_use_no_emoji_icons():
    # Staff UI uses the stroke icon set; emoji render differently on every device.
    emoji = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
    for path in ["/screens/home.js", "/screens/counter.js", "/screens/inbox.js", "/screens/vphone.js", "/screens/staff.js", "/screens/family.js", "/screens/pickups.js"]:
        found = emoji.findall(client.get(path).text)
        assert not found, (path, found)


def test_design_tokens_present():
    css = client.get("/vaido.css").text
    for token in ["--v-brand: #0E7C7B", "--v-accent: #F26B4F", "--v-ok: #1A9E5C", "--v-danger: #D0342C", "prefers-reduced-motion"]:
        assert token in css


def test_counter_keeps_safety_copy():
    js = client.get("/screens/counter.js").text
    assert "Vaido does not read the photo" in js            # no pretend OCR
    assert "suggested" in js                                # flags are suggestions, the pharmacist decides
    assert "pressing 9 on any call" in js                   # how to withdraw consent


def test_family_is_inside_the_shared_shell():
    js = client.get("/screens/family.js").text
    assert "staff: true" in js and "t('family_title')" in js   # same shell, patient text still from i18n
    app_js = client.get("/app.js").text
    assert "classList.toggle('shell', shell)" in app_js        # one sidebar on every screen


def test_frontend_is_revalidated_so_redeploys_show_up():
    assert client.get("/screens/family.js").headers["cache-control"] == "no-cache"
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/fonts/Inter-normal-latin.woff2").headers["cache-control"]


def test_patient_app_uses_the_shared_skin():
    html = client.get("/").text
    assert html.index("icons.js") < html.index("patient-skin.js") < html.index("app.js")
    assert "classList.toggle('patient'" in client.get("/app.js").text
    skin = client.get("/patient-skin.js").text
    assert "Icon.svg" in skin and "MutationObserver" in skin
    assert "body.patient .tabs" in client.get("/vaido.css").text


def test_pickups_in_sidebar_and_refill_date_button_enabled():
    staff = client.get("/screens/staff.js").text
    assert "id: 'pickups'" in staff and "call_type: 'refill_due'" in staff
    assert "Arrives in Phase 3" not in staff
    assert 'src="screens/pickups.js"' in client.get("/").text


def test_family_screen_vaido_view_keeps_round_2_and_has_no_emoji():
    fam = client.get("/screens/family.js").text
    assert "/api/family/patients" in fam and "VCall.mount(" in fam and "{ family: pid }" in fam
    assert "Round2Family.render(" in fam and "/api/family?lang=" in fam  # Round 2 caregiver view still there
    assert "Family plan" in fam
    phone = client.get("/screens/vphone.js").text
    assert "/api/family/phone/" in phone
    for js in (fam, phone):
        assert not re.search("[\U0001F300-\U0001FAFF☀-➿]", js)


def test_owner_dashboard_and_qr_reader_are_wired():
    page = client.get("/").text
    assert 'src="screens/owner.js"' in page and 'src="qr-scan.js"' in page
    owner = client.get("/screens/owner.js").text
    assert "Vaido brought back" in owner and "/api/owner/summary" in owner and "/api/billing/import" in owner
    assert "Stock forecast" in owner and "<svg" in owner
    qr = client.get("/qr-scan.js").text
    assert "BarcodeDetector" in qr and "cdnjs.cloudflare.com/ajax/libs/jsqr/" in qr and "integrity" in qr
    assert "does not check whether the medicine is genuine" in qr
    counter = client.get("/screens/counter.js").text
    assert "QrScan.open()" in counter and 'id="qr" disabled' not in counter
    for js in (owner, qr):
        assert not re.search("[\U0001F300-\U0001FAFF☀-➿]", js)


def test_intended_use_and_roadmap_say_the_right_things():
    info = client.get("/screens/info.js").text
    assert ("Vaido communicates the prescriber's and pharmacist's instructions.\n"
            "          It does not recommend, calculate or change doses.") in info
    assert "Vaido processes it on the pharmacy\\'s behalf" in info
    for item in ("Exotel", "DLT", "WhatsApp", "Pharma-sponsored", "anonymised", "udhaar", "July 2028", "ABHA"):
        assert item in info, item
    assert info.count("Planned, not built") >= 2  # page badge + every card
    assert "id: 'intended'" in client.get("/screens/staff.js").text
    assert 'href="#roadmap"' in client.get("/screens/owner.js").text


def test_text_size_control_on_every_screen_and_phone_keyboard():
    page = client.get("/").text
    assert 'href="#intended"' in page and 'data-ts="lg"' in page and 'data-ts="xl"' in page
    assert 'src="text-size.js"' in page
    css = client.get("/vaido.css").text
    assert 'html[data-text="xl"] #root' in css
    phone = client.get("/phone-widget.js").text
    assert "aria-keyshortcuts" in phone and "e.key === 'Enter'" in phone and "e.key === 'Escape'" in phone


def test_demo_script_is_wired():
    page = client.get("/").text
    assert 'src="screens/demo.js"' in page
    demo = client.get("/screens/demo.js").text
    assert demo.count("{ title: ") == 13  # the 13 finale steps, in order (Phase 10 added two, Phase 11 one)
    assert "window.FamilyDemo" in client.get("/screens/family.js").text
    assert "window.OwnerDemo" in client.get("/screens/owner.js").text
    for api in ("/api/demo/seed", "/api/demo/story", "/api/demo/ramesh", "/api/refills/"):
        assert api in demo, api
    assert "Start / reset demo" in demo and "confirm(" in demo  # reseeding asks first
    phone = client.get("/screens/vphone.js").text
    assert "function autopilot(plan)" in phone and "destroy:" in phone
    counter = client.get("/screens/counter.js").text
    assert "window.CounterDemo" in counter and "startTimer()" in counter
    staff = client.get("/screens/staff.js").text
    assert "Demo data" in staff and "moveClock" in staff
    css = client.get("/vaido.css").text
    assert ".ds-steps" in css and '.cb-btns button:not([data-c="now"]) .ic' in css  # mobile demo bar fits
