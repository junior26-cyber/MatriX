"""Formatter JSON des événements de sécurité sans données d'identification."""

import json
import logging
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "date_heure": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "niveau": record.levelname,
                "journal": record.name,
                "message": record.getMessage(),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
