"""Criação e remoção do projeto demonstrativo fictício."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from flask import current_app, has_app_context

from ..errors import ConflictError, NotFoundError, ValidationError
from ..repositories import activity_repo, files_repo, projects_repo, scenes_repo, sequences_repo
from . import (
    checkpoint_service,
    inventory_service,
    project_service,
    render_service,
    scene_service,
    validation_engine,
    version_service,
)

DEMO_KEY = "documental-a-ultima-sessao"
DEMO_NAME = "A Última Sessão — Documentário Demonstrativo (Fictício)"
DEMO_ROOT = Path(__file__).resolve().parents[2] / "demo" / "projeto_demonstracao"


def demo_root() -> Path:
    """Pasta dos arquivos demonstrativos (configurável no aplicativo empacotado)."""
    if has_app_context():
        configured = current_app.config.get("DEMO_FILES_DIR")
        if configured:
            return Path(configured)
    return DEMO_ROOT

CH1 = "Capítulo 1 — A Descoberta"
CH2 = "Capítulo 2 — A Produção"
CH3 = "Capítulo 3 — A Memória"

SCENES = [
    {
        "code": "C01", "title": "O sótão", "chapter": CH1, "start_seconds": 0, "end_seconds": 60,
        "status": "concluida", "technique": "Animação 2D + motion design",
        "description": "Uma caixa de fitas é aberta e a câmera aproxima o rótulo escrito à mão.",
        "narrative_excerpt": "[Narrador] Toda produção começa com uma caixa fechada. Dentro dela, o tempo espera em silêncio.",
        "notes": "Cena demonstrativa concluída com animatic e render associados.",
        "files": ["02_video/cap01/cena_01_animatic.mp4", "08_render/cap01/cena_01_render.mp4"],
    },
    {
        "code": "C02", "title": "A primeira projeção", "chapter": CH1, "start_seconds": 60, "end_seconds": 125,
        "status": "concluida", "technique": "Motion design",
        "description": "O projetor acende e revela uma plateia que já não existe.",
        "narrative_excerpt": "[Projecionista] O foco está quase certo. Quase é o suficiente para uma lembrança.",
        "notes": "Cena demonstrativa concluída.",
        "files": ["02_video/cap01/cena_02_animatic.mp4", "08_render/cap01/cena_02_render.mp4"],
    },
    {
        "code": "C03", "title": "O rótulo apagado", "chapter": CH1, "start_seconds": 130, "end_seconds": 190,
        "status": "em_revisao", "technique": "2.5D com recortes",
        "description": "O rótulo da fita perdeu parte das letras e precisa ser reconstruído.",
        "narrative_excerpt": "A data foi apagada pelo tempo. Resta apenas o mês.",
        "notes": "Há uma lacuna proposital de 5 segundos entre C02 e C03 para testar a regra de cobertura contínua.",
        "files": [],
    },
    {
        "code": "C04", "title": "A voz do arquivo", "chapter": CH1, "start_seconds": 190, "end_seconds": 250,
        "status": "em_producao", "technique": "Motion design tipográfico",
        "description": "Trechos de áudio narram a origem fictícia do acervo.",
        "narrative_excerpt": "Ninguém lembra quem gravou a primeira fita.",
        "notes": "Áudio de narração associado; imagem ainda em produção.",
        "files": ["03_audio/narracao_cena_01.wav"],
    },
    {
        "code": "C05", "title": "Mapa da memória", "chapter": CH1, "start_seconds": 250, "end_seconds": 310,
        "status": "planejada", "technique": "Infográfico animado",
        "description": "Um mapa fictício conecta os lugares citados nas fitas.",
        "narrative_excerpt": "Cada sala guarda um pedaço da mesma história.",
        "notes": "",
        "files": [],
    },
    {
        "code": "C06", "title": "Pausa na janela", "chapter": CH1, "start_seconds": 310, "end_seconds": 318,
        "status": "bloqueada", "technique": "Filmagem real",
        "description": "Plano curto da janela da sala de projeção.",
        "narrative_excerpt": "A luz entra e muda de cor.",
        "notes": "Bloqueada aguardando autorização fictícia de locação.",
        "files": [],
    },
    {
        "code": "C07", "title": "A sala de montagem", "chapter": CH2, "start_seconds": 318, "end_seconds": 380,
        "status": "concluida", "technique": "Animação 2D",
        "description": "Uma linha do tempo toma a parede da sala de montagem.",
        "narrative_excerpt": "Cada corte é discutido por duas pessoas que nunca se encontram no mesmo horário.",
        "notes": "Cena demonstrativa concluída. Gera sobreposição proposital com C08 (10 s).",
        "files": ["02_video/cap02/cena_07_animatic.mp4"],
    },
    {
        "code": "C08", "title": "O arquivo impossível", "chapter": CH2, "start_seconds": 370, "end_seconds": 432,
        "status": "em_producao", "technique": "Motion design + 3D",
        "description": "Um arquivo aparece na lista do computador sem explicação.",
        "narrative_excerpt": "Ninguém lembra de tê-lo criado.",
        "notes": "O vídeo associado está a 24 fps, diferente dos 30 fps do projeto, para testar a regra de mídia.",
        "files": ["02_video/cap02/cena_08_animatic_24fps.mp4"],
    },
    {
        "code": "C09", "title": "Ruído de fundo", "chapter": CH2, "start_seconds": 432, "end_seconds": 490,
        "status": "em_revisao", "technique": "Motion design sonoro",
        "description": "A trilha fictícia conduz a transição entre a sala de montagem e o arquivo.",
        "narrative_excerpt": "O som da fita antecede a imagem.",
        "notes": "A trilha teve o hash registrado antes de uma alteração fictícia de conteúdo.",
        "files": ["03_audio/trilha_tema.wav"],
    },
    {
        "code": "C10", "title": "Lista de espera", "chapter": CH2, "start_seconds": 490, "end_seconds": 550,
        "status": "planejada", "technique": "Motion design tipográfico",
        "description": "Nomes fictícios aparecem em uma lista que se reorganiza sozinha.",
        "narrative_excerpt": "Os nomes mudam de lugar quando ninguém olha.",
        "notes": "",
        "files": [],
    },
    {
        "code": "C11", "title": "O corte final", "chapter": CH2, "start_seconds": 550, "end_seconds": 610,
        "status": "concluida", "technique": "Animação 2D",
        "description": "Cena marcada como concluída, mas sem arquivo associado, para testar a validação.",
        "narrative_excerpt": "O corte final nunca é definitivo.",
        "notes": "Alerta proposital: cena concluída sem arquivos associados.",
        "files": [],
    },
    {
        "code": "C12", "title": "A fita quebrada", "chapter": CH2, "start_seconds": 610, "end_seconds": 670,
        "status": "bloqueada", "technique": "Filmagem real",
        "description": "A fita se rompe durante a reprodução.",
        "narrative_excerpt": "O som para no meio de uma palavra.",
        "notes": "Bloqueada até a definição do efeito prático.",
        "files": [],
    },
    {
        "code": "C13", "title": "O corredor", "chapter": CH3, "start_seconds": 700, "end_seconds": 760,
        "status": "em_producao", "technique": "2.5D com recortes",
        "description": "O corredor do cinema é reconstruído com luz baixa.",
        "narrative_excerpt": "O corredor parece mais longo do que era.",
        "notes": "O Capítulo 3 não tem cobertura contínua: a pausa entre capítulos não gera alerta.",
        "files": ["04_imagens/storyboard_cena_01.png"],
    },
    {
        "code": "C14", "title": "A última poltrona", "chapter": CH3, "start_seconds": 760, "end_seconds": 830,
        "status": "em_revisao", "technique": "Animação 2D",
        "description": "A câmera encontra uma única poltrona ocupada.",
        "narrative_excerpt": "A pessoa não se move.",
        "notes": "",
        "files": ["04_imagens/storyboard_cena_02.png"],
    },
    {
        "code": "C15", "title": "Transição de luz", "chapter": CH3, "start_seconds": 830, "end_seconds": 830,
        "status": "planejada", "technique": "Motion design",
        "description": "Registro demonstrativo com intervalo inválido de propósito.",
        "narrative_excerpt": "A luz muda antes de a sala acender.",
        "notes": "Alerta proposital: fim igual ao início. Edite a cena para corrigir.",
        "files": [],
        "invalid_demo": True,
    },
    {
        "code": "C16", "title": "Depois da sessão", "chapter": CH3, "start_seconds": 870, "end_seconds": 930,
        "status": "planejada", "technique": "Filmagem real",
        "description": "As luzes acendem e a sala está vazia outra vez.",
        "narrative_excerpt": "A sessão termina. A memória continua.",
        "notes": "Alerta proposital: termina em 930 s, além dos 900 s planejados.",
        "files": [],
    },
]

VERSIONS = [
    {
        "name": "v0.1 — Estrutura inicial", "version_date": "2026-11-10", "status": "rascunho",
        "description": "Pesquisa, roteiro mestre e primeiros storyboards da obra fictícia.",
        "changes": "Criação do roteiro, da paleta visual e do orçamento fictício.",
        "notes": "Versão demonstrativa anterior à produção das cenas.",
        "files": [
            "01_roteiro/roteiro_mestre.md", "04_imagens/storyboard_cena_01.png",
            "04_imagens/storyboard_cena_02.png", "05_documentos/orcamento_ficticio.csv",
            "07_legendas/cena_01.srt",
        ],
    },
    {
        "name": "v0.2 — Capítulo 1 montado", "version_date": "2026-12-01", "status": "em_revisao",
        "description": "Capítulo 1 com animatics, renders e áudio de narração.",
        "changes": "Adição dos animatics C01 e C02, renders do Capítulo 1, narração e trilha.",
        "notes": "Os arquivos não são copiados; a versão registra caminhos e hashes.",
        "files": [
            "01_roteiro/roteiro_mestre.md", "02_video/cap01/cena_01_animatic.mp4",
            "02_video/cap01/cena_02_animatic.mp4", "08_render/cap01/cena_01_render.mp4",
            "08_render/cap01/cena_02_render.mp4", "03_audio/narracao_cena_01.wav",
            "03_audio/trilha_tema.wav", "07_legendas/cena_01.srt", "07_legendas/cena_02.srt",
        ],
    },
    {
        "name": "v0.3 — Capítulo 2 em produção", "version_date": "2026-12-20", "status": "em_revisao",
        "description": "Capítulo 2 em produção com vídeos, storyboards e trilha.",
        "changes": "Adição do animatic C07, do vídeo em 24 fps da C08 e dos storyboards do Capítulo 3.",
        "notes": "Inclui registro de saída ausente para demonstrar alerta de checkpoint.",
        "files": [
            "02_video/cap02/cena_07_animatic.mp4", "02_video/cap02/cena_08_animatic_24fps.mp4",
            "08_render/cap02/cena_08_render.mp4", "04_imagens/storyboard_cena_01.png",
            "04_imagens/storyboard_cena_02.png", "03_audio/trilha_tema.wav",
        ],
    },
]

RENDERS = [
    {
        "scene_code": "C01", "output_rel_path": "08_render/cap01/cena_01_render.mp4",
        "tool": "FFmpeg (mídia demonstrativa)", "status": "concluida",
        "started_at": "2026-12-02T14:00:00Z", "finished_at": "2026-12-02T14:03:00Z",
        "reported_duration_seconds": 2.0, "notes": "Render fictício do Capítulo 1.",
    },
    {
        "scene_code": "C02", "output_rel_path": "08_render/cap01/cena_02_render.mp4",
        "tool": "FFmpeg (mídia demonstrativa)", "status": "concluida",
        "started_at": "2026-12-02T14:10:00Z", "finished_at": "2026-12-02T14:13:00Z",
        "reported_duration_seconds": 2.0, "notes": "Render fictício do Capítulo 1.",
    },
    {
        "scene_code": "C07", "output_rel_path": "08_render/cap02/cena_07_render.mp4",
        "tool": "FFmpeg (mídia demonstrativa)", "status": "em_andamento",
        "started_at": "2026-12-21T09:00:00Z", "finished_at": None,
        "reported_duration_seconds": None, "notes": "Prévia parcial gerada; o registro continua em andamento.",
    },
    {
        "scene_code": "C08", "output_rel_path": "08_render/cap02/cena_08_render.mp4",
        "tool": "Blender (registro manual)", "status": "falhou",
        "started_at": "2026-12-21T10:00:00Z", "finished_at": "2026-12-21T10:04:00Z",
        "reported_duration_seconds": None, "notes": "Falha simulada: o arquivo de saída não foi gerado.",
    },
    {
        "scene_code": "C04", "output_rel_path": "",
        "tool": "Blender (planejado)", "status": "planejada",
        "started_at": None, "finished_at": None,
        "reported_duration_seconds": None, "notes": "Render planejado; nenhum arquivo de saída informado.",
    },
]


def demo_status(db) -> dict:
    project = projects_repo.find_by_demo_key(db, DEMO_KEY)
    return {
        "loaded": bool(project),
        "project_id": int(project["id"]) if project else None,
        "project_name": project["name"] if project else None,
        "demo_key": DEMO_KEY,
        "files_available": demo_root().is_dir(),
    }


def _file_ids(db, project_id: int) -> dict[str, int]:
    return {row["rel_path"]: int(row["id"]) for row in files_repo.all_files_raw(db, project_id)}


def _populate(db, project_id: int) -> dict:
    inventory_service.scan_project(db, project_id, calculate_hashes=True)
    ids = _file_ids(db, project_id)
    missing_rel = "08_render/cap02/cena_08_render.mp4"
    if missing_rel not in ids:
        files_repo.insert_inventory_file(
            db,
            project_id,
            {
                "rel_path": missing_rel,
                "name": "cena_08_render.mp4",
                "extension": ".mp4",
                "category": "video",
                "size_bytes": 0,
                "modified_at": "2026-12-20T17:00:00Z",
                "available": False,
            },
        )
        activity_repo.log(db, project_id, "inventario", "Registro ausente simulado: 08_render/cap02/cena_08_render.mp4.")
        db.commit()
        ids = _file_ids(db, project_id)

    trilha = files_repo.get_file_by_rel(db, project_id, "03_audio/trilha_tema.wav")
    if trilha:
        # Simula um hash registrado antes de a trilha ser modificada. O tamanho e o mtime
        # registrados são diferentes dos atuais para forçar a conferência real do conteúdo.
        historical = hashlib.sha256(b"JH Studio - demonstracao - versao anterior da trilha tema").hexdigest()
        db.execute(
            "UPDATE files SET sha256 = ?, hash_size_bytes = ?, hash_mtime = ?, hash_recorded_at = ? WHERE id = ?",
            (historical, int(trilha["size_bytes"]) + 1024, float(trilha["hash_mtime"] or 0) - 100.0, "2026-12-01T12:00:00Z", int(trilha["id"])),
        )
        db.commit()

    scene_ids: dict[str, int] = {}
    for scene in SCENES:
        payload = {key: value for key, value in scene.items() if key != "files"}
        payload["file_ids"] = [ids[rel] for rel in scene.get("files", []) if rel in ids]
        if payload.pop("invalid_demo", False):
            scene_id = scenes_repo.create_scene(db, project_id, payload)
            db.commit()
            created = scenes_repo.get_scene(db, project_id, scene_id)
            activity_repo.log(db, project_id, "cena", f"Cena {created['code']} criada: {created['title']} (registro demonstrativo com intervalo inválido).", {"scene_id": scene_id})
            db.commit()
        else:
            created = scene_service.create_scene(db, project_id, payload)
            scene_id = int(created["id"])
        scene_ids[scene["code"]] = scene_id

    sequences_repo.update_settings(
        db,
        project_id,
        [
            {"name": CH1, "continuous": True, "allow_overlaps": False},
            {"name": CH2, "continuous": True, "allow_overlaps": False},
            {"name": CH3, "continuous": False, "allow_overlaps": False},
        ],
    )
    db.commit()

    version_ids: dict[str, int] = {}
    for version in VERSIONS:
        payload = dict(version)
        payload["file_ids"] = [ids[rel] for rel in version["files"] if rel in ids]
        created = version_service.create_version(db, project_id, payload)
        version_ids[version["name"]] = int(created["id"])

    cp1 = checkpoint_service.create_checkpoint(
        db,
        project_id,
        {
            "name": "CP-001 — Fim da pré-produção",
            "version_id": version_ids["v0.1 — Estrutura inicial"],
            "notes": "Estado das cenas e hashes no fim da pré-produção fictícia. Não há cópia dos arquivos.",
        },
    )
    checkpoint_service.verify_checkpoint(db, project_id, int(cp1["id"]))
    cp2_files = [
        ids[rel]
        for rel in VERSIONS[1]["files"]
        if rel in ids
    ] + [ids[missing_rel]]
    cp2 = checkpoint_service.create_checkpoint(
        db,
        project_id,
        {
            "name": "CP-002 — Corte do Capítulo 1",
            "version_id": version_ids["v0.2 — Capítulo 1 montado"],
            "notes": "Checkpoint demonstrativo com uma referência ausente proposital no manifesto.",
            "file_ids": sorted(set(cp2_files)),
        },
    )
    checkpoint_service.verify_checkpoint(db, project_id, int(cp2["id"]))

    for render in RENDERS:
        payload = {
            "scene_id": scene_ids.get(render["scene_code"]),
            "output_rel_path": render["output_rel_path"],
            "tool": render["tool"],
            "started_at": render["started_at"],
            "finished_at": render["finished_at"],
            "status": render["status"],
            "reported_duration_seconds": render["reported_duration_seconds"],
            "notes": render["notes"],
        }
        render_service.create_render(db, project_id, payload)

    validation = validation_engine.validate_project(db, project_id)
    return {
        "inventory": inventory_service.scan_project.__name__,
        "scenes": len(scene_ids),
        "versions": len(version_ids),
        "checkpoints": 2,
        "renders": len(RENDERS),
        "validation_status": validation["status"],
        "validation_errors": validation["summary"]["errors"],
        "validation_warnings": validation["summary"]["warnings"],
    }


def load_demo(db) -> dict:
    if projects_repo.find_by_demo_key(db, DEMO_KEY):
        raise ConflictError("Os dados demonstrativos já estão carregados. Remova-os antes de carregar novamente.")
    root = demo_root()
    required = [
        root / "02_video" / "cap01" / "cena_01_animatic.mp4",
        root / "03_audio" / "trilha_tema.wav",
        root / "08_render" / "cap01" / "cena_01_render.mp4",
    ]
    if not root.is_dir() or not all(path.is_file() for path in required):
        raise ValidationError("Arquivos demonstrativos não encontrados em demo/projeto_demonstracao. Execute scripts/gerar_assets_demo.py.")
    project = project_service.create_project(
        db,
        {
            "name": DEMO_NAME,
            "folder_path": str(root),
            "description": (
                "Projeto fictício para demonstrar o JH Studio. Acompanha a produção de um documentário curto "
                "sobre uma sessão de cinema perdida. Todos os dados, arquivos e personagens são inventados."
            ),
            "objectives": (
                "Demonstrar o fluxo completo: inventário, cenas, versões, checkpoints, renderizações, "
                "validação determinística, relatórios e contexto para IA. Também serve como roteiro de apresentação."
            ),
            "status": "producao",
            "fps": 30,
            "planned_duration_seconds": 900,
        },
        demo_key=DEMO_KEY,
    )
    project_id = int(project["id"])
    try:
        summary = _populate(db, project_id)
    except Exception:
        db.rollback()
        projects_repo.delete_project(db, project_id)
        db.commit()
        raise
    activity_repo.log(
        db, project_id, "demonstracao",
        "Projeto demonstrativo carregado com alertas intencionais e verificáveis.",
        {"origem": "demo/projeto_demonstracao"},
    )
    db.commit()
    return {"project_id": project_id, "summary": summary, "status": demo_status(db)}


def remove_demo(db) -> dict:
    project = projects_repo.find_by_demo_key(db, DEMO_KEY)
    if not project:
        raise NotFoundError("Não há dados demonstrativos carregados.")
    project_id = int(project["id"])
    name = project["name"]
    projects_repo.delete_project(db, project_id)
    activity_repo.log(db, None, "demonstracao", "Dados demonstrativos removidos do banco. Os arquivos em demo/ foram preservados.")
    db.commit()
    return {"removed": True, "project_id": project_id, "project_name": name, "files_preserved": True}
