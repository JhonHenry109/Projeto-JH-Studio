"""Relatórios em Markdown/JSON e contexto copiável para agentes de IA.

Tudo é gerado localmente a partir do SQLite. Nenhum dado é enviado a serviços externos.
"""
from __future__ import annotations

import re

from ..models import (
    CATEGORY_LABELS,
    INSPECTION_LABELS,
    PROJECT_STATUS_LABELS,
    RENDER_STATUS_LABELS,
    SCENE_STATUS_LABELS,
    SEVERITY_LABELS,
    VALIDATION_STATUS_LABELS,
    VERSION_STATUS_LABELS,
)
from ..repositories import (
    files_repo,
    scenes_repo,
    sequences_repo,
    validations_repo,
)
from ..utils import format_bytes, format_duration, now_iso, slugify
from . import checkpoint_service, render_service, version_service
from .project_service import get_project_detail, require_project

CHECK_STATE_LABELS = {"verificado": "Verificado", "sem_dados": "Sem dados", "nao_verificado": "Não verificado"}
VERIFICATION_LABELS = checkpoint_service.VERIFICATION_LABELS


def _clean(text) -> str:
    if text is None:
        return ""
    return str(text).replace("\r\n", "\n").replace("\r", "\n").strip()


def _one_line(text) -> str:
    return " ".join(_clean(text).split())


def _omit_local_paths(value, folder: str | None):
    """Remove o caminho absoluto da pasta do projeto de textos exportados.

    Caminhos relativos dos arquivos são mantidos porque fazem parte dos dados do projeto.
    """
    if not folder:
        return value
    variants = {folder.rstrip("\\/"), folder.rstrip("\\/").replace("\\", "/")}
    if isinstance(value, dict):
        return {key: _omit_local_paths(item, folder) for key, item in value.items()}
    if isinstance(value, list):
        return [_omit_local_paths(item, folder) for item in value]
    if isinstance(value, str):
        text = value
        for variant in variants:
            if variant:
                text = re.sub(re.escape(variant), "(pasta local omitida)", text, flags=re.IGNORECASE)
        return text
    return value


def _percent(value) -> str:
    return "Não disponível" if value is None else f"{value:g}%"


def _count_by_category(db, project_id: int) -> dict[str, int]:
    return files_repo.category_counts(db, project_id)


def _next_action(data: dict) -> dict:
    progress = data["progresso"]
    validation = data["validacao"]
    issues = data["alertas"]
    if progress["total_scenes"] == 0:
        return {
            "titulo": "Cadastrar as primeiras cenas",
            "detalhe": "Crie cenas com identificador, título e intervalo, ou importe um roteiro/SRT como referência.",
        }
    if validation is None:
        return {
            "titulo": "Executar a validação",
            "detalhe": "Rode o motor de validação para conhecer os problemas reais antes de avançar.",
        }
    errors = [issue for issue in issues if issue["gravidade"] == "erro"]
    warnings = [issue for issue in issues if issue["gravidade"] == "aviso"]
    if errors:
        first = errors[0]
        return {
            "titulo": f"Corrigir erro: {first['titulo']}",
            "detalhe": f"{first['entidade'] or 'Projeto'}: {first['descricao']} Ação sugerida: {first['acao_sugerida']}",
        }
    if warnings:
        first = warnings[0]
        return {
            "titulo": f"Revisar aviso: {first['titulo']}",
            "detalhe": f"{first['entidade'] or 'Projeto'}: {first['descricao']} Ação sugerida: {first['acao_sugerida']}",
        }
    if not data["versoes"]:
        return {
            "titulo": "Registrar a primeira versão",
            "detalhe": "Crie uma versão com os arquivos atuais e seus hashes para fixar um marco do projeto.",
        }
    if not data["checkpoints"]:
        return {
            "titulo": "Criar o primeiro checkpoint",
            "detalhe": "Vincule o checkpoint a uma versão. Lembre-se: o checkpoint registra estado e hashes, mas não copia os arquivos.",
        }
    pending_scenes = [scene for scene in data["cenas"] if scene["estado"] != "concluida"]
    if pending_scenes:
        scene = pending_scenes[0]
        return {
            "titulo": f"Avançar a cena {scene['codigo']} — {scene['titulo']}",
            "detalhe": f"Estado atual: {scene['estado_label']}. Continue a produção e registre os arquivos e a próxima versão.",
        }
    pending_hashes = [item for item in data["arquivos"]["itens"] if item["disponivel"] and not item["hash_sha256"]]
    if pending_hashes:
        return {
            "titulo": "Registrar hashes pendentes",
            "detalhe": f"{len(pending_hashes)} arquivo(s) disponível(is) ainda não têm SHA-256 registrado.",
        }
    return {
        "titulo": "Projeto sem pendências detectadas",
        "detalhe": "As regras atuais não encontraram erros nem avisos. Registre um novo checkpoint após a próxima alteração relevante.",
    }


def build_report_data(db, project_id: int, *, include_paths: bool = False) -> dict:
    project = get_project_detail(db, project_id)
    all_scenes = scenes_repo.all_scenes(db, project_id)
    files = files_repo.all_files_raw(db, project_id)
    files_by_id = {int(file["id"]): file for file in files}
    scene_codes_by_file: dict[int, list[str]] = {}
    scenes_out = []
    for scene in all_scenes:
        scene_files = scenes_repo.get_scene_files(db, int(scene["id"]))
        for file in scene_files:
            scene_codes_by_file.setdefault(int(file["id"]), []).append(scene["code"])
        scenes_out.append(
            {
                "codigo": scene["code"],
                "titulo": scene["title"],
                "capitulo": scene["chapter"],
                "estado": scene["status"],
                "estado_label": SCENE_STATUS_LABELS.get(scene["status"], scene["status"]),
                "inicio_segundos": scene["start_seconds"],
                "fim_segundos": scene["end_seconds"],
                "duracao_segundos": scene["duration_seconds"],
                "tecnica": scene["technique"],
                "trecho_narrativo": scene["narrative_excerpt"],
                "observacoes": scene["notes"],
                "arquivos": [
                    {"caminho_relativo": file["rel_path"], "disponivel": bool(file["available"])}
                    for file in scene_files
                ],
            }
        )

    files_out = []
    for file in files:
        files_out.append(
            {
                "id": int(file["id"]),
                "caminho_relativo": file["rel_path"],
                "nome": file["name"],
                "categoria": file["category"],
                "categoria_label": CATEGORY_LABELS.get(file["category"], file["category"]),
                "tamanho_bytes": file["size_bytes"],
                "modificado_em": file["modified_at"],
                "disponivel": bool(file["available"]),
                "hash_sha256": file.get("sha256"),
                "hash_registrado_em": file.get("hash_recorded_at"),
                "duracao_segundos": file.get("duration_seconds"),
                "largura": file.get("width"),
                "altura": file.get("height"),
                "fps": file.get("fps"),
                "codec_video": file.get("video_codec"),
                "codec_audio": file.get("audio_codec"),
                "tem_audio": None if file.get("has_audio") is None else bool(file["has_audio"]),
                "cenas_associadas": sorted(set(scene_codes_by_file.get(int(file["id"]), []))),
            }
        )

    versions = []
    for version in version_service.list_versions(db, project_id):
        versions.append(
            {
                "nome": version["name"],
                "data": version["version_date"],
                "estado": version["status"],
                "estado_label": VERSION_STATUS_LABELS.get(version["status"], version["status"]),
                "descricao": version["description"],
                "alteracoes": version["changes"],
                "observacoes": version["notes"],
                "arquivos": [
                    {"caminho_relativo": item["rel_path"], "hash_sha256": item.get("sha256"), "tamanho_bytes": item.get("size_bytes")}
                    for item in version["files"]
                ],
            }
        )

    checkpoints = []
    for summary in checkpoint_service.list_checkpoints(db, project_id):
        checkpoint = checkpoint_service.get_checkpoint_detail(db, project_id, int(summary["id"]))
        verification = checkpoint.get("last_verification")
        checkpoints.append(
            {
                "nome": checkpoint["name"],
                "criado_em": checkpoint["created_at"],
                "versao": checkpoint["version_name"],
                "observacoes": checkpoint["notes"],
                "progresso": checkpoint.get("progress") or {},
                "pendencias": checkpoint.get("pending") or [],
                "arquivos": [
                    {"caminho_relativo": item["rel_path"], "hash_sha256": item.get("sha256"), "tamanho_bytes": item.get("size_bytes")}
                    for item in checkpoint["files"]
                ],
                "ultima_verificacao": None
                if not verification
                else {
                    "resultado": verification.get("overall"),
                    "resultado_label": verification.get("overall_label"),
                    "verificado_em": verification.get("verified_at"),
                    "contagem": verification.get("counts"),
                    "observacao": verification.get("scope_note"),
                },
            }
        )

    renders = []
    for render in render_service.list_renders(db, project_id):
        renders.append(
            {
                "id": int(render["id"]),
                "cena": render.get("scene_code"),
                "titulo_cena": render.get("scene_title"),
                "arquivo_saida": render["output_rel_path"],
                "ferramenta": render["tool"],
                "inicio": render.get("started_at"),
                "conclusao": render.get("finished_at"),
                "estado": render["status"],
                "estado_label": RENDER_STATUS_LABELS.get(render["status"], render["status"]),
                "duracao_informada_segundos": render.get("reported_duration_seconds"),
                "observacoes": render["notes"],
                "inspecao": {
                    "resultado": render["inspection_status"],
                    "resultado_label": INSPECTION_LABELS.get(render["inspection_status"], render["inspection_status"]),
                    "mensagem": (render.get("inspection") or {}).get("mensagem", ""),
                    "detalhes": render.get("inspection"),
                    "inspecionado_em": render.get("inspected_at"),
                },
            }
        )

    raw_validation = validations_repo.latest_validation(db, project_id)
    validation = None
    alerts = []
    if raw_validation:
        summary = raw_validation["summary"]
        alerts = [
            {
                "gravidade": issue["severity"],
                "gravidade_label": SEVERITY_LABELS.get(issue["severity"], issue["severity"]),
                "regra": issue["rule_code"],
                "categoria": issue["category"],
                "titulo": issue["title"],
                "descricao": issue["description"],
                "evidencia": issue["evidence"],
                "entidade_tipo": issue["entity_type"],
                "entidade_id": issue["entity_id"],
                "entidade": issue["entity_label"],
                "acao_sugerida": issue["suggested_action"],
            }
            for issue in raw_validation["issues"]
        ]
        validation = {
            "executada_em": raw_validation["ran_at"],
            "resultado": raw_validation["status"],
            "resultado_label": VALIDATION_STATUS_LABELS.get(raw_validation["status"], raw_validation["status"]),
            "resumo": summary,
            "verificacoes": [
                {
                    "chave": item["key"],
                    "nome": item["label"],
                    "estado": item["state"],
                    "estado_label": CHECK_STATE_LABELS.get(item["state"], item["state"]),
                    "ocorrencias": item.get("findings", 0),
                    "observacao": item.get("note", ""),
                }
                for item in raw_validation["checks"]
            ],
        }

    project_out = {
        "id": project["id"],
        "nome": project["name"],
        "descricao": project["description"],
        "objetivos": project["objectives"],
        "estado": project["status"],
        "estado_label": project["status_label"],
        "fps": project["fps"],
        "duracao_planejada_segundos": project["planned_duration_seconds"],
        "criado_em": project["created_at"],
        "atualizado_em": project["updated_at"],
        "arquivado": project["archived"],
        "arquivado_em": project.get("archived_at"),
        "demonstracao": bool(project.get("demo_key")),
    }
    if include_paths:
        project_out["pasta_local"] = project.get("folder_path")

    pending = [
        f"Cena {scene['codigo']} — {scene['titulo']} ({scene['estado_label']})"
        for scene in scenes_out
        if scene["estado"] != "concluida"
    ]
    pending_hashes = [item for item in files_out if item["disponivel"] and not item["hash_sha256"]]
    if pending_hashes:
        pending.append(f"{len(pending_hashes)} arquivo(s) disponível(is) sem hash SHA-256 registrado.")
    if validation:
        if summary["errors"] or summary["warnings"]:
            pending.append(
                f"Validação mais recente: {summary['errors']} erro(s) e {summary['warnings']} aviso(s) a revisar."
            )
        if summary["checks_not_verified"]:
            pending.append(f"{summary['checks_not_verified']} verificação(ões) não executada(s) por falta de ferramenta ou dados.")
    else:
        pending.append("Nenhuma validação executada até o momento.")

    available_files = [item for item in files_out if item["disponivel"]]
    data = {
        "gerado_em": now_iso(),
        "gerador": "JH Studio — MVP 001",
        "aviso": "Relatório gerado localmente a partir do SQLite. Nenhum dado foi enviado a serviços externos.",
        "projeto": project_out,
        "progresso": project["progress"],
        "sequencias": [
            {
                "nome": seq["name"],
                "cobertura_continua": seq["continuous"],
                "permite_sobreposicoes": seq["allow_overlaps"],
                "cenas": seq["scene_count"],
            }
            for seq in sequences_repo.list_sequences(db, project_id)
        ],
        "cenas": scenes_out,
        "arquivos": {
            "total_registros": len(files_out),
            "disponiveis": len(available_files),
            "armazenamento_disponivel_bytes": sum(item["tamanho_bytes"] for item in available_files),
            "com_hash": sum(1 for item in files_out if item["hash_sha256"]),
            "por_categoria": _count_by_category(db, project_id),
            "itens": files_out,
        },
        "versoes": versions,
        "checkpoints": checkpoints,
        "renderizacoes": renders,
        "validacao": validation,
        "alertas": alerts,
        "pendencias": pending,
    }
    if not include_paths:
        data = _omit_local_paths(data, project.get("folder_path"))
    data["proxima_acao"] = _next_action(data)
    return data


