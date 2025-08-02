import json
import os
import logging
from typing import Dict, List, Any
from openai import OpenAI

logger = logging.getLogger(__name__)

class GroupingService:
    """
    LLM-powered service to group and classify emergency lighting fixtures
    """
    
    def __init__(self):
        api_key = os.environ.get('OPENAI_API_KEY', 'default_openai_key')
        self.client = OpenAI(api_key=api_key)
        # the newest OpenAI model is "gpt-4o" which was released May 13, 2024.
        # do not change this unless explicitly requested by the user
        self.model = "gpt-4o"
        
    def group_emergency_lights(self, structured_data: Dict) -> Dict:
        """
        Use LLM to group and classify detected emergency lights
        
        Args:
            structured_data: Structured detection and extraction data
            
        Returns:
            Grouped and classified results
        """
        try:
            # Prepare prompt with structured data
            prompt = self._create_grouping_prompt(structured_data)
            
            logger.info("Sending data to LLM for grouping and classification")
            
            # Call OpenAI API
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert electrical engineer specializing in emergency lighting systems. "
                        "Analyze the provided detection data and group emergency lights by type, symbol, and description. "
                        "Provide accurate counts and descriptions based on the extracted information. "
                        "Respond with valid JSON only."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                response_format={"type": "json_object"},
                temperature=0.1  # Low temperature for consistent results
            )
            
            # Parse response
            result_text = response.choices[0].message.content
            if result_text:
                result = json.loads(result_text)
            else:
                raise ValueError("Empty response from LLM")
            
            # Add confidence score based on data quality
            confidence_score = self._calculate_confidence_score(structured_data, result)
            result['confidence_score'] = confidence_score
            
            logger.info(f"LLM grouping completed with confidence: {confidence_score:.2f}")
            return result
            
        except Exception as e:
            logger.error(f"Error in LLM grouping: {str(e)}")
            # Return fallback results
            return self._create_fallback_results(structured_data)
    
    def _create_grouping_prompt(self, structured_data: Dict) -> str:
        """Create a comprehensive prompt for the LLM"""
        
        prompt = """
Please analyze the following emergency lighting detection data and provide a comprehensive grouping and classification.

DETECTION DATA:
"""
        
        # Add detection results
        if 'detections' in structured_data:
            prompt += f"\nDETECTED EMERGENCY LIGHTS ({len(structured_data['detections'])} total):\n"
            
            for i, detection in enumerate(structured_data['detections']):
                prompt += f"\nLight {i+1}:\n"
                prompt += f"  - Sheet: {detection.get('sheet_name', 'Unknown')}\n"
                prompt += f"  - Bounding Box: {detection.get('bounding_box', [])}\n"
                prompt += f"  - Nearby Symbols: {detection.get('symbols', [])}\n"
                prompt += f"  - Nearby Text: {detection.get('nearby_text', [])}\n"
                prompt += f"  - Confidence: {detection.get('confidence', 0):.2f}\n"
        
        # Add extracted tables
        if 'tables' in structured_data:
            prompt += f"\nEXTRACTED TABLES:\n"
            
            for table in structured_data['tables']:
                if table.get('type') == 'lighting_schedule':
                    prompt += f"\nLighting Schedule:\n"
                    for row in table.get('data', []):
                        prompt += f"  - {' | '.join(row)}\n"
        
        # Add notes
        if 'notes' in structured_data:
            prompt += f"\nGENERAL NOTES:\n"
            for note in structured_data['notes']:
                prompt += f"  - {note}\n"
        
        # Add specific instructions
        prompt += """

TASK:
1. Group the detected emergency lights by their symbols/types (e.g., A1, A1E, W, etc.)
2. For each group, provide:
   - Symbol/Type identifier
   - Count of fixtures
   - Description based on the lighting schedule or nearby text
   - Mounting information if available
   - Electrical specifications if available

3. Provide summary statistics

4. Return your analysis in this exact JSON format:
{
    "grouped_lights": {
        "A1": {
            "count": number,
            "description": "detailed description",
            "mounting": "mounting type",
            "specifications": {
                "voltage": "voltage if known",
                "wattage": "wattage if known",
                "lumens": "lumens if known"
            },
            "detected_on_sheets": ["sheet names"],
            "confidence": confidence_score_0_to_1
        }
        // ... more groups
    },
    "summary_stats": {
        "total_lights_detected": number,
        "total_unique_types": number,
        "sheets_processed": number,
        "most_common_type": "symbol",
        "breakdown_by_sheet": {
            "sheet_name": {"type": count, ...}
        }
    },
    "analysis_notes": [
        "Important observations about the emergency lighting layout",
        "Compliance or code-related notes if mentioned",
        "Any anomalies or concerns"
    ]
}

Be thorough and accurate. If information is uncertain, indicate it in the confidence scores.
"""
        
        return prompt
    
    def _calculate_confidence_score(self, structured_data: Dict, result: Dict) -> float:
        """Calculate overall confidence score for the analysis"""
        try:
            confidence_factors = []
            
            # Detection quality
            detections = structured_data.get('detections', [])
            if detections:
                avg_detection_confidence = sum(d.get('confidence', 0) for d in detections) / len(detections)
                confidence_factors.append(avg_detection_confidence)
            
            # Symbol matching quality
            symbols_found = 0
            total_detections = len(detections)
            
            for detection in detections:
                if detection.get('symbols'):
                    symbols_found += 1
            
            if total_detections > 0:
                symbol_match_rate = symbols_found / total_detections
                confidence_factors.append(symbol_match_rate)
            
            # Table data availability
            tables = structured_data.get('tables', [])
            lighting_schedules = [t for t in tables if t.get('type') == 'lighting_schedule']
            
            if lighting_schedules:
                confidence_factors.append(0.8)  # High confidence if we have schedule data
            else:
                confidence_factors.append(0.4)  # Lower confidence without schedule
            
            # Overall confidence
            if confidence_factors:
                return sum(confidence_factors) / len(confidence_factors)
            else:
                return 0.5
                
        except Exception as e:
            logger.error(f"Error calculating confidence score: {str(e)}")
            return 0.5
    
    def _create_fallback_results(self, structured_data: Dict) -> Dict:
        """Create fallback results if LLM fails"""
        try:
            detections = structured_data.get('detections', [])
            
            # Simple symbol-based grouping
            groups = {}
            
            for detection in detections:
                symbols = detection.get('symbols', [])
                
                if symbols:
                    # Use first symbol as group key
                    symbol = symbols[0].get('text', 'Unknown') if isinstance(symbols[0], dict) else str(symbols[0])
                else:
                    symbol = 'Unknown'
                
                if symbol not in groups:
                    groups[symbol] = {
                        'count': 0,
                        'description': 'Emergency lighting fixture',
                        'mounting': 'Unknown',
                        'specifications': {},
                        'detected_on_sheets': [],
                        'confidence': 0.5
                    }
                
                groups[symbol]['count'] += 1
                
                sheet_name = detection.get('sheet_name', 'Unknown')
                if sheet_name not in groups[symbol]['detected_on_sheets']:
                    groups[symbol]['detected_on_sheets'].append(sheet_name)
            
            return {
                'grouped_lights': groups,
                'summary_stats': {
                    'total_lights_detected': len(detections),
                    'total_unique_types': len(groups),
                    'sheets_processed': len(set(d.get('sheet_name', 'Unknown') for d in detections)),
                    'most_common_type': max(groups.keys(), key=lambda k: groups[k]['count']) if groups else 'None'
                },
                'analysis_notes': [
                    'Fallback analysis used due to LLM processing error',
                    'Results may be less accurate than full analysis'
                ],
                'confidence_score': 0.3
            }
            
        except Exception as e:
            logger.error(f"Error creating fallback results: {str(e)}")
            return {
                'grouped_lights': {},
                'summary_stats': {
                    'total_lights_detected': 0,
                    'total_unique_types': 0,
                    'sheets_processed': 0
                },
                'analysis_notes': ['Error in analysis'],
                'confidence_score': 0.0
            }
