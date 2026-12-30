"""Operações em segundo plano com estado de progresso em memória."""
from __future__ import annotations

import logging
import threading
import uuid

from ..errors import AppError, ConflictError
from ..utils import now_iso

logger = logging.getLogger(__name__)


class Cancelled(Exception):
    """Interrupção cooperativa antes de confirmar a transação."""


class Job:
    def __init__(self, job_id: str, project_id: int, kind: str, scope: str, seq: int):
        self.id = job_id
        self.project_id = project_id
        self.kind = kind
        self.scope = scope
        self.seq = seq
        self.state = "queued"
        self.processed = 0
        self.total = 0
        self.message = "Operação na fila."
        self.result = None
        self.cancelled = threading.Event()
        self.finished = threading.Event()
        self.accepting = True
        self.error = None
        self.created_at = now_iso()
        self.started_at = None
        self.finished_at = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "kind": self.kind,
            "scope": self.scope,
            "state": self.state,
            "processed": self.processed,
            "total": self.total,
            "can_cancel": self.accepting and not self.cancelled.is_set() and self.state in {"running","queued"},
            "percent": round(self.processed / self.total * 100, 1) if self.total else None,
            "message": self.message,
            "result": self.result,
            "error": self.error,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }


class JobManager:
    """Guarda o estado das operações. O estado não sobrevive a um reinício do servidor.

    Ao reiniciar, o inventário e os hashes já gravados no SQLite continuam válidos.
    """

    def __init__(self, max_jobs: int = 120):
        self._lock = threading.Lock()
        self._jobs: dict[str, Job] = {}
        self._order: list[str] = []
        self._seq = 0
        self._max_jobs = max_jobs

    def start(self, project_id: int, kind: str, scope: str, target, app) -> dict:
        with self._lock:
            for job in self._jobs.values():
                same_resource = job.scope == scope or {job.scope, scope} == {"inventory", "cuts"}
                if job.project_id == project_id and same_resource and job.state in {"queued", "running"}:
                    raise ConflictError("Já existe uma operação em andamento para este projeto. Aguarde a conclusão.")
            if sum(j.state in {"queued", "running"} for j in self._jobs.values()) >= min(3, self._max_jobs):
                raise ConflictError("Há operações em andamento. Aguarde uma conclusão.")
            self._seq += 1
            job_id = uuid.uuid4().hex[:12]
            job = Job(job_id, project_id, kind, scope, self._seq)
            self._jobs[job_id] = job
            self._order.append(job_id)
            while len(self._order) > self._max_jobs:
                old = next(key for key in self._order if self._jobs[key].state not in {"queued", "running"})
                self._order.remove(old)
                self._jobs.pop(old, None)
        thread = threading.Thread(target=self._run, args=(job, target, app), name=f"jh-job-{job_id}", daemon=True)
        thread.start()
        return job.to_dict()

    def stop_cuts(self):
        """No fechamento normal, interrompe o codificador e aguarda a limpeza."""
        with self._lock:
            jobs = [job for job in self._jobs.values()
                    if job.scope == "cuts" and job.state in {"queued", "running"}]
            for job in jobs:
                if job.accepting:
                    job.cancelled.set()
        for job in jobs:
            job.finished.wait(timeout=5)

    def cancel(self, project_id, job_id, *, scope="inventory"):
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or job.project_id != project_id or job.scope != scope:
                raise ConflictError("Operação não encontrada para o projeto.")
            if not job.accepting or job.state not in {"queued", "running"}:
                raise ConflictError("A operação já chegou à gravação ou terminou.")
            job.cancelled.set()
            job.message = "Cancelamento solicitado. Aguardando o fim da leitura atual."
            return job.to_dict()

    def _run(self, job: Job, target, app) -> None:
        with app.app_context():
            with self._lock:
                job.state = "running"
                job.started_at = now_iso()
                job.message = "Operação iniciada."
            try:
                def progress(processed: int, total: int, message: str = "") -> None:
                    with self._lock:
                        if job.cancelled.is_set():
                            raise Cancelled()
                        job.processed = int(processed)
                        job.total = int(total)
                        if message:
                            job.message = message

                def commit_point():
                    with self._lock:
                        if job.cancelled.is_set():
                            raise Cancelled()
                        job.accepting = False

                progress.commit_point = commit_point
                progress.cancelled = job.cancelled
                result = target(progress)
                with self._lock:
                    job.result = result
                    job.state = "done"
                    job.finished_at = now_iso()
                    job.message = "Operação concluída."
                    if job.total:
                        job.processed = job.total
            except Cancelled:
                from ..database import get_db
                get_db().rollback()
                with self._lock:
                    job.state = "cancelled"
                    job.message = ("Corte cancelado. Original preservado." if job.scope == "cuts"
                                   else "Operação cancelada. Alterações do inventário descartadas.")
                    job.finished_at = now_iso()
            except AppError as exc:
                with self._lock:
                    job.state = "error"
                    job.error = exc.message
                    job.message = "Operação não concluída."
                    job.finished_at = now_iso()
            except Exception:  # pragma: no cover - proteção de thread
                logger.error("Falha na operação em segundo plano %s", job.kind)
                with self._lock:
                    job.state = "error"
                    job.error = "Falha inesperada durante a operação. Consulte o terminal."
                    job.message = "Operação não concluída."
                    job.finished_at = now_iso()
            finally:
                job.finished.set()

    def get(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return job.to_dict() if job else None

    def latest(self, project_id: int, scope: str | None = None) -> dict | None:
        best = None
        with self._lock:
            for job in self._jobs.values():
                if job.project_id != project_id:
                    continue
                if scope is not None and job.scope != scope:
                    continue
                if best is None or job.seq > best.seq:
                    best = job
            return best.to_dict() if best else None
