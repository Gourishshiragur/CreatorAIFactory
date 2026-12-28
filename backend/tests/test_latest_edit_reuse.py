from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import get_db
from app.database.models import Base, User, Workspace
from app.main import app
from app.services.scheduler import enqueue_job


def _isolated_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False)


def test_create_project_reuses_same_id_and_applies_latest_edits():
    engine, TestingSession = _isolated_session()
    db = TestingSession()
    u = User(email="owner@test.local", display_name="Owner", is_owner=True)
    db.add(u)
    db.flush()
    ws = Workspace(user_id=u.id, name="WS", default_language="hi")
    db.add(ws)
    db.commit()
    db.close()

    def override_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    try:
        client = TestClient(app)
        # 1. First create
        r1 = client.post("/api/projects", json={
            "title": "Platform 0 Latest Edit Test",
            "topic": "Old short horror prompt",
            "screenplay_text": "पुराना संवाद",
            "category": "horror",
            "language": "hi",
            "duration_target_sec": 120,
            "auto_produce": True,
        })
        assert r1.status_code == 200
        d1 = r1.json()
        pid = d1["project"]["id"]
        jid = d1["job"]["id"]

        # 2. Pure double-click with identical inputs -> no revision bump
        r2 = client.post("/api/projects", json={
            "title": "Platform 0 Latest Edit Test",
            "topic": "Old short horror prompt",
            "screenplay_text": "पुराना संवाद",
            "category": "horror",
            "language": "hi",
            "duration_target_sec": 120,
            "auto_produce": True,
        })
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["project"]["id"] == pid
        assert d2["job"]["id"] == jid
        assert d2["reused_existing"] is True
        assert d2["updated_with_latest_prompt"] is False

        # 3. Same title, EDITED prompt + screenplay + duration -> SAME IDs, UPDATED payload!
        r3 = client.post("/api/projects", json={
            "title": "Platform 0 Latest Edit Test",
            "topic": "NEW detailed scary horror prompt with train 000",
            "screenplay_text": "नया डरावना संवाद — दरवाज़ा बंद मत होने देना।",
            "category": "horror",
            "language": "hi",
            "duration_target_sec": 240,
            "auto_produce": True,
        })
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["project"]["id"] == pid
        assert d3["job"]["id"] == jid
        assert d3["reused_existing"] is True
        assert d3["updated_with_latest_prompt"] is True
        assert d3["edit_revision"] == 2
        assert "NEW detailed scary" in d3["project"]["topic"]
        assert "नया डरावना संवाद" in d3["project"]["screenplay_text"]
        assert d3["project"]["duration_target_sec"] == 240
        assert d3["job"]["payload"]["topic"] == "NEW detailed scary horror prompt with train 000"
        assert d3["job"]["payload"]["_edit_revision"] == 2
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_enqueue_job_updates_existing_active_payload():
    engine, TestingSession = _isolated_session()
    db = TestingSession()
    u = User(email="owner@test.local", display_name="Owner", is_owner=True)
    db.add(u)
    db.flush()
    ws = Workspace(user_id=u.id, name="WS", default_language="hi")
    db.add(ws)
    db.commit()

    j1 = enqueue_job(db, ws.id, "full_production", {"title": "Horror Ep 2", "topic": "v1 prompt"}, project_id="p-1")
    j2 = enqueue_job(db, ws.id, "full_production", {"title": "Horror Ep 2", "topic": "v2 edited prompt"}, project_id="p-1")
    assert j1.id == j2.id
    assert j2.payload["topic"] == "v2 edited prompt"
    assert j2.payload["_edit_revision"] == 2
    db.close()
    engine.dispose()
