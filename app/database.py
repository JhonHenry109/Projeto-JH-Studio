"""Conexão SQLite, esquema versionado e transações."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from flask import current_app, g

SCHEMA_VERSION = 1

MIGRATION_001 = """
CREATE TABLE projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 120),
    folder_path TEXT,
    description TEXT NOT NULL DEFAULT '',
    objectives TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'planejamento'
        CHECK(status IN ('planejamento','pre_producao','producao','pos_producao','concluido','pausado')),
    fps INTEGER CHECK(fps IS NULL OR (fps BETWEEN 1 AND 240)),
    planned_duration_seconds REAL CHECK(planned_duration_seconds IS NULL OR planned_duration_seconds >= 0),
    demo_key TEXT UNIQUE,
    archived_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE sequences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    continuous INTEGER NOT NULL DEFAULT 0 CHECK(continuous IN (0,1)),
    allow_overlaps INTEGER NOT NULL DEFAULT 0 CHECK(allow_overlaps IN (0,1)),
    created_at TEXT NOT NULL,
    UNIQUE(project_id, name)
);

CREATE TABLE scenes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    chapter TEXT NOT NULL DEFAULT '',
    start_seconds REAL NOT NULL,
    end_seconds REAL NOT NULL,
    technique TEXT NOT NULL DEFAULT '',
    narrative_excerpt TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'planejada'
        CHECK(status IN ('planejada','em_producao','em_revisao','concluida','bloqueada')),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(project_id, code)
);
CREATE INDEX idx_scenes_project_status ON scenes(project_id, status);
CREATE INDEX idx_scenes_project_chapter ON scenes(project_id, chapter);

CREATE TABLE files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    rel_path TEXT NOT NULL,
    name TEXT NOT NULL,
    extension TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL
        CHECK(category IN ('video','audio','image','document','subtitle','script','blender','code','other')),
    size_bytes INTEGER NOT NULL DEFAULT 0 CHECK(size_bytes >= 0),
    modified_at TEXT,
    available INTEGER NOT NULL DEFAULT 1 CHECK(available IN (0,1)),
    sha256 TEXT,
    hash_size_bytes INTEGER,
    hash_mtime REAL,
    hash_recorded_at TEXT,
    duration_seconds REAL,
    width INTEGER,
    height INTEGER,
    fps REAL,
    video_codec TEXT,
    audio_codec TEXT,
    has_audio INTEGER CHECK(has_audio IS NULL OR has_audio IN (0,1)),
    media_checked_at TEXT,
    first_seen_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(project_id, rel_path)
);
CREATE INDEX idx_files_project_category ON files(project_id, category);
CREATE INDEX idx_files_project_sha ON files(project_id, sha256);

CREATE TABLE scene_files (
    scene_id INTEGER NOT NULL REFERENCES scenes(id) ON DELETE CASCADE,
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (scene_id, file_id)
);
CREATE INDEX idx_scene_files_file ON scene_files(file_id);

CREATE TABLE script_imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('srt','txt','md')),
    size_bytes INTEGER NOT NULL DEFAULT 0,
    content TEXT NOT NULL,
    blocks_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL
);
CREATE INDEX idx_scripts_project ON script_imports(project_id, created_at);

CREATE TABLE versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    version_date TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    changes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'rascunho'
        CHECK(status IN ('rascunho','em_revisao','aprovada','publicada')),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(project_id, name)
);

CREATE TABLE version_files (
    version_id INTEGER NOT NULL REFERENCES versions(id) ON DELETE CASCADE,
    file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
    rel_path TEXT NOT NULL,
    sha256 TEXT,
    size_bytes INTEGER,
    PRIMARY KEY(version_id, rel_path)
);

CREATE TABLE checkpoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    version_id INTEGER NOT NULL REFERENCES versions(id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    scene_snapshot_json TEXT NOT NULL DEFAULT '[]',
    progress_json TEXT NOT NULL DEFAULT '{}',
    pending_json TEXT NOT NULL DEFAULT '[]',
    last_verification_json TEXT,
    last_verified_at TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(project_id, name)
);
CREATE INDEX idx_checkpoints_project ON checkpoints(project_id, created_at);

CREATE TABLE checkpoint_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    checkpoint_id INTEGER NOT NULL REFERENCES checkpoints(id) ON DELETE CASCADE,
    file_id INTEGER REFERENCES files(id) ON DELETE SET NULL,
    rel_path TEXT NOT NULL,
    sha256 TEXT,
    size_bytes INTEGER,
    created_at TEXT NOT NULL,
    UNIQUE(checkpoint_id, rel_path)
);

CREATE TABLE renders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    scene_id INTEGER REFERENCES scenes(id) ON DELETE SET NULL,
    output_rel_path TEXT NOT NULL DEFAULT '',
    tool TEXT NOT NULL DEFAULT '',
    started_at TEXT,
    finished_at TEXT,
    status TEXT NOT NULL DEFAULT 'planejada'
        CHECK(status IN ('planejada','em_andamento','concluida','falhou','cancelada')),
    reported_duration_seconds REAL CHECK(reported_duration_seconds IS NULL OR reported_duration_seconds >= 0),
    notes TEXT NOT NULL DEFAULT '',
    inspection_status TEXT NOT NULL DEFAULT 'nao_verificado'
        CHECK(inspection_status IN ('nao_verificado','aprovado','divergente','ausente')),
    inspection_json TEXT,
    inspected_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX idx_renders_project ON renders(project_id, status);

CREATE TABLE validations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    ran_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('aprovado','aviso','erro','nao_verificado')),
    summary_json TEXT NOT NULL DEFAULT '{}',
    checks_json TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX idx_validations_project ON validations(project_id, ran_at);

CREATE TABLE validation_issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    validation_id INTEGER NOT NULL REFERENCES validations(id) ON DELETE CASCADE,
    rule_code TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL CHECK(severity IN ('erro','aviso')),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    evidence TEXT NOT NULL DEFAULT '',
    entity_type TEXT NOT NULL DEFAULT '',
    entity_id INTEGER,
    entity_label TEXT NOT NULL DEFAULT '',
    suggested_action TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_issues_validation ON validation_issues(validation_id, severity);

CREATE TABLE activities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    message TEXT NOT NULL,
    metadata_json TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX idx_activities_created ON activities(created_at DESC);
CREATE INDEX idx_activities_project ON activities(project_id, created_at DESC);
"""

MIGRATIONS: list[tuple[int, str]] = [(1, MIGRATION_001)]


def connect(path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(path, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 8000")
    if path != ":memory:":
        connection.execute("PRAGMA journal_mode = WAL")
    return connection


def get_db() -> sqlite3.Connection:
    """Conexão da requisição atual (uma por contexto de aplicação)."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_error=None) -> None:
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db(app=None, path: str | None = None) -> None:
    """Cria o banco e aplica migrações pendentes. Idempotente."""
    if path is None:
        if app is None:
            raise RuntimeError("Informe app ou path para inicializar o banco.")
        path = app.config["DATABASE"]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = connect(path)
    try:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL
            );
            """
        )
        row = connection.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations").fetchone()
        current = int(row["v"])
        for version, sql in MIGRATIONS:
            if version <= current:
                continue
            script = (
                "BEGIN;\n"
                + sql
                + "\nINSERT INTO schema_migrations(version, applied_at) VALUES("
                + str(int(version))
                + ", strftime('%Y-%m-%dT%H:%M:%SZ','now'));\nCOMMIT;"
            )
            try:
                connection.executescript(script)
            except Exception:
                connection.rollback()
                raise
        connection.commit()
    finally:
        connection.close()


def schema_version(path: str) -> int:
    connection = connect(path)
    try:
        row = connection.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations").fetchone()
        return int(row["v"]) if row else 0
    finally:
        connection.close()
