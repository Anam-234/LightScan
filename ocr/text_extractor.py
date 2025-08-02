import cv2
import numpy as np
import logging
from typing import List, Dict, Tuple
import re
from paddleocr import PaddleOCR
from config import Config

logger = logging.getLogger(__name__)

class TextExtractor:
    """
    OCR-based text extraction for symbols and descriptions near emergency lights
    """
    
    def __init__(self):
        # Initialize PaddleOCR with English language
        self.ocr = PaddleOCR(use_angle_cls=True, lang='en', show_log=False)
        self.proximity_radius = Config.OCR_PROXIMITY_RADIUS
        
    def extract_nearby_text(self, image: np.ndarray, detections: List[Dict]) -> Dict:
        """
        Extract text and symbols near detected emergency lights
        
        Args:
            image: Input blueprint image
            detections: List of detected emergency light fixtures
            
        Returns:
            Dictionary containing symbols and text for each detection
        """
        try:
            if not detections:
                return {'symbols': [], 'text': []}
            
            # Run OCR on the entire image
            ocr_results = self.ocr.ocr(image, cls=True)
            
            if not ocr_results or not ocr_results[0]:
                logger.warning("No text detected by OCR")
                return {'symbols': [], 'text': []}
            
            # Process OCR results
            text_elements = self._process_ocr_results(ocr_results[0])
            
            # Extract text near each detection
            symbols = []
            nearby_text = []
            
            for i, detection in enumerate(detections):
                center = detection['center']
                
                nearby_elements = self._find_nearby_text(center, text_elements)
                
                # Classify text as symbols or descriptions
                detection_symbols = []
                detection_text = []
                
                for element in nearby_elements:
                    if self._is_symbol(element['text']):
                        detection_symbols.append({
                            'text': element['text'],
                            'confidence': element['confidence'],
                            'position': element['bbox'],
                            'distance': element['distance']
                        })
                    else:
                        detection_text.append({
                            'text': element['text'],
                            'confidence': element['confidence'],
                            'position': element['bbox'],
                            'distance': element['distance']
                        })
                
                symbols.append(detection_symbols)
                nearby_text.append(detection_text)
            
            logger.info(f"Extracted text near {len(detections)} detections")
            return {'symbols': symbols, 'text': nearby_text}
            
        except Exception as e:
            logger.error(f"Error in text extraction: {str(e)}")
            return {'symbols': [], 'text': []}
    
    def _process_ocr_results(self, ocr_results: List) -> List[Dict]:
        """Process raw OCR results into structured format"""
        text_elements = []
        
        for line in ocr_results:
            bbox = line[0]
            text_info = line[1]
            text = text_info[0]
            confidence = text_info[1]
            
            # Calculate center of text bounding box
            bbox_array = np.array(bbox)
            center_x = int(np.mean(bbox_array[:, 0]))
            center_y = int(np.mean(bbox_array[:, 1]))
            
            # Clean and normalize text
            cleaned_text = self._clean_text(text)
            
            if cleaned_text and confidence > 0.5:  # Filter low confidence text
                text_elements.append({
                    'text': cleaned_text,
                    'confidence': confidence,
                    'center': [center_x, center_y],
                    'bbox': bbox,
                    'original_text': text
                })
        
        return text_elements
    
    def _find_nearby_text(self, detection_center: List[int], 
                         text_elements: List[Dict]) -> List[Dict]:
        """Find text elements within proximity radius of detection"""
        nearby = []
        det_x, det_y = detection_center
        
        for element in text_elements:
            text_x, text_y = element['center']
            
            # Calculate Euclidean distance
            distance = np.sqrt((det_x - text_x)**2 + (det_y - text_y)**2)
            
            if distance <= self.proximity_radius:
                element_copy = element.copy()
                element_copy['distance'] = distance
                nearby.append(element_copy)
        
        # Sort by distance (closest first)
        nearby.sort(key=lambda x: x['distance'])
        
        return nearby
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize extracted text"""
        if not text:
            return ""
        
        # Remove extra whitespace
        cleaned = re.sub(r'\s+', ' ', text.strip())
        
        # Remove special characters that might be OCR artifacts
        cleaned = re.sub(r'[^\w\s\-\(\)\[\]/\\]', '', cleaned)
        
        return cleaned
    
    def _is_symbol(self, text: str) -> bool:
        """
        Determine if text is likely a symbol (like A1, A1E, W) or descriptive text
        """
        if not text:
            return False
        
        text = text.upper().strip()
        
        # Common emergency lighting symbols patterns
        symbol_patterns = [
            r'^[A-Z]\d+[A-Z]*$',  # A1, A1E, B2, etc.
            r'^[A-Z]+$',           # W, EM, EXIT, etc. (short uppercase)
            r'^[A-Z]\d*-\d*$',     # A1-1, B-2, etc.
            r'^\d+[A-Z]+$',        # 1A, 2W, etc.
        ]
        
        # Check if text matches symbol patterns
        for pattern in symbol_patterns:
            if re.match(pattern, text):
                return True
        
        # Common emergency lighting symbols
        known_symbols = {
            'A1', 'A1E', 'A2', 'A3', 'W', 'EM', 'EXIT', 'EMERGENCY',
            'E1', 'E2', 'E3', 'L1', 'L2', 'L3', 'LED', 'COMBO'
        }
        
        if text in known_symbols:
            return True
        
        # If text is short and alphanumeric, likely a symbol
        if len(text) <= 4 and re.match(r'^[A-Z0-9]+$', text):
            return True
        
        return False
    
    def extract_text_from_region(self, image: np.ndarray, region: Tuple[int, int, int, int]) -> List[str]:
        """
        Extract text from a specific region of the image
        
        Args:
            image: Input image
            region: (x1, y1, x2, y2) coordinates of region
            
        Returns:
            List of extracted text strings
        """
        try:
            x1, y1, x2, y2 = region
            
            # Crop the region
            cropped = image[y1:y2, x1:x2]
            
            if cropped.size == 0:
                return []
            
            # Run OCR on the cropped region
            ocr_results = self.ocr.ocr(cropped, cls=True)
            
            if not ocr_results or not ocr_results[0]:
                return []
            
            # Extract text with confidence filtering
            texts = []
            for line in ocr_results[0]:
                text_info = line[1]
                text = text_info[0]
                confidence = text_info[1]
                
                if confidence > 0.6:  # Higher threshold for region extraction
                    cleaned_text = self._clean_text(text)
                    if cleaned_text:
                        texts.append(cleaned_text)
            
            return texts
            
        except Exception as e:
            logger.error(f"Error extracting text from region: {str(e)}")
            return []
