import cv2
import numpy as np
import logging
from typing import List, Dict, Any
import re
from paddleocr import PaddleOCR
import pandas as pd

logger = logging.getLogger(__name__)

class TableExtractor:
    """
    Extract tables and notes from blueprint PDFs
    Focuses on lighting schedules and general notes sections
    """
    
    def __init__(self):
        self.ocr = PaddleOCR(use_angle_cls=True, lang='en', show_log=False)
        
    def extract_tables(self, image: np.ndarray) -> List[Dict]:
        """
        Extract table data from blueprint image
        
        Args:
            image: Input blueprint image
            
        Returns:
            List of extracted tables as dictionaries
        """
        try:
            # Detect table regions
            table_regions = self._detect_table_regions(image)
            
            extracted_tables = []
            
            for i, region in enumerate(table_regions):
                table_data = self._extract_table_from_region(image, region)
                if table_data:
                    table_data['table_id'] = i + 1
                    table_data['region'] = region
                    extracted_tables.append(table_data)
            
            logger.info(f"Extracted {len(extracted_tables)} tables")
            return extracted_tables
            
        except Exception as e:
            logger.error(f"Error extracting tables: {str(e)}")
            return []
    
    def extract_notes(self, image: np.ndarray) -> List[str]:
        """
        Extract general notes and text from blueprint
        
        Args:
            image: Input blueprint image
            
        Returns:
            List of extracted note text
        """
        try:
            # Run OCR on entire image
            ocr_results = self.ocr.ocr(image, cls=True)
            
            if not ocr_results or not ocr_results[0]:
                return []
            
            notes = []
            
            # Process OCR results to find note-like text
            for line in ocr_results[0]:
                text = line[1][0]
                confidence = line[1][1]
                
                if confidence > 0.7:
                    cleaned_text = self._clean_note_text(text)
                    if self._is_note_text(cleaned_text):
                        notes.append(cleaned_text)
            
            # Combine related notes
            combined_notes = self._combine_related_notes(notes)
            
            logger.info(f"Extracted {len(combined_notes)} notes")
            return combined_notes
            
        except Exception as e:
            logger.error(f"Error extracting notes: {str(e)}")
            return []
    
    def _detect_table_regions(self, image: np.ndarray) -> List[tuple]:
        """Detect regions that likely contain tables"""
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
            
            # Apply morphological operations to detect table structure
            # Horizontal lines
            horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
            horizontal_lines = cv2.morphologyEx(gray, cv2.MORPH_OPEN, horizontal_kernel)
            
            # Vertical lines
            vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40))
            vertical_lines = cv2.morphologyEx(gray, cv2.MORPH_OPEN, vertical_kernel)
            
            # Combine horizontal and vertical lines
            table_structure = cv2.add(horizontal_lines, vertical_lines)
            
            # Find contours of table-like structures
            contours, _ = cv2.findContours(table_structure, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            table_regions = []
            
            for contour in contours:
                area = cv2.contourArea(contour)
                if area > 5000:  # Minimum table size
                    x, y, w, h = cv2.boundingRect(contour)
                    
                    # Check aspect ratio for table-like shapes
                    aspect_ratio = w / h if h > 0 else 0
                    if 1.2 <= aspect_ratio <= 10:  # Tables are usually wider than tall
                        table_regions.append((x, y, x + w, y + h))
            
            return table_regions
            
        except Exception as e:
            logger.error(f"Error detecting table regions: {str(e)}")
            return []
    
    def _extract_table_from_region(self, image: np.ndarray, region: tuple) -> Dict | None:
        """Extract structured data from a table region"""
        try:
            x1, y1, x2, y2 = region
            
            # Crop table region
            table_image = image[y1:y2, x1:x2]
            
            # Run OCR on table region
            ocr_results = self.ocr.ocr(table_image, cls=True)
            
            if not ocr_results or not ocr_results[0]:
                return None
            
            # Process OCR results into table structure
            text_elements = []
            
            for line in ocr_results[0]:
                bbox = line[0]
                text = line[1][0]
                confidence = line[1][1]
                
                if confidence > 0.6:
                    # Calculate position relative to table region
                    bbox_array = np.array(bbox)
                    center_x = int(np.mean(bbox_array[:, 0]))
                    center_y = int(np.mean(bbox_array[:, 1]))
                    
                    text_elements.append({
                        'text': text.strip(),
                        'x': center_x,
                        'y': center_y,
                        'confidence': confidence
                    })
            
            # Organize text into rows and columns
            table_data = self._organize_table_data(text_elements)
            
            # Try to identify table type (lighting schedule, etc.)
            table_type = self._identify_table_type(table_data)
            
            return {
                'type': table_type,
                'data': table_data,
                'raw_text_elements': text_elements
            }
            
        except Exception as e:
            logger.error(f"Error extracting table from region: {str(e)}")
            return None
    
    def _organize_table_data(self, text_elements: List[Dict]) -> List[List[str]]:
        """Organize text elements into table rows and columns"""
        if not text_elements:
            return []
        
        # Sort by Y coordinate (top to bottom)
        sorted_elements = sorted(text_elements, key=lambda x: x['y'])
        
        # Group into rows based on Y coordinate proximity
        rows = []
        current_row = []
        current_y = sorted_elements[0]['y']
        y_threshold = 20  # Pixels tolerance for same row
        
        for element in sorted_elements:
            if abs(element['y'] - current_y) <= y_threshold:
                current_row.append(element)
            else:
                if current_row:
                    # Sort current row by X coordinate (left to right)
                    current_row.sort(key=lambda x: x['x'])
                    rows.append([elem['text'] for elem in current_row])
                current_row = [element]
                current_y = element['y']
        
        # Add last row
        if current_row:
            current_row.sort(key=lambda x: x['x'])
            rows.append([elem['text'] for elem in current_row])
        
        return rows
    
    def _identify_table_type(self, table_data: List[List[str]]) -> str:
        """Identify the type of table based on content"""
        if not table_data:
            return "unknown"
        
        # Look for common lighting schedule headers
        all_text = ' '.join([' '.join(row) for row in table_data]).lower()
        
        lighting_keywords = [
            'symbol', 'fixture', 'type', 'description', 'wattage', 'voltage',
            'lumens', 'lamp', 'mounting', 'emergency', 'lighting', 'schedule'
        ]
        
        keyword_count = sum(1 for keyword in lighting_keywords if keyword in all_text)
        
        if keyword_count >= 3:
            return "lighting_schedule"
        elif 'note' in all_text or 'general' in all_text:
            return "notes"
        elif 'legend' in all_text or 'symbol' in all_text:
            return "legend"
        else:
            return "unknown"
    
    def _clean_note_text(self, text: str) -> str:
        """Clean extracted note text"""
        if not text:
            return ""
        
        # Remove extra whitespace
        cleaned = re.sub(r'\s+', ' ', text.strip())
        
        # Remove common OCR artifacts
        cleaned = re.sub(r'[^\w\s\-\(\)\[\]/\\.,;:]', '', cleaned)
        
        return cleaned
    
    def _is_note_text(self, text: str) -> bool:
        """Determine if text is likely a note or instruction"""
        if not text or len(text) < 10:
            return False
        
        # Common note indicators
        note_indicators = [
            'note:', 'notes:', 'general', 'all', 'emergency', 'lighting',
            'shall', 'must', 'required', 'code', 'install', 'mount',
            'connect', 'power', 'circuit', 'voltage'
        ]
        
        text_lower = text.lower()
        
        # Check for note indicators
        for indicator in note_indicators:
            if indicator in text_lower:
                return True
        
        # Check if text contains complete sentences
        if '.' in text and len(text.split()) > 5:
            return True
        
        return False
    
    def _combine_related_notes(self, notes: List[str]) -> List[str]:
        """Combine related note fragments into complete notes"""
        if not notes:
            return []
        
        combined = []
        current_note = ""
        
        for note in notes:
            # If note starts with a number or bullet, it's likely a new note
            if re.match(r'^\d+\.', note.strip()) or note.strip().startswith('-'):
                if current_note:
                    combined.append(current_note.strip())
                current_note = note
            else:
                # Continue previous note
                if current_note:
                    current_note += " " + note
                else:
                    current_note = note
        
        # Add last note
        if current_note:
            combined.append(current_note.strip())
        
        # Filter out very short notes
        return [note for note in combined if len(note) > 15]
