import pytest
from core.image_quality.quality_analyzer import QualityAnalyzer
from core.image_quality.quality_result import QualityLevel

def test_calculate_required_pixels():
    # A4 width is 21 cm, at 300 DPI: (21 / 2.54) * 300 = ~2480
    w, h = QualityAnalyzer.calculate_required_pixels(21.0, 29.7, 300)
    assert w == 2481
    assert h == 3508

def test_analyze_good_quality():
    result = QualityAnalyzer.analyze(3000, 4000, 10.0, 15.0, 300)
    assert result.level == QualityLevel.GOOD
    
def test_analyze_warning_quality():
    # Required for 10x15 at 300 dpi is ~ 1182x1772
    # Warning threshold is 0.8 => ~ 945x1417
    result = QualityAnalyzer.analyze(1000, 1500, 10.0, 15.0, 300)
    assert result.level == QualityLevel.WARNING
    
def test_analyze_critical_quality():
    # Below 0.8
    result = QualityAnalyzer.analyze(800, 600, 10.0, 15.0, 300)
    assert result.level == QualityLevel.CRITICAL

def test_analyze_rotation_agnostic():
    # If the image is 15x10 but the slot is 10x15, it should still be GOOD
    result = QualityAnalyzer.analyze(1772, 1182, 10.0, 15.0, 300)
    assert result.level == QualityLevel.GOOD
