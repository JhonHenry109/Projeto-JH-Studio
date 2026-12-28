"""Motor de validação determinístico baseado em regras.

Não usa modelos de linguagem, não altera arquivos e não corrige dados automaticamente.
Cada regra gera ocorrências com evidência e ação corretiva sugerida.
"""
from __future__ import annotations

import math

from ..errors import AppError
from ..models import (
    SCENE_STATUS_LABELS,
    VALIDATION_STATUS_LABELS,
    VERSION_STATUS_LABELS,
)
from ..repositories import (
    activity_repo,
    checkpoints_repo,
    files_repo,
    scenes_repo,
    sequences_repo,
    validations_repo,
    versions_repo,
)
from ..security import ensure_project_access_folder, resolve_under_root
from ..utils import format_duration, now_iso
from .inventory_service import inspect_file_against_hash
from .media import ffprobe_available
from .project_service import require_project

TOLERANCE = 0.01


def _issue(
    rule_code: str,
    category: str,
    severity: str,
    title: str,
    description: str,
    *,
    evidence: str = "",
    entity_type: str = "",
    entity_id: int | None = None,
    entity_label: str = "",
    suggested_action: str = "",
) -> dict:
    return {
        "rule_code": rule_code,
        "category": category,
        "severity": severity,
        "title": title,
        "description": description,
        "evidence": evidence,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "entity_label": entity_label,
        "suggested_action": suggested_action,
    }


def _check(key: str, label: str, state: str, findings: int = 0, note: str = "") -> dict:
    state_labels = {"verificado": "Verificado", "sem_dados": "Sem dados", "nao_verificado": "Não verificado"}
    return {"key": key, "label": label, "state": state, "state_label": state_labels[state], "findings": findings, "note": note}


def _valid_interval(scene: dict) -> tuple[float, float] | None:
    try:
        start = float(scene["start_seconds"])
        end = float(scene["end_seconds"])
    except (TypeError, ValueError, KeyError):
        return None
    if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
        return None
    return start, end


def _clock(seconds: float) -> str:
    return f"{format_duration(seconds)} ({seconds:g}s)"


