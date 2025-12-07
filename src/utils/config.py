"""
Configuration and utilities module.
"""
import os
import yaml
import logging
from pathlib import Path
from dotenv import load_dotenv
from typing import Dict, Any

# Load environment variables
load_dotenv()

# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent.parent
CONFIG_PATH = PROJECT_ROOT / "config.yaml"


def load_config() -> Dict[str, Any]:
    """Load configuration from YAML file."""
    with open(CONFIG_PATH, 'r') as f:
        config = yaml.safe_load(f)
    return config


def get_env(key: str, default: str = None) -> str:
    """Get environment variable."""
    return os.getenv(key, default)


# Load configuration
CONFIG = load_config()

# API Keys
OPENAI_API_KEY = get_env("OPENAI_API_KEY")

# Neo4j Configuration
NEO4J_URI = get_env("NEO4J_URI", CONFIG['neo4j']['uri'])
NEO4J_USERNAME = get_env("NEO4J_USERNAME", CONFIG['neo4j']['username'])
NEO4J_PASSWORD = get_env("NEO4J_PASSWORD", "")

# Paths
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
PATIENTS_DIR = DATA_DIR / "patients"
EVALUATION_DIR = DATA_DIR / "evaluation"
LOGS_DIR = PROJECT_ROOT / "logs"
VISUALIZATIONS_DIR = PROJECT_ROOT / "visualizations"

# Create directories if they don't exist
for directory in [RAW_DATA_DIR, PROCESSED_DATA_DIR, PATIENTS_DIR, 
                  EVALUATION_DIR, LOGS_DIR, VISUALIZATIONS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# LLM Configuration
LLM_MODEL = get_env("LLM_MODEL", CONFIG['llm']['model'])
LLM_TEMPERATURE = float(get_env("LLM_TEMPERATURE", str(CONFIG['llm']['temperature'])))
EMBEDDING_MODEL = get_env("EMBEDDING_MODEL", CONFIG['llm']['embedding_model'])

# Data Configuration
MAX_TRIALS = int(get_env("MAX_TRIALS", str(CONFIG['data']['max_trials'])))
DISEASE_AREAS = CONFIG['data']['disease_areas']


def setup_logger(name: str, level: str = None) -> logging.Logger:
    """Set up logger with file and console handlers."""
    if level is None:
        level = get_env("LOG_LEVEL", CONFIG['logging']['level'])
    
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level))
    
    # Avoid duplicate handlers
    if logger.handlers:
        return logger
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, level))
    
    # File handler
    log_file = LOGS_DIR / "clinical_trial_matcher.log"
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(logging.DEBUG)
    
    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(formatter)
    file_handler.setFormatter(formatter)
    
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger
