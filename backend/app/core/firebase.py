"""Firebase Admin initialization (ADC on Cloud Run)."""

from __future__ import annotations

import logging

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_app = None
_firestore = None


def init_firebase() -> None:
    global _app, _firestore
    if _app is not None:
        return

    settings = get_settings()
    try:
        import firebase_admin
        from firebase_admin import credentials, firestore

        if not firebase_admin._apps:
            opts = {}
            if settings.gcp_project_id:
                opts["projectId"] = settings.gcp_project_id
            cred = credentials.ApplicationDefault()
            _app = firebase_admin.initialize_app(cred, opts or None)
        else:
            _app = firebase_admin.get_app()
        _firestore = firestore.client()
        logger.info("Firebase Admin initialized")
    except Exception as exc:  # noqa: BLE001 — Phase 0 soft-fail for local boot
        logger.warning("Firebase Admin not available yet: %s", exc)
        _app = None
        _firestore = None


def get_db():
    if _firestore is None:
        init_firebase()
    return _firestore