def validate_project(db, project_id: int) -> dict:
    project = require_project(db, project_id)
    scenes = scenes_repo.all_scenes(db, project_id)
    files = files_repo.all_files_raw(db, project_id)
    sequences = sequences_repo.list_sequences(db, project_id)
    version_files = versions_repo.all_version_files(db, project_id)
    checkpoint_files = checkpoints_repo.all_checkpoint_files(db, project_id)
    checkpoints_exist = bool(checkpoints_repo.list_checkpoints(db, project_id))
    issues: list[dict] = []
    checks: list[dict] = []
    file_by_id = {int(file["id"]): file for file in files}

    folder = project.get("folder_path")
    root = None
    folder_error = "Pasta do projeto não configurada."
    if folder:
        try:
            root = ensure_project_access_folder(project)
        except AppError as exc:
            folder_error = exc.message

    # 1. Pasta e arquivos ausentes
    live_exists: dict[str, bool] = {}
    folder_issue_added = False
    if files and not root:
        folder_issue_added = True
        issues.append(
            _issue(
                "project_folder_unavailable", "projeto", "erro",
                "Pasta do projeto indisponível",
                f"Não foi possível verificar os arquivos inventariados. {folder_error}",
                evidence=f"Pasta configurada: {folder or '(não informada)'}",
                entity_type="project", entity_id=project_id, entity_label=project["name"],
                suggested_action="Edite o projeto e informe uma pasta existente. Depois atualize o inventário.",
            )
        )
    missing_findings = 0
    missing_state = "sem_dados"
    missing_note = "Nenhum arquivo inventariado."
    if files:
        if not root:
            missing_state = "nao_verificado"
            missing_note = folder_error
        else:
            missing_state = "verificado"
            missing_note = f"{len(files)} arquivo(s) do inventário conferido(s) no disco."
            for file in files:
                rel_path = file["rel_path"]
                exists = False
                invalid_path = False
                try:
                    exists = resolve_under_root(root, rel_path).is_file()
                except AppError:
                    invalid_path = True
                live_exists[rel_path] = exists
                if not exists:
                    missing_findings += 1
                    detail = "O caminho registrado escapa da pasta autorizada." if invalid_path else "O arquivo não foi encontrado na pasta do projeto."
                    issues.append(
                        _issue(
                            "missing_file", "arquivos", "erro",
                            "Arquivo ausente",
                            f"{detail} O registro continua no inventário para preservar o histórico.",
                            evidence=f"Arquivo: {rel_path}\nCategoria: {file['category']}\nDisponível no último inventário: {'sim' if file['available'] else 'não'}",
                            entity_type="file", entity_id=int(file["id"]), entity_label=rel_path,
                            suggested_action="Restabeleça o arquivo no caminho indicado ou atualize o inventário se a remoção foi intencional.",
                        )
                    )
    checks.append(_check("arquivos_ausentes", "Arquivos ausentes", missing_state, missing_findings, missing_note))

    # 2. Hashes registrados: inventário, versões e checkpoints
    hash_sources: list[dict] = []
    for file in files:
        if file.get("sha256"):
            hash_sources.append(
                {
                    "rel_path": file["rel_path"], "sha256": file["sha256"], "source": "inventário",
                    "entity_type": "file", "entity_id": int(file["id"]), "entity_label": file["rel_path"],
                    "size_bytes": file.get("hash_size_bytes"), "mtime": file.get("hash_mtime"),
                }
            )
    for entry in version_files:
        if entry.get("sha256"):
            hash_sources.append(
                {
                    "rel_path": entry["rel_path"], "sha256": entry["sha256"], "source": f"versão {entry['version_name']}",
                    "entity_type": "version", "entity_id": int(entry["version_id"]),
                    "entity_label": f"Versão {entry['version_name']} · {entry['rel_path']}",
                }
            )
    for entry in checkpoint_files:
        if entry.get("sha256"):
            hash_sources.append(
                {
                    "rel_path": entry["rel_path"], "sha256": entry["sha256"], "source": f"checkpoint {entry['checkpoint_name']}",
                    "entity_type": "checkpoint", "entity_id": int(entry["checkpoint_id"]),
                    "entity_label": f"Checkpoint {entry['checkpoint_name']} · {entry['rel_path']}",
                }
            )
    hash_cache: dict[str, str] = {}
    hash_findings = 0
    if not hash_sources:
        hash_state, hash_note = "sem_dados", "Nenhum hash SHA-256 registrado. Registre hashes em Arquivos ou ao criar versões/checkpoints."
    elif not root:
        hash_state, hash_note = "nao_verificado", folder_error
    else:
        hash_state, hash_note = "verificado", f"{len(hash_sources)} registro(s) de hash conferido(s)."
        for source in hash_sources:
            outcome = inspect_file_against_hash(
                root,
                source["rel_path"],
                source["sha256"],
                size_bytes=source.get("size_bytes"),
                mtime=source.get("mtime"),
                cache=hash_cache,
            )
            if outcome["state"] == "alterado":
                hash_findings += 1
                issues.append(
                    _issue(
                        "file_hash_mismatch", "hashes", "erro",
                        "Arquivo modificado após registro de hash",
                        f"O conteúdo atual de {source['rel_path']} não corresponde ao SHA-256 registrado em {source['source']}.",
                        evidence=(
                            f"Arquivo: {source['rel_path']}\n"
                            f"Registro: {source['source']}\n"
                            f"SHA-256 registrado: {source['sha256']}\n"
                            f"SHA-256 atual: {outcome.get('sha256_atual') or 'indisponível'}"
                        ),
                        entity_type=source["entity_type"], entity_id=source["entity_id"], entity_label=source["entity_label"],
                        suggested_action="Restaure o conteúdo original ou registre uma nova versão/checkpoint. Não sobrescreva o registro antigo.",
                    )
                )
            elif outcome["state"] in {"ausente", "caminho_invalido", "sem_pasta"}:
                # Ausências já são tratadas nas regras de arquivos e checkpoints.
                continue
    checks.append(_check("hashes", "Hashes SHA-256", hash_state, hash_findings, hash_note))

    # 3. Conteúdo duplicado entre arquivos do inventário
    duplicate_findings = 0
    groups: dict[str, list[dict]] = {}
    for file in files:
        if not file.get("sha256") or not file["available"]:
            continue
        if root is not None and not live_exists.get(file["rel_path"], False):
            continue
        groups.setdefault(file["sha256"], []).append(file)
    hashed_available = sum(len(group) for group in groups.values())
    if hashed_available < 2:
        dup_state, dup_note = "sem_dados", "São necessários ao menos dois arquivos disponíveis com hash para comparar conteúdos."
    elif not root:
        dup_state, dup_note = "nao_verificado", folder_error
    else:
        dup_state, dup_note = "verificado", f"{hashed_available} arquivo(s) com hash comparado(s)."
        for digest, group in groups.items():
            if len(group) < 2:
                continue
            duplicate_findings += 1
            labels = [item["rel_path"] for item in group]
            issues.append(
                _issue(
                    "duplicate_files", "duplicatas", "aviso",
                    "Arquivos com conteúdo duplicado",
                    f"{len(group)} arquivos do inventário possuem exatamente o mesmo conteúdo (mesmo SHA-256).",
                    evidence=f"SHA-256: {digest}\n" + "\n".join(f"Arquivo: {label}" for label in labels),
                    entity_type="file", entity_id=int(group[0]["id"]), entity_label=labels[0],
                    suggested_action="Confirme se a duplicata é intencional. Se não for, mantenha apenas uma cópia e atualize as associações.",
                )
            )
    checks.append(_check("duplicatas", "Conteúdo duplicado", dup_state, duplicate_findings, dup_note))

    # 4. Intervalos inválidos
    invalid_scene_ids: set[int] = set()
    interval_findings = 0
    if not scenes:
        interval_state, interval_note = "sem_dados", "Nenhuma cena cadastrada."
    else:
        interval_state, interval_note = "verificado", f"{len(scenes)} cena(s) conferida(s)."
        for scene in scenes:
            if _valid_interval(scene) is None:
                invalid_scene_ids.add(int(scene["id"]))
                interval_findings += 1
                issues.append(
                    _issue(
                        "invalid_scene_interval", "cenas", "erro",
                        "Cena com intervalo inválido",
                        f"O intervalo da cena {scene['code']} não é válido: o início deve ser maior ou igual a zero e o fim deve ser maior que o início.",
                        evidence=(
                            f"Cena: {scene['code']} — {scene['title']}\n"
                            f"Início: {_clock(float(scene['start_seconds']))}\n"
                            f"Fim: {_clock(float(scene['end_seconds']))}\n"
                            f"Duração calculada: {scene['duration_seconds']:g}s"
                        ),
                        entity_type="scene", entity_id=int(scene["id"]), entity_label=scene["code"],
                        suggested_action="Edite a cena e corrija os tempos inicial e final.",
                    )
                )
    checks.append(_check("intervalos", "Intervalos das cenas", interval_state, interval_findings, interval_note))

    # 5. Sobreposições e lacunas somente em sequências com cobertura contínua
    coverage_findings = 0
    continuous_with_scenes = 0
    coverage_state = "sem_dados"
    coverage_note = "Nenhuma sequência com cobertura contínua configurada. Pausas e sobreposições não são avaliadas."
    for sequence in sequences:
        if not sequence["continuous"]:
            continue
        seq_scenes = [
            scene for scene in scenes
            if scene["chapter"] == sequence["name"] and int(scene["id"]) not in invalid_scene_ids and _valid_interval(scene)
        ]
        if not seq_scenes:
            continue
        continuous_with_scenes += 1
        coverage_state = "verificado"
        coverage_note = f"{continuous_with_scenes} sequência(s) contínua(s) avaliada(s); as demais não geram alertas de cobertura."
        ordered = sorted(seq_scenes, key=lambda item: (float(item["start_seconds"]), float(item["end_seconds"]), item["code"]))
        for previous, current in zip(ordered, ordered[1:]):
            prev_start, prev_end = _valid_interval(previous)  # type: ignore[misc]
            cur_start, cur_end = _valid_interval(current)  # type: ignore[misc]
            overlap = prev_end - cur_start
            if overlap > TOLERANCE:
                if sequence["allow_overlaps"]:
                    continue
                coverage_findings += 1
                issues.append(
                    _issue(
                        "scene_overlap", "cenas", "erro",
                        "Sobreposição indevida entre cenas",
                        f"As cenas {previous['code']} e {current['code']} se sobrepõem em {overlap:.3f}s na sequência contínua \"{sequence['name']}\", que não permite sobreposições.",
                        evidence=(
                            f"Sequência: {sequence['name']} (cobertura contínua, sobreposições não permitidas)\n"
                            f"{previous['code']}: {_clock(prev_start)} → {_clock(prev_end)}\n"
                            f"{current['code']}: {_clock(cur_start)} → {_clock(cur_end)}\n"
                            f"Sobreposição: {overlap:.3f}s"
                        ),
                        entity_type="scene", entity_id=int(current["id"]), entity_label=current["code"],
                        suggested_action="Ajuste o início/fim de uma das cenas ou permita sobreposições na sequência, se forem intencionais.",
                    )
                )
            gap = cur_start - prev_end
            if gap > TOLERANCE:
                coverage_findings += 1
                issues.append(
                    _issue(
                        "sequence_gap", "cenas", "aviso",
                        "Lacuna entre cenas de sequência contínua",
                        f"Há uma lacuna de {gap:.3f}s entre {previous['code']} e {current['code']} na sequência contínua \"{sequence['name']}\".",
                        evidence=(
                            f"Sequência: {sequence['name']} (cobertura contínua)\n"
                            f"Fim de {previous['code']}: {_clock(prev_end)}\n"
                            f"Início de {current['code']}: {_clock(cur_start)}\n"
                            f"Lacuna: {gap:.3f}s"
                        ),
                        entity_type="scene", entity_id=int(current["id"]), entity_label=current["code"],
                        suggested_action="Preencha a lacuna, ajuste os intervalos ou desative a cobertura contínua se a pausa for intencional.",
                    )
                )
    checks.append(_check("sobreposicoes_lacunas", "Sobreposições e lacunas", coverage_state, coverage_findings, coverage_note))

    # 6. Cenas além da duração planejada
    planned = project.get("planned_duration_seconds")
    beyond_findings = 0
    if not planned or planned <= 0:
        duration_state, duration_note = "sem_dados", "Duração planejada não informada."
    elif not scenes:
        duration_state, duration_note = "sem_dados", "Nenhuma cena cadastrada."
    else:
        duration_state, duration_note = "verificado", f"Duração planejada: {_clock(float(planned))}."
        for scene in scenes:
            interval = _valid_interval(scene)
            if not interval:
                continue
            _, end = interval
            if end > float(planned) + TOLERANCE:
                beyond_findings += 1
                excess = end - float(planned)
                issues.append(
                    _issue(
                        "scene_beyond_planned", "cenas", "erro",
                        "Cena além da duração planejada",
                        f"A cena {scene['code']} termina {excess:.3f}s depois da duração planejada do projeto.",
                        evidence=(
                            f"Cena: {scene['code']} — {scene['title']}\n"
                            f"Fim da cena: {_clock(end)}\n"
                            f"Duração planejada: {_clock(float(planned))}\n"
                            f"Excesso: {excess:.3f}s"
                        ),
                        entity_type="scene", entity_id=int(scene["id"]), entity_label=scene["code"],
                        suggested_action="Ajuste o intervalo da cena ou revise a duração planejada do projeto.",
                    )
                )
    checks.append(_check("duracao_prevista", "Duração planejada", duration_state, beyond_findings, duration_note))

    # 7. Cenas concluídas sem arquivos associados
    done_findings = 0
    if not scenes:
        done_state, done_note = "sem_dados", "Nenhuma cena cadastrada."
    else:
        done_state, done_note = "verificado", "Cenas concluídas conferidas contra as associações do inventário."
        for scene in scenes:
            if scene["status"] == "concluida" and int(scene["file_count"]) == 0:
                done_findings += 1
                issues.append(
                    _issue(
                        "completed_scene_without_files", "cenas", "erro",
                        "Cena concluída sem arquivos associados",
                        f"A cena {scene['code']} está marcada como concluída, mas não possui nenhum arquivo do inventário associado.",
                        evidence=f"Cena: {scene['code']} — {scene['title']}\nEstado: {SCENE_STATUS_LABELS.get(scene['status'], scene['status'])}\nArquivos associados: 0",
                        entity_type="scene", entity_id=int(scene["id"]), entity_label=scene["code"],
                        suggested_action="Associe o arquivo final da cena ou altere o estado da cena.",
                    )
                )
    checks.append(_check("cenas_concluidas", "Cenas concluídas com arquivos", done_state, done_findings, done_note))

    # 8. Checkpoints com referências ausentes
    checkpoint_findings = 0
    if not checkpoint_files:
        cp_state = "sem_dados" if not checkpoints_exist else "verificado"
        cp_note = "Nenhum checkpoint registrado." if not checkpoints_exist else "Checkpoints registrados sem arquivos no manifesto."
    else:
        cp_state, cp_note = "verificado", f"{len(checkpoint_files)} referência(s) de checkpoint conferida(s)."
        for entry in checkpoint_files:
            exists = False
            if root:
                try:
                    exists = resolve_under_root(root, entry["rel_path"]).is_file()
                except AppError:
                    exists = False
            if not exists:
                checkpoint_findings += 1
                issues.append(
                    _issue(
                        "checkpoint_missing_file", "checkpoints", "erro",
                        "Checkpoint com referência ausente",
                        f"O checkpoint \"{entry['checkpoint_name']}\" referencia um arquivo que não está disponível na pasta do projeto.",
                        evidence=(
                            f"Checkpoint: {entry['checkpoint_name']}\n"
                            f"Arquivo: {entry['rel_path']}\n"
                            f"Hash registrado: {entry.get('sha256') or 'nenhum'}\n"
                            f"Pasta do projeto: {root or folder_error}"
                        ),
                        entity_type="checkpoint", entity_id=int(entry["checkpoint_id"]), entity_label=entry["checkpoint_name"],
                        suggested_action="Restabeleça o arquivo no caminho indicado ou registre um novo checkpoint. O JH Studio não faz backup automático.",
                    )
                )
    checks.append(_check("checkpoints", "Referências dos checkpoints", cp_state, checkpoint_findings, cp_note))

    # 9. Compatibilidade de FPS dos vídeos associados às cenas
    media_findings = 0
    project_fps = project.get("fps")
    links = db.execute(
        """
        SELECT sf.file_id, s.code AS scene_code
        FROM scene_files sf JOIN scenes s ON s.id = sf.scene_id
        WHERE s.project_id = ? ORDER BY s.code
        """,
        (project_id,),
    ).fetchall()
    linked_videos: dict[int, dict] = {}
    for link in links:
        file = file_by_id.get(int(link["file_id"]))
        if not file or file["category"] != "video":
            continue
        entry = linked_videos.setdefault(int(file["id"]), {"file": file, "scenes": []})
        if link["scene_code"] not in entry["scenes"]:
            entry["scenes"].append(link["scene_code"])
    if not project_fps:
        media_state, media_note = "sem_dados", "FPS do projeto não informado."
    elif not ffprobe_available():
        media_state, media_note = "nao_verificado", "FFprobe indisponível. O FPS dos vídeos não foi verificado."
    elif not linked_videos:
        media_state, media_note = "sem_dados", "Nenhum vídeo do inventário está associado a cenas."
    else:
        with_fps = [entry for entry in linked_videos.values() if entry["file"].get("fps") is not None]
        if not with_fps:
            media_state, media_note = "sem_dados", "Os vídeos associados ainda não têm FPS medido. Atualize o inventário ou inspecione os arquivos."
        else:
            media_state = "verificado"
            without_fps = len(linked_videos) - len(with_fps)
            media_note = f"{len(with_fps)} vídeo(s) associado(s) comparado(s) com {project_fps} fps do projeto."
            if without_fps:
                media_note += f" {without_fps} vídeo(s) sem metadados de FPS não foram verificados."
            for entry in with_fps:
                file = entry["file"]
                measured = float(file["fps"])
                if abs(measured - float(project_fps)) > 0.05:
                    media_findings += 1
                    issues.append(
                        _issue(
                            "media_fps_mismatch", "midia", "aviso",
                            "Vídeo com FPS diferente do projeto",
                            f"O vídeo {file['rel_path']} está a {measured:g} fps, mas o projeto espera {project_fps} fps.",
                            evidence=(
                                f"Arquivo: {file['rel_path']}\n"
                                f"Cenas associadas: {', '.join(entry['scenes'])}\n"
                                f"FPS do arquivo: {measured:g}\n"
                                f"FPS do projeto: {project_fps}"
                            ),
                            entity_type="file", entity_id=int(file["id"]), entity_label=file["rel_path"],
                            suggested_action="Converta o vídeo para o FPS do projeto ou altere o FPS do projeto se a diferença for intencional.",
                        )
                    )
    checks.append(_check("midia", "Compatibilidade de mídia (FPS)", media_state, media_findings, media_note))

    errors = sum(1 for issue in issues if issue["severity"] == "erro")
    warnings = sum(1 for issue in issues if issue["severity"] == "aviso")
    verified_checks = sum(1 for item in checks if item["state"] == "verificado")
    not_verified = sum(1 for item in checks if item["state"] == "nao_verificado")
    if errors:
        status = "erro"
    elif warnings:
        status = "aviso"
    elif verified_checks == 0 or not (files or scenes or checkpoints_exist):
        status = "nao_verificado"
    else:
        status = "aprovado"
    summary = {
        "status": status,
        "status_label": VALIDATION_STATUS_LABELS[status],
        "errors": errors,
        "warnings": warnings,
        "issues_total": len(issues),
        "checks_total": len(checks),
        "checks_verified": verified_checks,
        "checks_not_verified": not_verified,
        "checks_without_data": len(checks) - verified_checks - not_verified,
        "scenes": len(scenes),
        "files": len(files),
        "checkpoints": len(checkpoints_exist and [1] or []),
        "hashes_checked": len(hash_sources),
    }
    ran_at = now_iso()
    validation_id = validations_repo.create_validation(db, project_id, ran_at, status, summary, checks, issues)
    activity_repo.log(
        db, project_id, "validacao",
        f"Validação executada: {summary['status_label']} ({errors} erro(s), {warnings} aviso(s)).",
        {"validation_id": validation_id, "status": status},
    )
    db.commit()
    return validations_repo.get_validation(db, project_id, validation_id)


def list_validations(db, project_id: int) -> list[dict]:
    require_project(db, project_id)
    return validations_repo.list_validations(db, project_id)


def latest_validation(db, project_id: int) -> dict | None:
    require_project(db, project_id)
    return validations_repo.latest_validation(db, project_id)


def get_validation(db, project_id: int, validation_id: int) -> dict:
    require_project(db, project_id)
    validation = validations_repo.get_validation(db, project_id, validation_id)
    if not validation:
        from ..errors import NotFoundError

        raise NotFoundError("Execução de validação não encontrada neste projeto.")
    return validation
