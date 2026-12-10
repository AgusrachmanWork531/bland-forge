"""Render engine identifiers changed across Blender releases; selection must probe, not guess."""
import pytest
from blandforge.render_engine import pick_engine

def test_blender_5_selects_eevee_because_next_identifier_was_removed():
    # Blender 4.5+ folded EEVEE Next into BLENDER_EEVEE and dropped BLENDER_EEVEE_NEXT.
    assert pick_engine({"BLENDER_EEVEE","BLENDER_WORKBENCH","CYCLES"})=="BLENDER_EEVEE"

def test_blender_42_prefers_eevee_next_when_both_exist():
    assert pick_engine({"BLENDER_EEVEE_NEXT","BLENDER_EEVEE","CYCLES"})=="BLENDER_EEVEE_NEXT"

def test_falls_back_to_cycles_when_no_eevee_is_available():
    assert pick_engine({"CYCLES","BLENDER_WORKBENCH"})=="CYCLES"

def test_rejects_build_with_no_supported_engine():
    with pytest.raises(RuntimeError):
        pick_engine({"BLENDER_WORKBENCH"})
