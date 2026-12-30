"""Cortes em arquivos sintéticos. Não requer vídeos da máquina."""
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from app.services import inventory_service, media, scene_service


@pytest.fixture
def source(db, project_factory):
    if not shutil.which("ffmpeg") or not media.ffprobe_available():
        pytest.skip("O teste de transcodificação requer FFmpeg e FFprobe.")
    project = project_factory()
    root = Path(project["folder_path"])
    video = root / "teste de edição.mp4"
    args = [shutil.which("ffmpeg"), "-nostdin", "-v", "error"]
    for color in ("red", "green", "blue"):
        args += ["-f", "lavfi", "-i", f"color=c={color}:size=160x90:r=25:d=1"]
    args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=3",
             "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[out]",
             "-map", "[out]", "-map", "3:a", "-c:v", "libx264", "-c:a", "aac", str(video)]
    subprocess.run(args, check=True, timeout=20)
    pid = project["id"]
    inventory_service.scan_project(db, pid)
    fid = db.execute("SELECT id FROM files WHERE project_id = ?", (pid,)).fetchone()[0]
    scene = scene_service.create_scene(db, pid, {
        "code": "C01", "title": "Planos", "start_seconds": 32, "end_seconds": 35, "file_ids": [fid]
    })
    return pid, scene["id"], fid, video


def start(api, source):
    pid, sid, fid, _ = source
    url = f"/api/projects/{pid}/scenes/{sid}/cuts/{fid}"
    response = api["client"].post(url + "/prepare", headers=api["headers"], json={})
    assert response.status_code == 200, response.get_json()
    return url, response.get_json()["revision"]


def done(api, pid):
    for _ in range(250):
        job = api["client"].get(f"/api/projects/{pid}/cuts/status").get_json()["job"]
        if job["state"] not in ("queued", "running"):
            return job
        time.sleep(.08)
    pytest.fail("O corte não terminou no prazo.")


def pixel(path, when):
    return subprocess.check_output([shutil.which("ffmpeg"), "-v", "error", "-ss", str(when), "-i", str(path),
                                    "-frames:v", "1", "-vf", "scale=1:1", "-pix_fmt", "rgb24",
                                    "-f", "rawvideo", "-"], timeout=10)


@pytest.mark.parametrize("mode", ["keep", "remove"])
def test_cut_exports_without_replacing(db, api, source, mode):
    pid, sid, fid, video = source
    original = video.read_bytes()
    url, rev = start(api, source)
    with api["client"].get(url + "/preview", headers={"Range": "bytes=2-11"}) as r:
        assert r.status_code == 206 and r.data == original[2:12]
    payload = dict(mode=mode, start_ms=1000, end_ms=2000, revision=rev)
    r = api["client"].post(url, headers=api["headers"], json=payload)
    assert r.status_code == 202, r.get_json()
    job = done(api, pid)
    assert job["state"] == "done", job
    result = job["result"]
    out = video.parent / result["rel_path"]
    assert out.parent == video.parent / "Cortes JH" and video.read_bytes() == original
    assert len(list(out.parent.iterdir())) == 1
    info = media.inspect_media_file(out)
    assert info["has_audio"] and info["duration_seconds"] == pytest.approx(1 if mode == "keep" else 2, abs=.09)
    if mode == "keep":
        assert pixel(out, .5)[1] > 90
    else:
        assert pixel(out, .5)[0] > 200 and pixel(out, 1.5)[2] > 200
    scene = scene_service.get_scene_detail(db, pid, sid)
    assert set(scene["file_ids"]) == {fid, result["file_id"]}
    assert (scene["start_seconds"], scene["end_seconds"]) == (32, 35)


def test_cut_access_and_revision(api, source, project_factory):
    pid, sid, fid, video = source
    cli, headers = api["client"], api["headers"]
    url = f"/api/projects/{pid}/scenes/{sid}/cuts/{fid}"
    assert cli.get(url + "/preview").status_code == 403
    assert cli.post(url + "/prepare", json={}).status_code == 403
    other = project_factory()
    assert cli.post(f"/api/projects/{other['id']}/scenes/{sid}/cuts/{fid}/prepare",
                    headers=headers, json={}).status_code == 404
    _, rev = start(api, source)
    for a, b, mode in [(0, 3000, "remove"), (900, 800, "keep"), (True, 1200, "keep"),
                       (0, 5000, "keep"), (0, 700, "other")]:
        res = cli.post(url, headers=headers, json=dict(mode=mode, start_ms=a, end_ms=b, revision=rev))
        assert res.status_code == 400
    video.write_bytes(b"substituido no teste")
    assert cli.get(url + "/preview").status_code == 409
    assert cli.post(url, headers=headers, json=dict(mode="keep", start_ms=0, end_ms=1200, revision=rev)).status_code == 409
    assert not (video.parent / "Cortes JH").exists()


def test_cut_failure_keeps_original(api, source, monkeypatch):
    from app.services import cut_service
    pid, _, _, video = source
    original = video.read_bytes()
    url, rev = start(api, source)

    def fail(*args, **kwargs):
        raise PermissionError()

    monkeypatch.setattr(cut_service, "_encode", fail)
    res = api["client"].post(url, headers=api["headers"],
                             json=dict(mode="keep", start_ms=0, end_ms=1200, revision=rev))
    assert res.status_code == 202
    assert done(api, pid)["state"] == "error"
    assert video.read_bytes() == original and not list((video.parent / "Cortes JH").iterdir())


def test_cut_cancel_interrupts_before_publication(api, db, source, monkeypatch):
    from threading import Event
    from app.services import cut_service
    running = Event()

    def wait_for_cancel(path, output, options, progress):
        output.write(b"parcial")
        running.set()
        assert progress.cancelled.wait(6)
        progress(0, 0)

    pid, _, _, video = source
    url, rev = start(api, source)
    cli, headers = api["client"], api["headers"]
    monkeypatch.setattr(cut_service, "_encode", wait_for_cancel)
    r = cli.post(url, headers=headers, json=dict(mode="remove", start_ms=0, end_ms=900, revision=rev))
    assert r.status_code == 202 and running.wait(4)
    project = f"/api/projects/{pid}"
    job_id = r.get_json()["job"]["id"]
    assert cli.post(project + "/inventory/scan", headers=headers, json={}).status_code == 409
    assert cli.post(project + "/inventory/cancel", headers=headers, json={"job_id": job_id}).status_code == 409
    assert cli.post(project + "/cuts/cancel", headers=headers, json={"job_id": job_id}).status_code == 202
    assert done(api, pid)["state"] == "cancelled"
    assert db.execute("SELECT count(*) FROM files").fetchone()[0] == 1
    assert video.is_file() and not list((video.parent / "Cortes JH").iterdir())


def test_cut_without_tools_has_clear_message(api, source, app):
    pid, sid, fid, video = source
    app.config["FFPROBE_BINARY"] = None
    url = f"/api/projects/{pid}/scenes/{sid}/cuts/{fid}"
    r = api["client"].post(url + "/prepare", headers=api["headers"], json={})
    assert r.status_code == 400 and "FFmpeg" in r.get_json()["erro"]
    assert not (video.parent / "Cortes JH").exists()
