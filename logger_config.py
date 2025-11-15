import logging
from logging.handlers import RotatingFileHandler

# Configure logger
logger = logging.getLogger("AI video:")
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")

# Console handler
stream_handler = logging.StreamHandler()
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

# Rotating file handler
file_handler = RotatingFileHandler('app.log', maxBytes=1000000, backupCount=3)
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

logger.info("Logger initialized.")
