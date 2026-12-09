import pytest
import numpy as np
from core.image_engine.vision.face_detector import FaceDetector
from core.image_engine.vision.subject_detector import SubjectDetector
from core.image_engine.vision.composition_analyzer import CompositionAnalyzer

def test_face_detector_init():
    try:
        detector = FaceDetector()
        if detector.face_cascade.empty():
            pytest.skip("OpenCV haarcascade XML not found in this environment. Skipping.")
        detector.close()
    except Exception as e:
        pytest.fail(f"FaceDetector failed to initialize: {e}")

def test_subject_detector_fallback():
    detector = SubjectDetector()
    # Create a dummy image
    image = np.zeros((100, 100, 3), dtype=np.uint8)
    
    result = detector.detect(image)
    assert "center" in result
    center = result["center"]
    assert len(center) == 2
    # In a black image, static saliency might fail or return the center
    # or fallback to [0.5, 0.5]
    assert 0.0 <= center[0] <= 1.0
    assert 0.0 <= center[1] <= 1.0

def test_composition_analyzer_no_face():
    analyzer = CompositionAnalyzer()
    
    vision_data = analyzer.analyze(faces=[], subject={"center": [0.6, 0.4]})
    assert vision_data["face_detected"] is False
    assert vision_data["subject_center"] == [0.6, 0.4]
    
    # Image 1000x500 (Landscape 2.0). Target 10x15 vertical (2/3).
    # Since image is landscape and target is portrait, target should adapt to 1.5.
    crop = analyzer.get_recommended_crop(vision_data, 1000, 500, 2/3)
    
    # 500 * 1.5 = 750 width. height = 500.
    assert crop["width"] == 750
    assert crop["height"] == 500
    
    # Center of subject is at [0.6, 0.4] -> pixel (600, 200).
    # crop_w = 750, crop_h = 500.
    # ideal_x = 600 - (750 * 0.5) = 225
    # ideal_y = 200 - (500 * 0.5) = -50 -> clamped to 0
    assert crop["x"] == 225
    assert crop["y"] == 0

def test_composition_analyzer_with_face():
    analyzer = CompositionAnalyzer()
    
    faces = [
        {"center": [0.5, 0.2]} # Face at top center
    ]
    
    vision_data = analyzer.analyze(faces=faces, subject={"center": [0.5, 0.5]})
    assert vision_data["face_detected"] is True
    assert vision_data["face_center"] == [0.5, 0.2]
    
    # Image 1000x1000. Target square (1.0).
    # crop size = 1000x1000
    crop = analyzer.get_recommended_crop(vision_data, 1000, 1000, 1.0)
    assert crop["width"] == 1000
    assert crop["height"] == 1000
    assert crop["x"] == 0
    assert crop["y"] == 0
    
    # Image 1000x1500 (Portrait). Target 10x15 (2/3).
    # crop size = 1000x1500.
    crop = analyzer.get_recommended_crop(vision_data, 1000, 1500, 2/3)
    assert crop["width"] == 1000
    assert crop["height"] == 1500
    assert crop["x"] == 0
    assert crop["y"] == 0
    
    # Image 1000x2000 (Portrait 0.5). Target 10x15 (2/3).
    # Since both are portrait, NO flip occurs.
    # crop size = 1000 x 1500
    crop = analyzer.get_recommended_crop(vision_data, 1000, 2000, 2/3)
    assert crop["width"] == 1000
    assert crop["height"] == 1500
    
    # Face center at [0.5, 0.2] -> pixel (500, 400).
    # crop_w = 1000, crop_h = 1500.
    # ideal_x = 500 - (1000 * 0.5) = 0
    # ideal_y = 400 - (1500 * 0.20) = 100
    assert crop["x"] == 0
    assert crop["y"] == 100
