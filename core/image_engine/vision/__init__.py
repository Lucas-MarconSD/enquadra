"""
Vision Engine
=============

Módulo responsável pela análise inteligente de composição, detecção de rostos e assuntos.
"""
from .face_detector import FaceDetector
from .subject_detector import SubjectDetector
from .composition_analyzer import CompositionAnalyzer

__all__ = ["FaceDetector", "SubjectDetector", "CompositionAnalyzer"]
