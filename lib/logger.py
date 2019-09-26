import logging
import coloredlogs
import enlighten
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
coloredlogs.DEFAULT_LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
coloredlogs.install(level=logging.INFO, logger=logger)