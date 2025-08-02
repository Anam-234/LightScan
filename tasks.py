import os
import logging
from datetime import datetime
from celery import current_task
from celery_app import celery
from app import db
from models import ProcessingJob, DetectionResult, ExtractedContent, FinalResults
from utils.pdf_processor import PDFProcessor
from detection.emergency_light_detector import EmergencyLightDetector
from ocr.text_extractor import TextExtractor
from extraction.table_extractor import TableExtractor
from llm.grouping_service import GroupingService
from utils.data_structurer import DataStructurer

logger = logging.getLogger(__name__)

@celery.task(bind=True)
def process_blueprint_pdf(self, job_id, file_path):
    """
    Main task to process a blueprint PDF through the complete pipeline
    """
    job = ProcessingJob.query.get(job_id)
    if not job:
        logger.error(f"Job {job_id} not found")
        return
    
    try:
        # Update job status
        job.status = 'processing'
        db.session.commit()
        
        logger.info(f"Starting processing for job {job_id}: {job.original_filename}")
        
        # Phase 1: Convert PDF to images
        pdf_processor = PDFProcessor()
        images = pdf_processor.convert_pdf_to_images(file_path)
        
        job.total_sheets = len(images)
        job.processed_sheets = 0
        db.session.commit()
        
        logger.info(f"Converted PDF to {len(images)} sheet images")
        
        # Initialize processors
        light_detector = EmergencyLightDetector()
        text_extractor = TextExtractor()
        table_extractor = TableExtractor()
        data_structurer = DataStructurer()
        
        all_detections = []
        all_extracted_content = []
        
        # Process each sheet
        for sheet_idx, (image, sheet_info) in enumerate(images):
            try:
                logger.info(f"Processing sheet {sheet_idx + 1}/{len(images)}")
                
                # Phase 2: Detect emergency lights
                detected_lights = light_detector.detect_emergency_lights(image)
                logger.info(f"Detected {len(detected_lights)} emergency lights on sheet {sheet_idx + 1}")
                
                # Phase 3: Extract symbols and nearby text
                symbols_and_text = text_extractor.extract_nearby_text(
                    image, detected_lights
                )
                
                # Store detection results
                detection_result = DetectionResult(
                    job_id=job_id,
                    sheet_number=sheet_idx + 1,
                    sheet_name=sheet_info.get('name', f'Sheet_{sheet_idx + 1}'),
                    bounding_boxes=detected_lights,
                    symbols=symbols_and_text.get('symbols', []),
                    nearby_text=symbols_and_text.get('text', [])
                )
                db.session.add(detection_result)
                all_detections.append(detection_result)
                
                # Phase 4: Extract tables and notes
                extracted_tables = table_extractor.extract_tables(image)
                extracted_notes = table_extractor.extract_notes(image)
                
                # Store extracted content
                for table in extracted_tables:
                    content = ExtractedContent(
                        job_id=job_id,
                        content_type='table',
                        sheet_number=sheet_idx + 1,
                        content_data=table,
                        raw_text=str(table)
                    )
                    db.session.add(content)
                    all_extracted_content.append(content)
                
                for note in extracted_notes:
                    content = ExtractedContent(
                        job_id=job_id,
                        content_type='note',
                        sheet_number=sheet_idx + 1,
                        content_data={'text': note},
                        raw_text=note
                    )
                    db.session.add(content)
                    all_extracted_content.append(content)
                
                # Update progress
                job.processed_sheets += 1
                db.session.commit()
                
                # Update task progress
                self.update_state(
                    state='PROGRESS',
                    meta={
                        'current': sheet_idx + 1,
                        'total': len(images),
                        'status': f'Processed sheet {sheet_idx + 1}/{len(images)}'
                    }
                )
                
            except Exception as e:
                logger.error(f"Error processing sheet {sheet_idx + 1}: {str(e)}")
                continue
        
        # Phase 5: Structure data for LLM
        structured_data = data_structurer.structure_for_llm(
            all_detections, all_extracted_content
        )
        
        # Phase 6: Use LLM to group and classify
        grouping_service = GroupingService()
        final_results = grouping_service.group_emergency_lights(structured_data)
        
        # Store final results
        final_result = FinalResults(
            job_id=job_id,
            grouped_lights=final_results.get('grouped_lights', {}),
            summary_stats=final_results.get('summary_stats', {}),
            confidence_score=final_results.get('confidence_score', 0.0)
        )
        db.session.add(final_result)
        
        # Mark job as completed
        job.status = 'completed'
        job.completed_at = datetime.utcnow()
        db.session.commit()
        
        logger.info(f"Successfully completed processing for job {job_id}")
        
        # Clean up temporary files
        try:
            os.remove(file_path)
        except:
            pass
        
        return {
            'status': 'completed',
            'total_sheets': len(images),
            'total_lights_detected': sum(len(d.bounding_boxes or []) for d in all_detections),
            'final_results': final_results
        }
        
    except Exception as e:
        logger.error(f"Error processing job {job_id}: {str(e)}")
        
        # Mark job as failed
        job.status = 'failed'
        job.error_message = str(e)
        job.completed_at = datetime.utcnow()
        db.session.commit()
        
        raise e
