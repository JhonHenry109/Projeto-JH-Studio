"""Fábrica da aplicação JH Studio."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from .database import close_db, init_db
from .errors import AppError

APP_VERSION = "1.3.0"
APP_IDENTIFIER = "jh-studio"


def _load_or_create_secret(instance_path: str) -> str:
    key_path = Path(instance_path) / "secret_key"
    if key_path.exists():
        value = key_path.read_text(encoding="utf-8").strip()
        if value:
            return value
    value = secrets.token_hex(32)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_text(value, encoding="utf-8")
    return value


def create_app(test_config: dict | None = None) -> Flask:
    base_dir = Path(__file__).resolve().parent.parent
    # No aplicativo empacotado, o launcher define JH_STUDIO_DATA_DIR (por padrão
    # %LOCALAPPDATA%\JHStudio). Em desenvolvimento, tudo continua em ./instance e ./demo.
    data_dir = os.environ.get("JH_STUDIO_DATA_DIR", "").strip()
    if data_dir:
        data_path = Path(data_dir)
        instance_dir = data_path / "config"
        default_database = data_path / "banco" / "jh_studio.sqlite3"
        default_demo_dir = data_path / "demo" / "projeto_demonstracao"
    else:
        instance_dir = base_dir / "instance"
        default_database = instance_dir / "jh_studio.sqlite3"
        default_demo_dir = base_dir / "demo" / "projeto_demonstracao"

    bundled_ffprobe = base_dir / "bin" / "ffprobe.exe"
    default_ffprobe = str(bundled_ffprobe) if bundled_ffprobe.is_file() else "ffprobe"

    app = Flask(
        __name__,
        instance_path=str(instance_dir),
        instance_relative_config=False,
        template_folder="templates",
        static_folder="static",
    )

    app.jinja_env.globals["studio_version"] = APP_VERSION

    app.config.from_mapping(
        DATABASE=os.environ.get("JH_STUDIO_DATABASE", str(default_database)),
        DEMO_FILES_DIR=os.environ.get("JH_STUDIO_DEMO_DIR", str(default_demo_dir)),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
        MAX_FORM_PARTS=12,
        MAX_SCRIPT_BYTES=512 * 1024,
        FFPROBE_BINARY=os.environ.get("JH_STUDIO_FFPROBE", default_ffprobe),
        FFPROBE_TIMEOUT=15,
        SCAN_MAX_FILES=20000,
        SCAN_MAX_DEPTH=16,
        HASH_CHUNK_BYTES=1024 * 1024,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
        JSON_SORT_KEYS=False,
    )
    if test_config:
        app.config.update(test_config)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _load_or_create_secret(app.instance_path)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    init_db(app)
    app.teardown_appcontext(close_db)

    from .security import register_security
    from .services.jobs import JobManager

    app.extensions["job_manager"] = JobManager()
    register_security(app)

    from .routes.api_common import bp as common_bp
    from .routes.api_projects import bp as projects_bp
    from .routes.api_scenes import bp as scenes_bp
    from .routes.api_scripts import bp as scripts_bp
    from .routes.api_inventory import bp as inventory_bp
    from .routes.api_versions import bp as versions_bp
    from .routes.api_checkpoints import bp as checkpoints_bp
    from .routes.api_renders import bp as renders_bp
    from .routes.api_validations import bp as validations_bp
    from .routes.api_reports import bp as reports_bp
    from .routes.pages import bp as pages_bp

    for blueprint in (
        common_bp,
        projects_bp,
        scenes_bp,
        scripts_bp,
        inventory_bp,
        versions_bp,
        checkpoints_bp,
        renders_bp,
        validations_bp,
        reports_bp,
        pages_bp,
    ):
        app.register_blueprint(blueprint)

    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        if request.path.startswith("/api/"):
            return jsonify({"erro": error.message, "codigo": error.code}), error.status
        return render_template("erro.html", titulo="Não foi possível concluir", mensagem=error.message, codigo=error.status), error.status

    @app.errorhandler(404)
    def handle_not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"erro": "Recurso não encontrado.", "codigo": "nao_encontrado"}), 404
        return render_template("erro.html", titulo="Página não encontrada", mensagem="O endereço informado não existe.", codigo=404), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_error):
        if request.path.startswith("/api/"):
            return jsonify({"erro": "Método não permitido.", "codigo": "metodo_nao_permitido"}), 405
        return render_template("erro.html", titulo="Método não permitido", mensagem="Esta operação não é permitida aqui.", codigo=405), 405

    @app.errorhandler(413)
    def handle_too_large(_error):
        if request.path.startswith("/api/"):
            return jsonify({"erro": "Arquivo maior que o limite permitido.", "codigo": "arquivo_muito_grande"}), 413
        return render_template("erro.html", titulo="Arquivo muito grande", mensagem="O arquivo enviado excede o limite permitido.", codigo=413), 413

    @app.errorhandler(500)
    def handle_internal_error(error):
        app.logger.error("Falha interna no processamento da solicitação.")
        if request.path.startswith("/api/"):
            return jsonify({"erro": "Erro interno do servidor.", "codigo": "erro_interno"}), 500
        return render_template("erro.html", titulo="Erro interno", mensagem="O servidor encontrou um erro inesperado. Consulte o terminal.", codigo=500), 500

    return app
