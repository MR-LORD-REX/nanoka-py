"""Library logging stays silent until the application configures logging."""

import logging

logger = logging.getLogger("nanoka")
logger.addHandler(logging.NullHandler())
