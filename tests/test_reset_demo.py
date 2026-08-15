from app.reset_demo import reset_demo
from app import crm_service


def test_reset_demo_creates_backup_and_restores_seed_data():
    crm_service.add_note(1, __import__("app.schemas",fromlist=["NoteCreate"]).NoteCreate(text="temporary reset record"))
    backup=reset_demo()
    assert backup and backup.exists()
    assert not any(note["text"]=="temporary reset record" for note in crm_service.get_context(1)["notes"])