def _md_text(value, *, multiline: bool = False) -> str:
    text = _clean(value)
    text = text.replace("<", "&lt;").replace(">", "&gt;")
    if multiline:
        return text.replace("\n", "<br>")
    return _one_line(text).replace("<", "&lt;").replace(">", "&gt;").replace("|", "\\|")


def _md_cell(value) -> str:
    return _one_line(value).replace("<", "&lt;").replace(">", "&gt;").replace("|", "\\|")


def render_markdown(data: dict) -> str:
    project = data["projeto"]
    progress = data["progresso"]
    lines: list[str] = []
    add = lines.append
    add(f"# Relatório do projeto — {_md_text(project['nome'])}")
    add("")
    add(f"> {data['aviso']}")
    add("")
    add(f"Gerado em: {data['gerado_em']}  ")
    add(f"Gerador: {data['gerador']}")
    add("")
    add("## 1. Identificação do projeto")
    add("")
    add("| Campo | Valor |")
    add("| --- | --- |")
    add(f"| Nome | {_md_cell(project['nome'])} |")
    add(f"| Estado atual | {_md_cell(project['estado_label'])} |")
    add(f"| FPS esperado | {_md_cell(project['fps'] if project['fps'] is not None else 'Não informado')} |")
    add(f"| Duração planejada | {format_duration(project['duracao_planejada_segundos'])} |")
    add(f"| Criado em | {project['criado_em']} |")
    add(f"| Atualizado em | {project['atualizado_em']} |")
    add(f"| Projeto demonstrativo | {'Sim' if project['demonstracao'] else 'Não'} |")
    add(f"| Arquivado | {'Sim' if project['arquivado'] else 'Não'} |")
    if "pasta_local" in project:
        add(f"| Pasta local | {_md_cell(project['pasta_local'] or 'Não informada')} |")
    add("")
    add("### Descrição")
    add("")
    add(_md_text(project["descricao"], multiline=True) or "_Não informada._")
    add("")
    add("### Objetivos")
    add("")
    add(_md_text(project["objetivos"], multiline=True) or "_Não informados._")
    add("")

    add("## 2. Estado atual e progresso")
    add("")
    add(f"- Progresso por cenas: **{_percent(progress['percent_by_scenes'])}** ({progress['completed_scenes']} de {progress['total_scenes']} cenas concluídas).")
    add(f"- Progresso temporal: **{_percent(progress['temporal_percent'])}** ({format_duration(progress['covered_seconds'])} cobertos de {format_duration(progress['planned_duration_seconds'])} planejados).")
    add(f"- Cenas com intervalo inválido: {progress['invalid_interval_scenes']}.")
    counts = progress["status_counts"]
    add("- Cenas por estado: " + ", ".join(f"{SCENE_STATUS_LABELS.get(key, key)}: {value}" for key, value in counts.items()) + ".")
    add("")
    add("### Sequências")
    add("")
    if data["sequencias"]:
        add("| Sequência | Cenas | Cobertura contínua | Permite sobreposições |")
        add("| --- | --- | --- | --- |")
        for seq in data["sequencias"]:
            add(f"| {_md_cell(seq['nome'])} | {seq['cenas']} | {'Sim' if seq['cobertura_continua'] else 'Não'} | {'Sim' if seq['permite_sobreposicoes'] else 'Não'} |")
    else:
        add("_Nenhuma sequência cadastrada._")
    add("")

    add("## 3. Cenas")
    add("")
    if data["cenas"]:
        add("| Código | Título | Capítulo | Intervalo | Duração | Estado | Arquivos |")
        add("| --- | --- | --- | --- | --- | --- | --- |")
        for scene in data["cenas"]:
            interval = f"{format_duration(scene['inicio_segundos'])} → {format_duration(scene['fim_segundos'])}"
            files_text = "; ".join(item["caminho_relativo"] for item in scene["arquivos"]) or "—"
            add(
                f"| {_md_cell(scene['codigo'])} | {_md_cell(scene['titulo'])} | {_md_cell(scene['capitulo'])} | {interval} | "
                f"{format_duration(scene['duracao_segundos'])} | {_md_cell(scene['estado_label'])} | {_md_cell(files_text)} |"
            )
        add("")
        for scene in data["cenas"]:
            add(f"### {scene['codigo']} — {_md_text(scene['titulo'])}")
            add("")
            add(f"- Capítulo: {_md_text(scene['capitulo'])}")
            add(f"- Estado: {scene['estado_label']}")
            add(f"- Técnica: {_md_text(scene['tecnica']) or 'Não informada'}")
            add(f"- Duração: {format_duration(scene['duracao_segundos'])}")
            if scene["trecho_narrativo"]:
                add("")
                add("Trecho narrativo:")
                add("")
                add("> " + _md_text(scene["trecho_narrativo"], multiline=True).replace("<br>", "<br>> "))
            if scene["observacoes"]:
                add("")
                add(f"Observações: {_md_text(scene['observacoes'], multiline=True)}")
            add("")
    else:
        add("_Nenhuma cena cadastrada._")
        add("")

    add("## 4. Arquivos inventariados")
    add("")
    files_info = data["arquivos"]
    add(f"- Registros no inventário: {files_info['total_registros']}.")
    add(f"- Disponíveis no disco: {files_info['disponiveis']}.")
    add(f"- Armazenamento disponível registrado: {format_bytes(files_info['armazenamento_disponivel_bytes'])}.")
    add(f"- Arquivos com hash registrado: {files_info['com_hash']}.")
    add("")
    if files_info["por_categoria"]:
        add("| Categoria | Arquivos disponíveis |")
        add("| --- | --- |")
        for category, total in sorted(files_info["por_categoria"].items()):
            add(f"| {CATEGORY_LABELS.get(category, category)} | {total} |")
        add("")
    if files_info["itens"]:
        add("| Arquivo (caminho relativo) | Categoria | Tamanho | Disponível | Hash |")
        add("| --- | --- | --- | --- | --- |")
        for item in files_info["itens"]:
            hash_text = f"SHA-256 `{item['hash_sha256']}`" if item["hash_sha256"] else "Sem hash"
            add(
                f"| {_md_cell(item['caminho_relativo'])} | {item['categoria_label']} | {format_bytes(item['tamanho_bytes'])} | "
                f"{'Sim' if item['disponivel'] else 'Não'} | {hash_text} |"
            )
        add("")
    else:
        add("_Nenhum arquivo inventariado._")
        add("")

    add("## 5. Versões")
    add("")
    if data["versoes"]:
        for version in data["versoes"]:
            add(f"### {_md_text(version['nome'])} — {version['estado_label']}")
            add("")
            add(f"- Data: {version['data']}")
            add(f"- Descrição: {_md_text(version['descricao']) or 'Não informada'}")
            add(f"- Alterações: {_md_text(version['alteracoes'], multiline=True) or 'Não informadas'}")
            add(f"- Observações: {_md_text(version['observacoes'], multiline=True) or 'Não informadas'}")
            if version["arquivos"]:
                add("- Arquivos e hashes registrados:")
                for item in version["arquivos"]:
                    add(f"  - `{item['caminho_relativo']}` — " + (f"`{item['hash_sha256']}`" if item["hash_sha256"] else "sem hash registrado"))
            else:
                add("- Arquivos: nenhum.")
            add("")
    else:
        add("_Nenhuma versão registrada._")
        add("")

    add("## 6. Checkpoints")
    add("")
    add("> Um checkpoint registra estado, manifesto e hashes. Ele não copia os arquivos e não garante recuperação sozinho.")
    add("")
    if data["checkpoints"]:
        for checkpoint in data["checkpoints"]:
            cp_progress = checkpoint["progresso"]
            add(f"### {_md_text(checkpoint['nome'])}")
            add("")
            add(f"- Criado em: {checkpoint['criado_em']}")
            add(f"- Versão correspondente: {_md_text(checkpoint['versao'])}")
            add(f"- Progresso registrado: {_percent(cp_progress.get('percent_by_scenes'))} ({cp_progress.get('completed_scenes', 0)} de {cp_progress.get('total_scenes', 0)} cenas).")
            add(f"- Observações: {_md_text(checkpoint['observacoes']) or 'Não informadas'}")
            add(f"- Arquivos no manifesto: {len(checkpoint['arquivos'])}.")
            if checkpoint["ultima_verificacao"]:
                verification = checkpoint["ultima_verificacao"]
                add(f"- Última verificação: {verification['resultado_label']} em {verification['verificado_em']}.")
            else:
                add("- Última verificação: ainda não realizada.")
            if checkpoint["pendencias"]:
                add("- Pendências registradas:")
                for pending in checkpoint["pendencias"]:
                    add(f"  - {_md_text(pending)}")
            if checkpoint["arquivos"]:
                add("- Manifesto:")
                for item in checkpoint["arquivos"]:
                    add(f"  - `{item['caminho_relativo']}` — " + (f"`{item['hash_sha256']}`" if item["hash_sha256"] else "sem hash registrado"))
            add("")
    else:
        add("_Nenhum checkpoint registrado._")
        add("")

    add("## 7. Renderizações")
    add("")
    if data["renderizacoes"]:
        add("| Cena | Arquivo de saída | Ferramenta | Estado | Inspeção |")
        add("| --- | --- | --- | --- | --- |")
        for render in data["renderizacoes"]:
            add(
                f"| {_md_cell(render['cena'] or '—')} | {_md_cell(render['arquivo_saida'] or '—')} | {_md_cell(render['ferramenta'] or '—')} | "
                f"{render['estado_label']} | {render['inspecao']['resultado_label']} |"
            )
        add("")
        for render in data["renderizacoes"]:
            add(f"- **{render['cena'] or 'Projeto'}** — {render['estado_label']}; inspeção: {render['inspecao']['resultado_label']}. {_md_text(render['inspecao']['mensagem'])}")
        add("")
    else:
        add("_Nenhuma renderização registrada._")
        add("")

    add("## 8. Validação e alertas")
    add("")
    validation = data["validacao"]
    if validation:
        summary = validation["resumo"]
        add(f"- Executada em: {validation['executada_em']}")
        add(f"- Resultado: **{validation['resultado_label']}**")
        add(f"- Erros: {summary['errors']} | Avisos: {summary['warnings']} | Verificações executadas: {summary['checks_verified']} de {summary['checks_total']}.")
        add("")
        add("| Verificação | Estado | Ocorrências | Observação |")
        add("| --- | --- | --- | --- |")
        for check in validation["verificacoes"]:
            add(f"| {_md_cell(check['nome'])} | {check['estado_label']} | {check['ocorrencias']} | {_md_cell(check['observacao'])} |")
        add("")
        if data["alertas"]:
            for index, alert in enumerate(data["alertas"], start=1):
                add(f"### {index}. [{alert['gravidade_label']}] {_md_text(alert['titulo'])}")
                add("")
                add(f"- Entidade: {_md_text(alert['entidade']) or 'Projeto'}")
                add(f"- Descrição: {_md_text(alert['descricao'])}")
                add(f"- Ação sugerida: {_md_text(alert['acao_sugerida'])}")
                if alert["evidencia"]:
                    add("- Evidência:")
                    add("")
                    add("```text")
                    add(_clean(alert["evidencia"]))
                    add("```")
                add("")
        else:
            add("_Nenhum alerta na última validação._")
            add("")
    else:
        add("_Nenhuma validação executada até o momento. O estado é Não verificado._")
        add("")

    add("## 9. Pendências")
    add("")
    if data["pendencias"]:
        for pending in data["pendencias"]:
            add(f"- {_md_text(pending)}")
    else:
        add("_Nenhuma pendência detectada._")
    add("")
    add("## 10. Próxima ação sugerida")
    add("")
    add(f"**{_md_text(data['proxima_acao']['titulo'])}**")
    add("")
    add(_md_text(data["proxima_acao"]["detalhe"], multiline=True))
    add("")
    return "\n".join(lines)


