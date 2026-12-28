import os
from dotenv import load_dotenv

# Load .env file if available
env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env')
if os.path.exists(env_path):
    load_dotenv(env_path)

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'smart-sahayta-default-secret-key-2026')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///smart_sahayta.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Confidence thresholds
    CONFIDENCE_THRESHOLD_HIGH = float(os.getenv('CONFIDENCE_THRESHOLD_HIGH', '0.60'))
    CONFIDENCE_THRESHOLD_LOW = float(os.getenv('CONFIDENCE_THRESHOLD_LOW', '0.35'))
    
    # Optional AI Key
    OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')

    # Rate limiting
    RATE_LIMIT_PER_MINUTE = 20
