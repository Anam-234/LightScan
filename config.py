import os

class Config:
    # Flask settings
    SECRET_KEY = os.environ.get('SESSION_SECRET', 'emergency-lighting-detection-secret-key')
    
    # Database settings
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///emergency_lighting.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # File upload settings
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
    UPLOAD_FOLDER = 'data/inputs'
    OUTPUT_FOLDER = 'data/outputs'
    TEMP_FOLDER = 'data/temp'
    
    # OpenAI settings
    OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', 'default_openai_key')
    
    # Celery settings
    CELERY_BROKER_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    CELERY_RESULT_BACKEND = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    
    # Processing settings
    PDF_DPI = 300  # High resolution for better detection
    DETECTION_CONFIDENCE_THRESHOLD = 0.5
    OCR_PROXIMITY_RADIUS = 100  # pixels
    
    # Emergency light detection parameters
    MIN_CONTOUR_AREA = 50
    MAX_CONTOUR_AREA = 5000
    ASPECT_RATIO_RANGE = (0.5, 3.0)  # width/height ratio range for emergency lights
