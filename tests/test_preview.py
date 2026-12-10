from unittest.mock import patch
import pytest
from blandforge.runtime import preview_report
pytest.importorskip("cv2")

def test_preview_failure(tmp_path):
    with patch("blandforge.render_analysis.analyze_png",return_value={"valid":True,"touches_frame":True}):
        result=preview_report(tmp_path,["hero.png"])
    assert result["status"]=="fail"
    assert result["defects"][0]["code"]=="PREVIEW_FRAMING"

def test_preview_success(tmp_path):
    with patch("blandforge.render_analysis.analyze_png",return_value={"valid":True,"touches_frame":False}):
        result=preview_report(tmp_path,["hero.png"])
    assert result["status"]=="pass"