def render_context(data: dict) -> str:
    project = data["projeto"]
    progress = data["progresso"]
    lines: list[str] = []
    add = lines.append
    add("# CONTEXTO PARA IA — JH STUDIO")
    add("")
    add("Texto gerado localmente pelo JH Studio a partir do banco SQLite do projeto.")
    add("Nenhum dado foi enviado a serviços externos. Use este contexto como estado real do projeto.")
    add("")
    add(f"Gerado em: {data['gerado_em']}")
    add("")
    add("## 1. Qual projeto está sendo desenvolvido")
    add("")
    add(f"- Nome: {_one_line(project['nome'])}")
    add(f"- Estado atual: {project['estado_label']}")
    add(f"- FPS esperado: {project['fps'] if project['fps'] is not None else 'não informado'}")
    add(f"- Duração planejada: {format_duration(project['duracao_planejada_segundos'])}")
    add(f"- Projeto demonstrativo: {'sim' if project['demonstracao'] else 'não'}")
    if "pasta_local" in project:
        add(f"- Pasta local: {project['pasta_local'] or 'não informada'}")
    add(f"- Descrição: {_one_line(project['descricao']) or 'não informada'}")
    add(f"- Objetivos: {_one_line(project['objetivos']) or 'não informados'}")
    add("")
    add("## 2. Progresso e estado atual")
    add("")
    add(f"- Cenas: {progress['total_scenes']} no total; {progress['completed_scenes']} concluídas; {progress['pending_scenes']} pendentes.")
    add(f"- Progresso por cenas: {_percent(progress['percent_by_scenes'])}.")
    add(f"- Progresso temporal: {_percent(progress['temporal_percent'])} ({format_duration(progress['covered_seconds'])} de {format_duration(progress['planned_duration_seconds'])}).")
    add(f"- Arquivos disponíveis no inventário: {data['arquivos']['disponiveis']} de {data['arquivos']['total_registros']} registros; {data['arquivos']['com_hash']} com hash.")
    add("")
    achieved = [scene for scene in data["cenas"] if scene["estado"] == "concluida"]
    add("## 3. Cenas concluídas")
    add("")
    if achieved:
        for scene in achieved:
            files = ", ".join(item["caminho_relativo"] for item in scene["arquivos"]) or "sem arquivos associados"
            add(f"- {scene['codigo']} — {_one_line(scene['titulo'])} ({scene['capitulo']}, {format_duration(scene['duracao_segundos'])}). Arquivos: {files}.")
    else:
        add("- Nenhuma cena concluída.")
    add("")
    pending_scenes = [scene for scene in data["cenas"] if scene["estado"] != "concluida"]
    add("## 4. Tarefas pendentes (cenas não concluídas)")
    add("")
    if pending_scenes:
        for scene in pending_scenes:
            add(f"- [{scene['estado_label']}] {scene['codigo']} — {_one_line(scene['titulo'])} ({scene['capitulo']}, {format_duration(scene['duracao_segundos'])}).")
    else:
        add("- Nenhuma cena pendente.")
    add("")
    add("## 5. Problemas identificados")
    add("")
    validation = data["validacao"]
    if validation:
        add(f"Última validação: {validation['executada_em']} — resultado {validation['resultado_label']} ({validation['resumo']['errors']} erro(s), {validation['resumo']['warnings']} aviso(s)).")
        add("")
        if data["alertas"]:
            for alert in data["alertas"]:
                target = f" [{_one_line(alert['entidade'])}]" if alert["entidade"] else ""
                add(f"- {alert['gravidade_label'].upper()}{target}: {_one_line(alert['titulo'])} — {_one_line(alert['descricao'])} Ação: {_one_line(alert['acao_sugerida'])}")
        else:
            add("- Nenhum problema detectado pelas regras atuais.")
    else:
        add("- Ainda não há validação executada. Estado: não verificado.")
    add("")
    add("## 6. Última versão")
    add("")
    if data["versoes"]:
        version = data["versoes"][0]
        add(f"- {version['nome']} ({version['data']}) — {version['estado_label']}")
        add(f"- Descrição: {_one_line(version['descricao']) or 'não informada'}")
        add(f"- Alterações: {_one_line(version['alteracoes']) or 'não informadas'}")
        add(f"- Arquivos: {len(version['arquivos'])}; hashes registrados: {sum(1 for item in version['arquivos'] if item['hash_sha256'])}.")
    else:
        add("- Nenhuma versão registrada.")
    add("")
    add("## 7. Checkpoint mais recente")
    add("")
    if data["checkpoints"]:
        checkpoint = data["checkpoints"][0]
        add(f"- {checkpoint['nome']} — criado em {checkpoint['criado_em']}, vinculado à versão {checkpoint['versao']}.")
        add(f"- Manifesto: {len(checkpoint['arquivos'])} arquivo(s); hashes: {sum(1 for item in checkpoint['arquivos'] if item['hash_sha256'])}.")
        if checkpoint["ultima_verificacao"]:
            add(f"- Última verificação: {checkpoint['ultima_verificacao']['resultado_label']}.")
        else:
            add("- Ainda não verificado.")
    else:
        add("- Nenhum checkpoint registrado.")
    add("")
    add("## 8. Arquivos pertinentes")
    add("")
    linked = [item for item in data["arquivos"]["itens"] if item["cenas_associadas"]]
    shown = linked[:60] if linked else [item for item in data["arquivos"]["itens"] if item["disponivel"]][:20]
    if shown:
        for item in shown:
            scenes_text = f"; cenas: {', '.join(item['cenas_associadas'])}" if item["cenas_associadas"] else ""
            hash_text = "hash registrado" if item["hash_sha256"] else "sem hash"
            add(f"- {item['caminho_relativo']} ({item['categoria_label']}, {format_bytes(item['tamanho_bytes'])}, {'disponível' if item['disponivel'] else 'ausente'}, {hash_text}{scenes_text})")
        remaining = len(data["arquivos"]["itens"]) - len(shown)
        if remaining > 0:
            add(f"- ... e mais {remaining} arquivo(s) no inventário completo.")
    else:
        add("- Nenhum arquivo inventariado.")
    add("")
    add("## 9. Próxima ação sugerida")
    add("")
    add(f"{_one_line(data['proxima_acao']['titulo'])}.")
    add("")
    add(_one_line(data["proxima_acao"]["detalhe"]))
    add("")
    return "\n".join(lines)


def generate_report(db, project_id: int, fmt: str = "md", *, include_paths: bool = False) -> dict:
    require_project(db, project_id)
    data = build_report_data(db, project_id, include_paths=include_paths)
    fmt = (fmt or "md").lower()
    slug = slugify(data["projeto"]["nome"])
    if fmt in {"md", "markdown"}:
        return {
            "format": "markdown",
            "content": render_markdown(data),
            "filename": f"relatorio_{slug}.md",
            "mimetype": "text/markdown; charset=utf-8",
        }
    if fmt == "json":
        import json

        return {
            "format": "json",
            "content": json.dumps(data, ensure_ascii=False, indent=2),
            "filename": f"relatorio_{slug}.json",
            "mimetype": "application/json; charset=utf-8",
        }
    if fmt in {"context", "contexto", "ia"}:
        return {
            "format": "context",
            "content": render_context(data),
            "filename": f"contexto_ia_{slug}.txt",
            "mimetype": "text/plain; charset=utf-8",
        }
    from ..errors import ValidationError

    raise ValidationError("Formato inválido. Use md, json ou context.")
