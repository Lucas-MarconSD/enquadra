import logging
import os
import time
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QObject, Signal

from core.session.photo_session import PhotoSession
from core.session.session_storage import SessionStorage
from core.catalog.catalog_manager import CatalogManager

logger = logging.getLogger(__name__)

class SessionManager(QObject):
    """
    Manages active and recent Project Sessions.
    Emits signals when the active session changes so the UI can reload.
    """
    active_session_changed = Signal(PhotoSession, CatalogManager)
    recent_sessions_changed = Signal(list)
    
    def __init__(self, app_data_path: Path):
        super().__init__()
        self.app_data_path = app_data_path
        self.sessions_dir = self.app_data_path / "sessions"
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        
        self.storage = SessionStorage(self.app_data_path / "sessions.json")
        self.recent_sessions: List[PhotoSession] = self.storage.load_sessions()
        
        self.active_session: Optional[PhotoSession] = None
        self.active_catalog: Optional[CatalogManager] = None
        
    def get_recent_sessions(self) -> List[PhotoSession]:
        return self.recent_sessions
        
    def _save_state(self):
        self.storage.save_sessions(self.recent_sessions)
        self.recent_sessions_changed.emit(self.recent_sessions)
        
    def _get_or_create_session_for_folder(self, folder_path: str) -> PhotoSession:
        folder_path = os.path.normpath(folder_path)
        
        # Check if we already have it in recent
        for session in self.recent_sessions:
            if os.path.normpath(session.root_path) == folder_path:
                session.last_accessed = time.time()
                return session
                
        # Create new
        folder_name = os.path.basename(folder_path)
        if not folder_name:
            folder_name = folder_path # fallback for drive roots
            
        new_session = PhotoSession(
            name=folder_name,
            root_path=folder_path,
            created_at=time.time(),
            last_accessed=time.time()
        )
        self.recent_sessions.insert(0, new_session)
        # Keep top 20
        if len(self.recent_sessions) > 20:
            self.recent_sessions = self.recent_sessions[:20]
            
        return new_session

    def open_folder(self, folder_path: str):
        """
        Opens a folder, which creates or loads a session, initializes its catalog,
        and sets it as the active session.
        """
        if not os.path.exists(folder_path):
            logger.error(f"Cannot open folder {folder_path} as it does not exist.")
            return
            
        # 1. Close current session safely
        self.close_session()
        
        # 2. Get or create session
        session = self._get_or_create_session_for_folder(folder_path)
        
        # 3. Initialize CatalogManager for this session
        session_db_path = self.sessions_dir / session.session_id / "catalog.db"
        session_db_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            catalog = CatalogManager(database_path=session_db_path)
            self.active_session = session
            self.active_catalog = catalog
            
            logger.info(f"Opened session {session.name} ({session.session_id})")
            self._save_state()
            
            # Emit signal for UI to reload with the new catalog
            self.active_session_changed.emit(self.active_session, self.active_catalog)
            
        except Exception as e:
            logger.error(f"Failed to open session for {folder_path}: {e}")
            
    def close_session(self):
        """Closes the active session and its catalog."""
        if self.active_catalog:
            self.active_catalog.close()
            self.active_catalog = None
            
        if self.active_session:
            logger.info(f"Closed session {self.active_session.name}")
            self.active_session = None
            
        self.active_session_changed.emit(None, None)
        
    def remove_session(self, identifier: str):
        """
        Removes a session from history (but doesn't delete the folder).
        ``identifier`` pode ser o ``session_id`` ou o ``root_path`` da sessão.
        """
        norm_identifier = os.path.normcase(os.path.normpath(identifier))
        session_to_remove = next(
            (
                s for s in self.recent_sessions
                if s.session_id == identifier
                or os.path.normcase(os.path.normpath(s.root_path)) == norm_identifier
            ),
            None,
        )
        
        if session_to_remove:
            if self.active_session and self.active_session.session_id == session_to_remove.session_id:
                self.close_session()
                
            self.recent_sessions.remove(session_to_remove)
            self._save_state()
            logger.info(f"Removed session {session_to_remove.name} from history.")
            
            # Optionally delete the session's sqlite database to free space
            # but for safety, we might keep it or clean it up explicitly.
