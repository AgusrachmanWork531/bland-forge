"""Exposure adapts to what the render actually measures, within a bounded search."""
import math
import pytest
from blandforge.exposure import brightness_band, solve_exposure

def logistic(shift,slope=1.1):
    """Monotonic stand-in for the real tone response; brightness rises with exposure."""
    return lambda ev:(lambda v:(v,v))(1/(1+math.exp(-(ev+shift)*slope)))

def test_no_brightness_check_means_no_band():
    assert brightness_band([{"view":"hero","metric":"contrast_std","min":.045,"max":1.0}]) is None

def test_single_brightness_check_gives_its_band():
    assert brightness_band([{"view":"front","metric":"brightness_mean","min":.3,"max":.86}])==(.3,.86)

def test_several_checks_intersect_to_the_tightest_band():
    checks=[{"view":"front","metric":"brightness_mean","min":.3,"max":.86},
            {"view":"hero","metric":"brightness_mean","min":.4,"max":.8}]
    assert brightness_band(checks)==(.4,.8)

def test_contradictory_bands_disable_adaptation_and_let_the_gate_report_it():
    checks=[{"view":"front","metric":"brightness_mean","min":.8,"max":.9},
            {"view":"hero","metric":"brightness_mean","min":.1,"max":.2}]
    assert brightness_band(checks) is None

def test_a_render_already_inside_the_band_is_left_exactly_alone():
    ev,mode=solve_exposure(logistic(0.0),nominal=-0.3,band=(.3,.86))
    assert ev==-0.3 and mode=="nominal"

def test_an_overexposed_render_is_brought_just_inside_the_band():
    measure=logistic(3.5)
    assert measure(-0.3)[1]>.86
    ev,mode=solve_exposure(measure,nominal=-0.3,band=(.3,.86))
    assert mode=="adapted" and ev<-0.3
    assert .3<=measure(ev)[1]<=.86

def test_an_underexposed_render_is_raised_into_the_band():
    measure=logistic(-2.0)
    assert measure(-0.3)[0]<.3
    ev,mode=solve_exposure(measure,nominal=-0.3,band=(.3,.86))
    assert mode=="adapted" and ev>-0.3
    assert .3<=measure(ev)[0]<=.86

def test_a_subject_outside_the_search_span_is_reported_bounded_not_fixed():
    measure=logistic(12.0)
    ev,mode=solve_exposure(measure,nominal=-0.3,band=(.3,.86),span=3.0)
    assert mode=="bounded"
    assert ev==pytest.approx(-3.3,abs=1e-6)
    assert measure(ev)[1]>.86, "the gate must still see the failure"
