"""Regressões da edição de montagem. Somente projetos e pastas temporárias."""
import json
import os
import threading
import time
from pathlib import Path

import pytest
from app import desktop_support
from app.database import get_db, init_db
from app.errors import AppError
from app.security import resolve_under_root, safe_rel_path, validate_project_folder
from app.services import inventory_service, media, preferences, script_service


def test_local_request_boundary(client, csrf):
    assert client.get("/api/health", headers={"Host": "example.invalid"}).status_code == 403
    assert client.get("/api/projects", headers={"Origin": "https://example.invalid"}).status_code == 403
    assert client.get("/api/dashboard", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.get("/").headers["Cache-Control"] == "no-store"
    assert client.patch("/api/preferences", json={"motion": "full"}).status_code == 403
    assert client.patch("/api/preferences", headers={"X-CSRF-Token":csrf}, json={"motion":"full"}).status_code == 200


@pytest.mark.parametrize("path",["../fora", "D:arquivo", "pasta/CON.txt", "plano.mp4:dados", "pasta?/a", "pasta./a", "x\x00y"])
def test_caminho_local(path):
    with pytest.raises(AppError):
        safe_rel_path(path)


def test_limites_pasta(tmp_path):
    with pytest.raises(AppError):
        validate_project_folder("//example.invalid/producao")
    with pytest.raises(AppError):
        validate_project_folder(str(tmp_path.anchor))
    original=tmp_path/"registro"
    original.write_text("conteúdo",encoding="utf-8")
    copia=tmp_path/"outro"
    copia.hardlink_to(original)
    with pytest.raises(AppError):
        resolve_under_root(tmp_path,"outro")
    assert original.read_text(encoding="utf-8")=="conteúdo"


def test_config_recovery(app, db, project_factory, monkeypatch):
    p=project_factory()
    preferences.save_view({"project":p["id"],"rail":"folded"})
    previous=preferences.read_view()
    def deny(*args):
        raise PermissionError()
    with monkeypatch.context() as patch:
        patch.setattr(os,"replace",deny)
        with pytest.raises(AppError):
            preferences.save_view({"rail":"open"})
    assert preferences.read_view()==previous
    init_db(app)
    assert db.execute("SELECT name FROM projects WHERE id=?",(p["id"],)).fetchone()[0]==p["name"]
    Path(app.config["DATABASE"]).with_suffix(".view.json").write_text("{")
    assert preferences.read_view()=={}
    with pytest.raises(AppError):
        preferences.save_view({"other":True})


def test_conteudo_invalido(api, db, project_factory):
    pid=project_factory()["id"]
    for data in [b'{"name":"\\ud800"}',b'{"name":null}',b'{"id":9223372036854775808}',b'{"name":"a\\u0000b"}']:
        r=api["client"].post("/api/projects",data=data,content_type="application/json",headers=api["headers"])
        assert r.status_code==400
    for blob in [b"\0a",b"No time assigned"]:
        with pytest.raises(AppError):
            script_service.import_script(db,pid,"corte.srt",blob)


def test_cancelar_sem_gravacao_parcial(app, db, api, project_factory, write_file, monkeypatch):
    p=project_factory()
    f=write_file(p["folder_path"],"registro.txt",b"original")
    in_transaction=threading.Event()
    release=threading.Event()
    original=inventory_service.files_repo.insert_inventory_file
    def insert(*args):
        value=original(*args)
        in_transaction.set()
        assert release.wait(8)
        return value
    monkeypatch.setattr(inventory_service.files_repo,"insert_inventory_file",insert)
    base=f"/api/projects/{p['id']}/inventory"
    cli=api["client"]
    headers=api["headers"]
    try:
        job=cli.post(base+"/scan",json={},headers=headers).get_json()["job"]
        assert in_transaction.wait(6)
        assert cli.post(base+"/scan",json={},headers=headers).status_code==409
        assert cli.post(base+"/cancel",json={"job_id":job["id"]},headers=headers).status_code==202
    finally:
        release.set()
    for _ in range(100):
        job=cli.get(base+"/status").get_json()["job"]
        if job["state"]=="cancelled":
            break
        time.sleep(.02)
    assert job["state"]=="cancelled"
    assert db.execute("SELECT count(*) FROM files").fetchone()[0]==0
    assert f.read_bytes()==b"original"


def test_metadata_read_failure(tmp_path, monkeypatch):
    p=tmp_path/"amostra.mp4"
    p.write_bytes(b"amostra sintetica")
    monkeypatch.setattr(media,"_resolve_binary",lambda _: "ffprobe")
    def run(command,**kwargs):
        assert not kwargs["shell"]
        assert kwargs["stdin"].name==str(p)
        assert command[command.index("-protocol_whitelist")+1]=="fd"
        assert command[-1]=="fd:"
        assert "FFREPORT" not in kwargs["env"]
        raise PermissionError()
    monkeypatch.setattr(media.subprocess,"run",run)
    assert media.inspect_media_file(p) is None


def test_registro_reconstroi_endereco(tmp_path,monkeypatch):
    record=desktop_support.write_registry(tmp_path,5002)
    record["url"]="https://example.invalid"
    desktop_support.registry_path(tmp_path).write_text(json.dumps(record))
    monkeypatch.setattr(desktop_support,"probe_jh_studio",lambda *args,**kwargs:True)
    assert desktop_support.find_existing_url(tmp_path)=="http://127.0.0.1:5002"
