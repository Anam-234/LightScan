import cv2
import numpy as np
import logging
from typing import List, Dict, Tuple
from config import Config

logger = logging.getLogger(__name__)

class EmergencyLightDetector:
    """
    Computer vision-based emergency light detection using OpenCV
    Detects rectangular/shaded shapes that represent emergency lighting fixtures
    """
    
    def __init__(self):
        self.min_area = Config.MIN_CONTOUR_AREA
        self.max_area = Config.MAX_CONTOUR_AREA
        self.aspect_ratio_range = Config.ASPECT_RATIO_RANGE
        
    def detect_emergency_lights(self, image: np.ndarray) -> List[Dict]:
        """
        Detect emergency light fixtures in the blueprint image
        
        Args:
            image: Input blueprint image as numpy array
            
        Returns:
            List of detected light fixtures with bounding boxes
        """
        try:
            # Convert to grayscale if needed
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # Apply Gaussian blur to reduce noise
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)
            
            # Multiple threshold approaches for better detection
            detections = []
            
            # Method 1: Binary threshold for dark shapes
            detections.extend(self._detect_with_binary_threshold(blurred))
            
            # Method 2: Adaptive threshold for varying lighting
            detections.extend(self._detect_with_adaptive_threshold(blurred))
            
            # Method 3: Edge detection approach
            detections.extend(self._detect_with_edge_detection(blurred))
            
            # Remove duplicates and filter results
            filtered_detections = self._remove_duplicates(detections)
            
            logger.info(f"Detected {len(filtered_detections)} emergency light fixtures")
            return filtered_detections
            
        except Exception as e:
            logger.error(f"Error in emergency light detection: {str(e)}")
            return []
    
    def _detect_with_binary_threshold(self, gray: np.ndarray) -> List[Dict]:
        """Detect using binary thresholding for dark/shaded areas"""
        detections = []
        
        # Try multiple threshold values
        for thresh_val in [50, 80, 120]:
            _, binary = cv2.threshold(gray, thresh_val, 255, cv2.THRESH_BINARY_INV)
            contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours:
                detection = self._analyze_contour(contour, method="binary_threshold")
                if detection:
                    detections.append(detection)
        
        return detections
    
    def _detect_with_adaptive_threshold(self, gray: np.ndarray) -> List[Dict]:
        """Detect using adaptive thresholding"""
        detections = []
        
        # Adaptive threshold
        adaptive = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 11, 2
        )
        
        contours, _ = cv2.findContours(adaptive, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            detection = self._analyze_contour(contour, method="adaptive_threshold")
            if detection:
                detections.append(detection)
        
        return detections
    
    def _detect_with_edge_detection(self, gray: np.ndarray) -> List[Dict]:
        """Detect using edge detection and morphological operations"""
        detections = []
        
        # Edge detection
        edges = cv2.Canny(gray, 50, 150)
        
        # Morphological operations to close gaps
        kernel = np.ones((3, 3), np.uint8)
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
        
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            detection = self._analyze_contour(contour, method="edge_detection")
            if detection:
                detections.append(detection)
        
        return detections
    
    def _analyze_contour(self, contour: np.ndarray, method: str) -> Dict | None:
        """
        Analyze a contour to determine if it's an emergency light
        
        Args:
            contour: OpenCV contour
            method: Detection method used
            
        Returns:
            Detection dictionary or None if not valid
        """
        # Calculate area
        area = cv2.contourArea(contour)
        if area < self.min_area or area > self.max_area:
            return None
        
        # Get bounding rectangle
        x, y, w, h = cv2.boundingRect(contour)
        
        # Check aspect ratio (width/height)
        aspect_ratio = w / h if h > 0 else 0
        if not (self.aspect_ratio_range[0] <= aspect_ratio <= self.aspect_ratio_range[1]):
            return None
        
        # Calculate solidity (area/convex_hull_area)
        hull = cv2.convexHull(contour)
        hull_area = cv2.contourArea(hull)
        solidity = area / hull_area if hull_area > 0 else 0
        
        # Emergency lights should be fairly solid shapes
        if solidity < 0.5:
            return None
        
        # Calculate extent (area/bounding_rect_area)
        rect_area = w * h
        extent = area / rect_area if rect_area > 0 else 0
        
        # Calculate confidence score based on shape properties
        confidence = self._calculate_confidence(area, aspect_ratio, solidity, extent)
        
        return {
            'bounding_box': [int(x), int(y), int(x + w), int(y + h)],
            'center': [int(x + w/2), int(y + h/2)],
            'area': float(area),
            'aspect_ratio': float(aspect_ratio),
            'solidity': float(solidity),
            'extent': float(extent),
            'confidence': float(confidence),
            'detection_method': method
        }
    
    def _calculate_confidence(self, area: float, aspect_ratio: float, 
                            solidity: float, extent: float) -> float:
        """Calculate confidence score for detection"""
        confidence = 0.0
        
        # Area score (prefer medium-sized shapes)
        if 100 <= area <= 1000:
            confidence += 0.3
        elif 50 <= area <= 2000:
            confidence += 0.2
        
        # Aspect ratio score (prefer rectangular shapes)
        if 0.8 <= aspect_ratio <= 2.5:
            confidence += 0.3
        elif 0.5 <= aspect_ratio <= 3.0:
            confidence += 0.2
        
        # Solidity score (prefer solid shapes)
        if solidity >= 0.8:
            confidence += 0.2
        elif solidity >= 0.6:
            confidence += 0.1
        
        # Extent score (how much of bounding rect is filled)
        if extent >= 0.7:
            confidence += 0.2
        elif extent >= 0.5:
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    def _remove_duplicates(self, detections: List[Dict]) -> List[Dict]:
        """Remove duplicate detections based on overlap"""
        if not detections:
            return []
        
        # Sort by confidence score (highest first)
        detections.sort(key=lambda x: x['confidence'], reverse=True)
        
        filtered = []
        for detection in detections:
            is_duplicate = False
            
            for existing in filtered:
                if self._calculate_overlap(detection['bounding_box'], existing['bounding_box']) > 0.5:
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                filtered.append(detection)
        
        # Filter by confidence threshold
        return [d for d in filtered if d['confidence'] >= Config.DETECTION_CONFIDENCE_THRESHOLD]
    
    def _calculate_overlap(self, box1: List[int], box2: List[int]) -> float:
        """Calculate overlap ratio between two bounding boxes"""
        x1_1, y1_1, x2_1, y2_1 = box1
        x1_2, y1_2, x2_2, y2_2 = box2
        
        # Calculate intersection
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)
        
        if x2_i <= x1_i or y2_i <= y1_i:
            return 0.0
        
        intersection_area = (x2_i - x1_i) * (y2_i - y1_i)
        
        # Calculate union
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)
        union_area = area1 + area2 - intersection_area
        
        return intersection_area / union_area if union_area > 0 else 0.0
