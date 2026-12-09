import os
import tempfile
import pytest
from pathlib import Path
from datetime import datetime

from core.session.session_manager import SessionManager
from models.image_item import ImageItem

@pytest.fixture
def temp_app_data():
    with tempfile.TemporaryDirectory() as temp_dir:
        yield Path(temp_dir)

def test_session_isolation(temp_app_data):
    """
    1. Abrir pasta A com 10 imagens. Resultado: Sessão A criada.
    2. Abrir pasta B com 20 imagens. Resultado: Sessão B criada.
       Garantir que: Sessão A continua com 10 imagens.
    3. Fechar Sessão A. Resultado: Fotos continuam no disco.
    4. Reabrir aplicativo. Resultado: Sessões recentes aparecem.
    """
    # Create mock folders
    folder_a = temp_app_data / "PastaA"
    folder_b = temp_app_data / "PastaB"
    folder_a.mkdir()
    folder_b.mkdir()
    
    # Touch files to simulate real files (so they aren't deleted)
    for i in range(10):
        (folder_a / f"img_{i}.jpg").touch()
    for i in range(20):
        (folder_b / f"img_{i}.jpg").touch()

    sm1 = SessionManager(temp_app_data)
    
    # --- Step 1: Open Folder A with 10 images ---
    sm1.open_folder(str(folder_a))
    assert sm1.active_session is not None
    assert sm1.active_session.name == "PastaA"
    
    # Add 10 images to Catalog A
    catalog_a = sm1.active_catalog
    items_a = []
    for i in range(10):
        items_a.append(ImageItem(
            name=f"img_{i}.jpg",
            path=str(folder_a / f"img_{i}.jpg"),
            extension=".jpg",
            size=1000,
            created_date=datetime.now()
        ))
    catalog_a.add_images(items_a)
    assert catalog_a.get_image_count() == 10
    
    # Keep reference to check later
    session_a_id = sm1.active_session.session_id
    
    # --- Step 2: Open Folder B with 20 images ---
    sm1.open_folder(str(folder_b))
    assert sm1.active_session.name == "PastaB"
    
    catalog_b = sm1.active_catalog
    items_b = []
    for i in range(20):
        items_b.append(ImageItem(
            name=f"img_{i}.jpg",
            path=str(folder_b / f"img_{i}.jpg"),
            extension=".jpg",
            size=1000,
            created_date=datetime.now()
        ))
    catalog_b.add_images(items_b)
    
    # Guarantee that Catalog B has 20 and Catalog A still has 10
    assert catalog_b.get_image_count() == 20
    
    # Re-open catalog A directly to verify isolation
    from core.catalog.catalog_manager import CatalogManager
    db_path_a = temp_app_data / "sessions" / session_a_id / "catalog.db"
    cat_a_check = CatalogManager(db_path_a)
    assert cat_a_check.get_image_count() == 10
    cat_a_check.close()
    
    # --- Step 3: Close active session (PastaB) ---
    sm1.close_session()
    assert sm1.active_session is None
    
    # Verify files still exist on disk (no files were moved or deleted)
    assert len(list(folder_a.glob("*.jpg"))) == 10
    assert len(list(folder_b.glob("*.jpg"))) == 20
    
    # --- Step 4: Reopen App ---
    # Create a new SessionManager simulating an app restart
    sm2 = SessionManager(temp_app_data)
    recent = sm2.get_recent_sessions()
    
    # Both sessions should appear in recent list
    assert len(recent) == 2
    names = [s.name for s in recent]
    assert "PastaA" in names
    assert "PastaB" in names
