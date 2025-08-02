import os
import uuid
from flask import render_template, request, redirect, url_for, flash, jsonify, current_app
from werkzeug.utils import secure_filename
from app import app, db
from models import ProcessingJob, DetectionResult, ExtractedContent, FinalResults
from tasks import process_blueprint_pdf
import logging

logger = logging.getLogger(__name__)

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() == 'pdf'

@app.route('/')
def index():
    """Main page for PDF upload"""
    recent_jobs = ProcessingJob.query.order_by(ProcessingJob.created_at.desc()).limit(10).all()
    return render_template('index.html', recent_jobs=recent_jobs)

@app.route('/upload', methods=['POST'])
def upload_blueprint():
    """Handle PDF upload and start processing"""
    try:
        if 'pdf_file' not in request.files:
            flash('No file selected', 'error')
            return redirect(url_for('index'))
        
        file = request.files['pdf_file']
        if file.filename == '':
            flash('No file selected', 'error')
            return redirect(url_for('index'))
        
        if not allowed_file(file.filename):
            flash('Only PDF files are allowed', 'error')
            return redirect(url_for('index'))
        
        # Generate unique filename
        original_filename = secure_filename(file.filename or "unknown.pdf")
        unique_filename = f"{uuid.uuid4()}_{original_filename}"
        file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], unique_filename)
        
        # Save file
        file.save(file_path)
        
        # Create processing job record
        job = ProcessingJob(
            filename=unique_filename,
            original_filename=original_filename,
            status='pending'
        )
        db.session.add(job)
        db.session.commit()
        
        # Start background processing
        process_blueprint_pdf.delay(job.id, file_path)
        
        flash(f'Blueprint "{original_filename}" uploaded successfully. Processing started.', 'success')
        return redirect(url_for('job_status', job_id=job.id))
        
    except Exception as e:
        logger.error(f"Upload error: {str(e)}")
        flash('Error uploading file. Please try again.', 'error')
        return redirect(url_for('index'))

@app.route('/job/<int:job_id>')
def job_status(job_id):
    """Display job processing status"""
    job = ProcessingJob.query.get_or_404(job_id)
    
    context = {
        'job': job,
        'progress_percentage': 0
    }
    
    if job.total_sheets and job.total_sheets > 0:
        context['progress_percentage'] = int((job.processed_sheets / job.total_sheets) * 100)
    
    return render_template('results.html', **context)

@app.route('/api/job/<int:job_id>/status')
def api_job_status(job_id):
    """API endpoint for job status"""
    job = ProcessingJob.query.get_or_404(job_id)
    
    response = {
        'id': job.id,
        'status': job.status,
        'filename': job.original_filename,
        'created_at': job.created_at.isoformat() if job.created_at else None,
        'completed_at': job.completed_at.isoformat() if job.completed_at else None,
        'error_message': job.error_message,
        'total_sheets': job.total_sheets,
        'processed_sheets': job.processed_sheets,
        'progress_percentage': 0
    }
    
    if job.total_sheets and job.total_sheets > 0:
        response['progress_percentage'] = int((job.processed_sheets / job.total_sheets) * 100)
    
    return jsonify(response)

@app.route('/api/job/<int:job_id>/results')
def api_job_results(job_id):
    """API endpoint to get final results"""
    job = ProcessingJob.query.get_or_404(job_id)
    
    if job.status != 'completed':
        return jsonify({'error': 'Job not completed yet'}), 400
    
    final_result = FinalResults.query.filter_by(job_id=job_id).first()
    if not final_result:
        return jsonify({'error': 'No results found'}), 404
    
    # Get detection details for visualization
    detection_results = DetectionResult.query.filter_by(job_id=job_id).all()
    extracted_content = ExtractedContent.query.filter_by(job_id=job_id).all()
    
    response = {
        'pdf_name': job.original_filename,
        'status': 'complete',
        'grouped_lights': final_result.grouped_lights,
        'summary_stats': final_result.summary_stats,
        'confidence_score': final_result.confidence_score,
        'total_sheets_processed': job.total_sheets,
        'detection_details': [
            {
                'sheet_number': dr.sheet_number,
                'sheet_name': dr.sheet_name,
                'bounding_boxes': dr.bounding_boxes,
                'symbols': dr.symbols,
                'nearby_text': dr.nearby_text
            }
            for dr in detection_results
        ],
        'extracted_content': [
            {
                'content_type': ec.content_type,
                'sheet_number': ec.sheet_number,
                'content_data': ec.content_data,
                'raw_text': ec.raw_text
            }
            for ec in extracted_content
        ]
    }
    
    return jsonify(response)

@app.route('/results/<int:job_id>')
def view_results(job_id):
    """Display detailed results page"""
    job = ProcessingJob.query.get_or_404(job_id)
    
    if job.status != 'completed':
        flash('Results not available yet. Job is still processing.', 'warning')
        return redirect(url_for('job_status', job_id=job_id))
    
    final_result = FinalResults.query.filter_by(job_id=job_id).first()
    detection_results = DetectionResult.query.filter_by(job_id=job_id).all()
    extracted_content = ExtractedContent.query.filter_by(job_id=job_id).all()
    
    context = {
        'job': job,
        'final_result': final_result,
        'detection_results': detection_results,
        'extracted_content': extracted_content
    }
    
    return render_template('results.html', **context)

@app.errorhandler(404)
def not_found_error(error):
    return render_template('base.html', error_message="Page not found"), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('base.html', error_message="Internal server error"), 500
