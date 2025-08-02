from app import db
from datetime import datetime
from sqlalchemy import Text, JSON
import json

class ProcessingJob(db.Model):
    """Model to track PDF processing jobs"""
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(50), default='pending')  # pending, processing, completed, failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    error_message = db.Column(Text)
    
    # Processing results
    total_sheets = db.Column(db.Integer)
    processed_sheets = db.Column(db.Integer, default=0)
    
    def __repr__(self):
        return f'<ProcessingJob {self.filename}>'

class DetectionResult(db.Model):
    """Model to store emergency light detection results"""
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('processing_job.id'), nullable=False)
    sheet_number = db.Column(db.Integer, nullable=False)
    sheet_name = db.Column(db.String(100))
    
    # Detection data
    bounding_boxes = db.Column(JSON)  # List of bounding box coordinates
    symbols = db.Column(JSON)  # Detected symbols near lights
    nearby_text = db.Column(JSON)  # Text found near lights
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    job = db.relationship('ProcessingJob', backref=db.backref('detection_results', lazy=True))
    
    def __repr__(self):
        return f'<DetectionResult Job:{self.job_id} Sheet:{self.sheet_number}>'

class ExtractedContent(db.Model):
    """Model to store extracted tables and notes"""
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('processing_job.id'), nullable=False)
    content_type = db.Column(db.String(50))  # 'table', 'note', 'legend'
    sheet_number = db.Column(db.Integer)
    content_data = db.Column(JSON)
    raw_text = db.Column(Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    job = db.relationship('ProcessingJob', backref=db.backref('extracted_content', lazy=True))
    
    def __repr__(self):
        return f'<ExtractedContent Job:{self.job_id} Type:{self.content_type}>'

class FinalResults(db.Model):
    """Model to store final LLM-processed results"""
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('processing_job.id'), nullable=False, unique=True)
    
    # Final grouped results
    grouped_lights = db.Column(JSON)  # LLM-grouped light fixtures
    summary_stats = db.Column(JSON)  # Count summaries
    confidence_score = db.Column(db.Float)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    job = db.relationship('ProcessingJob', backref=db.backref('final_result', uselist=False))
    
    def __repr__(self):
        return f'<FinalResults Job:{self.job_id}>'
