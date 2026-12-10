"""
Facade wrapper preserving ImageIntelligenceAgent compatibility over
ImageRecognitionAgent and VisualSimilarityAgent.
"""
from typing import Dict, List, Optional, Tuple
from .image_recognition_agent import ImageRecognitionAgent
from .visual_similarity_agent import VisualSimilarityAgent


class ImageIntelligenceAgent:
    name = "Image Intelligence Agent"

    def __init__(self):
        self.recognition = ImageRecognitionAgent()
        self.similarity = VisualSimilarityAgent()

    def analyze_image(self, image_path: str) -> Dict:
        return self.recognition.analyze_path(image_path)

    def analyze_image_bytes(self, raw_bytes: bytes, filename: str = "upload.png") -> Dict:
        return self.recognition.analyze_bytes(raw_bytes, filename)

    def compare_images(self, lost_features: Dict, found_features: Dict) -> Tuple[Optional[float], List[str]]:
        res = self.similarity.compare(lost_features, found_features)
        return res.score, res.reasons
