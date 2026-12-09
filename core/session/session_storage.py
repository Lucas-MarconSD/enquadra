import json
import logging
import os
from pathlib import Path
from typing import List, Optional

from core.session.photo_session import PhotoSession

logger = logging.getLogger(__name__)

class SessionStorage:
    """
    Handles saving and loading of recent sessions to a JSON file.
    Does not copy or move photos, only tracks metadata and paths.
    """
    def __init__(self, storage_path: Path):
        self.storage_path = storage_path
        
    def load_sessions(self) -> List[PhotoSession]:
        """Loads all valid sessions from the storage file."""
        if not self.storage_path.exists():
            return []
            
        sessions = []
        try:
            with open(self.storage_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if not isinstance(data, dict):
                logger.warning(f"Invalid sessions format in {self.storage_path}: expected JSON object.")
                return []

            raw_sessions = data.get('sessions', [])
            if not isinstance(raw_sessions, list):
                return []

            for s_dict in raw_sessions:
                if not isinstance(s_dict, dict):
                    continue
                try:
                    session = PhotoSession.from_dict(s_dict)
                except (TypeError, ValueError) as e:
                    logger.warning(f"Skipping invalid session record: {e}")
                    continue
                # Ensure the original directory still exists
                if isinstance(session.root_path, str) and session.root_path and os.path.exists(session.root_path):
                    sessions.append(session)
                else:
                    logger.warning(f"Session directory no longer exists: {session.root_path}")
        except Exception as e:
            logger.error(f"Error loading sessions from {self.storage_path}: {e}")
            
        return sessions
        
    def save_sessions(self, sessions: List[PhotoSession]) -> None:
        """Saves a list of sessions to the storage file."""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        data = {
            'sessions': [s.to_dict() for s in sessions]
        }
        
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            logger.error(f"Error saving sessions to {self.storage_path}: {e}")
