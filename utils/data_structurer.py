import logging
from typing import List, Dict, Any
from models import DetectionResult, ExtractedContent

logger = logging.getLogger(__name__)

class DataStructurer:
    """
    Structure and organize data for LLM processing
    """
    
    def __init__(self):
        pass
    
    def structure_for_llm(self, detection_results: List[DetectionResult], 
                         extracted_content: List[ExtractedContent]) -> Dict:
        """
        Structure all processed data for LLM analysis
        
        Args:
            detection_results: List of DetectionResult objects
            extracted_content: List of ExtractedContent objects
            
        Returns:
            Structured data dictionary ready for LLM
        """
        try:
            structured_data = {
                'detections': [],
                'tables': [],
                'notes': [],
                'legends': [],
                'metadata': {}
            }
            
            # Process detection results
            for detection in detection_results:
                detection_data = {
                    'sheet_number': detection.sheet_number,
                    'sheet_name': detection.sheet_name,
                    'bounding_box': detection.bounding_boxes,
                    'symbols': detection.symbols or [],
                    'nearby_text': detection.nearby_text or [],
                    'confidence': self._calculate_detection_confidence(detection)
                }
                structured_data['detections'].append(detection_data)
            
            # Process extracted content
            for content in extracted_content:
                if content.content_type == 'table':
                    structured_data['tables'].append({
                        'sheet_number': content.sheet_number,
                        'type': content.content_data.get('type', 'unknown') if content.content_data else 'unknown',
                        'data': content.content_data.get('data', []) if content.content_data else [],
                        'raw_text': content.raw_text
                    })
                elif content.content_type == 'note':
                    structured_data['notes'].append(content.raw_text)
                elif content.content_type == 'legend':
                    structured_data['legends'].append({
                        'sheet_number': content.sheet_number,
                        'data': content.content_data,
                        'raw_text': content.raw_text
                    })
            
            # Add metadata
            structured_data['metadata'] = {
                'total_detections': len(detection_results),
                'total_sheets': len(set(d.sheet_number for d in detection_results)),
                'tables_found': len([c for c in extracted_content if c.content_type == 'table']),
                'notes_found': len([c for c in extracted_content if c.content_type == 'note']),
                'legends_found': len([c for c in extracted_content if c.content_type == 'legend'])
            }
            
            # Post-process and clean data
            structured_data = self._clean_and_validate(structured_data)
            
            logger.info(f"Structured data for LLM: {structured_data['metadata']}")
            return structured_data
            
        except Exception as e:
            logger.error(f"Error structuring data for LLM: {str(e)}")
            return {
                'detections': [],
                'tables': [],
                'notes': [],
                'legends': [],
                'metadata': {'error': str(e)}
            }
    
    def _calculate_detection_confidence(self, detection: DetectionResult) -> float:
        """Calculate overall confidence for a detection"""
        try:
            confidence_factors = []
            
            # Symbol confidence
            if detection.symbols:
                symbol_confidences = []
                for symbol_group in detection.symbols:
                    if isinstance(symbol_group, list):
                        for symbol in symbol_group:
                            if isinstance(symbol, dict) and 'confidence' in symbol:
                                symbol_confidences.append(symbol['confidence'])
                
                if symbol_confidences:
                    confidence_factors.append(sum(symbol_confidences) / len(symbol_confidences))
            
            # Text confidence
            if detection.nearby_text:
                text_confidences = []
                for text_group in detection.nearby_text:
                    if isinstance(text_group, list):
                        for text in text_group:
                            if isinstance(text, dict) and 'confidence' in text:
                                text_confidences.append(text['confidence'])
                
                if text_confidences:
                    confidence_factors.append(sum(text_confidences) / len(text_confidences))
            
            # Detection quality (from bounding boxes)
            if detection.bounding_boxes:
                # Assume good detection quality if we have bounding boxes
                confidence_factors.append(0.8)
            
            # Overall confidence
            if confidence_factors:
                return sum(confidence_factors) / len(confidence_factors)
            else:
                return 0.5  # Default confidence
                
        except Exception as e:
            logger.error(f"Error calculating detection confidence: {str(e)}")
            return 0.5
    
    def _clean_and_validate(self, structured_data: Dict) -> Dict:
        """Clean and validate structured data"""
        try:
            # Remove empty or invalid detections
            valid_detections = []
            for detection in structured_data.get('detections', []):
                if detection.get('bounding_box') and len(detection['bounding_box']) > 0:
                    valid_detections.append(detection)
            
            structured_data['detections'] = valid_detections
            
            # Clean table data
            valid_tables = []
            for table in structured_data.get('tables', []):
                if table.get('data') and len(table['data']) > 0:
                    # Clean table rows
                    cleaned_rows = []
                    for row in table['data']:
                        if isinstance(row, list) and len(row) > 0:
                            # Remove empty cells and clean text
                            cleaned_row = [str(cell).strip() for cell in row if str(cell).strip()]
                            if cleaned_row:
                                cleaned_rows.append(cleaned_row)
                    
                    if cleaned_rows:
                        table['data'] = cleaned_rows
                        valid_tables.append(table)
            
            structured_data['tables'] = valid_tables
            
            # Clean notes
            cleaned_notes = []
            for note in structured_data.get('notes', []):
                if isinstance(note, str) and len(note.strip()) > 10:
                    cleaned_notes.append(note.strip())
            
            structured_data['notes'] = cleaned_notes
            
            # Update metadata
            structured_data['metadata'].update({
                'valid_detections': len(valid_detections),
                'valid_tables': len(valid_tables),
                'valid_notes': len(cleaned_notes)
            })
            
            return structured_data
            
        except Exception as e:
            logger.error(f"Error cleaning structured data: {str(e)}")
            return structured_data
    
    def group_detections_by_sheet(self, detections: List[Dict]) -> Dict[int, List[Dict]]:
        """Group detections by sheet number"""
        try:
            grouped = {}
            
            for detection in detections:
                sheet_num = detection.get('sheet_number', 0)
                if sheet_num not in grouped:
                    grouped[sheet_num] = []
                grouped[sheet_num].append(detection)
            
            return grouped
            
        except Exception as e:
            logger.error(f"Error grouping detections by sheet: {str(e)}")
            return {}
    
    def extract_symbol_statistics(self, detections: List[Dict]) -> Dict:
        """Extract statistics about detected symbols"""
        try:
            symbol_counts = {}
            total_symbols = 0
            
            for detection in detections:
                symbols = detection.get('symbols', [])
                
                for symbol_group in symbols:
                    if isinstance(symbol_group, list):
                        for symbol in symbol_group:
                            symbol_text = symbol.get('text', 'Unknown') if isinstance(symbol, dict) else str(symbol)
                            symbol_text = symbol_text.strip().upper()
                            
                            if symbol_text:
                                symbol_counts[symbol_text] = symbol_counts.get(symbol_text, 0) + 1
                                total_symbols += 1
            
            return {
                'symbol_counts': symbol_counts,
                'total_symbols': total_symbols,
                'unique_symbols': len(symbol_counts),
                'most_common': max(symbol_counts.items(), key=lambda x: x[1]) if symbol_counts else None
            }
            
        except Exception as e:
            logger.error(f"Error extracting symbol statistics: {str(e)}")
            return {
                'symbol_counts': {},
                'total_symbols': 0,
                'unique_symbols': 0,
                'most_common': None
            }
