"""Multi-agent AI package for SmartFind AI (10 modular agents + typed contracts)."""
from .base_agent import AgentResult
from .coordinator_agent import CoordinatorAgent, MatchingCoordinatorAgent
from .image_recognition_agent import ImageRecognitionAgent
from .visual_similarity_agent import VisualSimilarityAgent
from .image_intelligence_agent import ImageIntelligenceAgent
from .description_matching_agent import DescriptionAnalysisAgent, DescriptionMatchingAgent
from .location_agent import LocationAgent
from .time_agent import TimeAgent
from .location_time_agent import LocationTimeAgent
from .duplicate_detection_agent import DuplicateDetectionAgent
from .trust_spam_agent import TrustSpamDetectionAgent
from .ownership_verification_agent import OwnershipVerificationAgent
from .notification_agent import NotificationAgent

__all__ = [
    "AgentResult",
    "CoordinatorAgent",
    "MatchingCoordinatorAgent",
    "ImageRecognitionAgent",
    "VisualSimilarityAgent",
    "ImageIntelligenceAgent",
    "DescriptionAnalysisAgent",
    "DescriptionMatchingAgent",
    "LocationAgent",
    "TimeAgent",
    "LocationTimeAgent",
    "DuplicateDetectionAgent",
    "TrustSpamDetectionAgent",
    "OwnershipVerificationAgent",
    "NotificationAgent",
]
