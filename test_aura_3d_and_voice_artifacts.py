"""Verification tests for standalone AURA 3D Studio and Voice HUD artifacts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def test_aura_3d_studio_structure_and_offline_safety():
    html = (ROOT / "aura_3d_studio.html").read_text(encoding="utf-8")
    assert "<title>AURA 3D Studio" in html
    assert "data-mode=\"geometry\"" in html
    assert "data-mode=\"agent\"" in html
    assert "data-mode=\"orbital\"" in html
    assert "aura_prompt_to_3d" in html
    assert "http://" not in html and "https://" not in html


def test_aura_voice_hud_structure_and_offline_safety():
    html = (ROOT / "aura_voice_hud.html").read_text(encoding="utf-8")
    assert "<title>AURA Voice HUD" in html
    assert "btnStartCall" in html
    assert "btnEndCall" in html
    assert "SpeechRecognition" in html
    assert "speechSynthesis" in html
    assert "http://" not in html and "https://" not in html
