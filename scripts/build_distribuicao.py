"""Compila e monta a distribuição portátil Windows x64 do JH Studio.

Uso (ambiente de build):
    .venv\\Scripts\\python.exe scripts\\build_distribuicao.py

Pré-requisitos: .venv com requirements-build.txt instalado.
Gera:
    DISTRIBUICAO/1.3.0/JH-Studio/                       (one-folder PyInstaller + LEIA-ME + LICENCAS)
    DISTRIBUICAO/1.3.0/JH-Studio-v1.3.0-Windows-x64.zip
    DISTRIBUICAO/1.3.0/manifesto_distribuicao.json
    DISTRIBUICAO/1.3.0/SHA256SUMS.txt

O script não instala nada, não publica e não assina sem certificado informado.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import APP_VERSION  # noqa: E402

VERSION_LABEL = "v1.3.0"
ZIP_NAME = f"JH-Studio-{VERSION_LABEL}-Windows-x64.zip"
DIST_DIR = ROOT / "DISTRIBUICAO" / APP_VERSION
BUILD_DIR = ROOT / "build" / APP_VERSION
PYINSTALLER_DIST = BUILD_DIR / "pyinstaller-dist"
PYINSTALLER_WORK = BUILD_DIR / "pyinstaller-work"
BUNDLE_NAME = "JH-Studio"
FIXED_ZIP_DATE = (2026, 12, 26, 0, 0, 0)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_pyinstaller() -> None:
    spec = ROOT / "packaging" / "JH-Studio.spec"
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--distpath",
        str(PYINSTALLER_DIST),
        "--workpath",
        str(PYINSTALLER_WORK),
        str(spec),
    ]
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    log_path = BUILD_DIR / "pyinstaller.log"
    print("Executando PyInstaller (one-folder, sem console)...")
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        assert process.stdout is not None
        tail: list[str] = []
        for line in process.stdout:
            log.write(line)
            tail.append(line.rstrip())
            if len(tail) > 12:
                tail.pop(0)
        code = process.wait()
    if code != 0:
        print("\n".join(tail))
        raise SystemExit(f"PyInstaller falhou (código {code}). Consulte {log_path}")
    print(f"PyInstaller concluído. Log: {log_path.relative_to(ROOT)}")


def copy_clean(source: Path, destination: Path) -> None:
    if destination.exists():
        if destination.resolve() != destination or not destination.is_relative_to(DIST_DIR):
            raise SystemExit("Destino inesperado para a montagem.")
        raise SystemExit("Esta montagem já existe. Preserve a pasta da versão antes de recompilar.")
    shutil.copytree(source, destination)


def assemble_tree(signed: bool, signature_status: str) -> Path:
    built = PYINSTALLER_DIST / BUNDLE_NAME
    if not (built / "JH-Studio.exe").is_file():
        raise SystemExit("A pasta gerada pelo PyInstaller não contém JH-Studio.exe.")
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    target = DIST_DIR / BUNDLE_NAME
    copy_clean(built, target)

    extras = ROOT / "packaging" / "extras"
    readme = extras / "LEIA-ME.txt"
    if not readme.is_file():
        raise SystemExit("LEIA-ME.txt não encontrado em packaging/extras.")
    shutil.copy2(readme, target / "LEIA-ME.txt")
    shutil.copy2(readme, DIST_DIR / "LEIA-ME.txt")

    licenses_source = ROOT / "packaging" / "licenses"
    if not (licenses_source / "COMPONENTES_E_LICENCAS.md").is_file():
        raise SystemExit("Licenças não encontradas em packaging/licenses.")
    copy_clean(licenses_source, target / "LICENCAS")
    copy_clean(licenses_source, DIST_DIR / "LICENCAS")

    info_lines = [
        "JH STUDIO — INFORMAÇÕES DA VERSÃO",
        "================================",
        f"Produto: JH Studio",
        f"Versão: {APP_VERSION} ({VERSION_LABEL})",
        "Arquitetura: Windows x64 (PE 64 bits, one-folder)",
        f"Python embutido: {platform.python_version()}",
        f"Empacotador: PyInstaller 6.16.0",
        "Servidor local: Waitress 3.0.2 restrito a 127.0.0.1",
        "Banco de dados: SQLite 3 (via Python 3.12 / sqlite3)",
        "Interface: HTML5, CSS3 e JavaScript sem frameworks",
        "FFprobe/FFmpeg incluídos: não (inspeção de mídia opcional, ver LICENCAS)",
        f"Assinatura Authenticode: {signature_status}",
        f"Compilado em (UTC): {utc_now()}",
        "",
        "Dados do usuário: %LOCALAPPDATA%\\JHStudio",
        "Distribuição portátil oficial do JH Studio.",
    ]
    if signed:
        info_lines.append("Certificado: informado no momento do build; consulte o relatório de assinatura.")
    else:
        info_lines.append("Certificado público: não disponível nesta build; executável NÃO assinado.")
    info_text = "\n".join(info_lines) + "\n"
    (target / "INFORMACOES_DA_VERSAO.txt").write_text(info_text, encoding="utf-8")
    (DIST_DIR / "INFORMACOES_DA_VERSAO.txt").write_text(info_text, encoding="utf-8")
    return target


def create_zip(target: Path) -> Path:
    zip_path = DIST_DIR / ZIP_NAME
    temporary = zip_path.with_suffix(".zip.tmp")
    files = sorted(path for path in target.rglob("*") if path.is_file())
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            relative = Path(BUNDLE_NAME) / path.relative_to(target)
            info = zipfile.ZipInfo(relative.as_posix(), date_time=FIXED_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.flag_bits |= 0x800  # nomes UTF-8 (pastas/arquivos com acento)
            with path.open("rb") as source, archive.open(info, "w") as destination:
                shutil.copyfileobj(source, destination, length=1024 * 1024)
    os.replace(temporary, zip_path)
    return zip_path


def collect_distribution_hashes(target: Path) -> list[dict]:
    entries = []
    for path in sorted(target.rglob("*")):
        if path.is_file():
            entries.append(
                {
                    "caminho": path.relative_to(DIST_DIR).as_posix(),
                    "tamanho_bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                }
            )
    return entries


def write_manifest(target: Path, zip_path: Path, signed: bool, signature_status: str, signer: str | None) -> dict:
    exe = target / "JH-Studio.exe"
    zip_sha = sha256_file(zip_path)
    exe_sha = sha256_file(exe)
    size_tree = sum(p.stat().st_size for p in target.rglob("*") if p.is_file())
    manifest = {
        "produto": "JH Studio",
        "versao": APP_VERSION,
        "rotulo_release": VERSION_LABEL,
        "arquitetura": "Windows x64",
        "data_compilacao_utc": utc_now(),
        "gerado_por": "scripts/build_distribuicao.py",
        "python_build": platform.python_version(),
        "sistema_build": platform.platform(),
        "ferramentas": {
            "pyinstaller": "6.16.0",
            "waitress": "3.0.2",
            "flask": "3.1.3",
            "pillow_build_only": "13.0.0",
        },
        "dependencias_incluidas": [
            "Python 3.12.10 (embutido)",
            "Flask 3.1.3",
            "pywebview 6.2.1", "pythonnet 3.2.1", "clr_loader 0.3.1",
            "cffi 2.1.1", "bottle 0.13.5", "proxy_tools 0.1.0",
            "typing_extensions 4.16.0", "pycparser 3.12",
            "Werkzeug 3.1.9",
            "Jinja2 3.1.6",
            "MarkupSafe 3.0.4",
            "itsdangerous 2.2.0",
            "click 8.5.1",
            "blinker 1.9.0",
            "colorama 0.4.6",
            "Waitress 3.0.2",
            "Tcl/Tk 8.6",
            "SQLite 3 (via Python)",
            "Bibliotecas nativas do Python 3.12.10 (OpenSSL 3.0.16, libffi, Expat, zlib, bzip2, liblzma, mpdecimal) e UCRT/VCRUNTIME da Microsoft",
        ],
        "nao_incluidos": [
            "FFmpeg",
            "FFprobe (opcional; binário GPLv3 de terceiros não redistribuído)",
            "Pillow (somente build)",
            "pytest",
            "Playwright",
            "PyInstaller como ferramenta",
            "banco de dados pessoal, .venv, caches e credenciais",
        ],
        "assinatura_digital": {
            "status": signature_status,
            "assinado": signed,
            "tipo_certificado": "certificado de assinatura de código fornecido no build" if signed else None,
            "signatario": signer if signed else None,
            "cadeia_confiavel_verificada": False,
            "observacao": (
                "Assinatura aplicada no build; confirme a cadeia com scripts/verificar_assinatura.ps1."
                if signed
                else "Build não assinada. Não há certificado público disponível; certificado autoassinado não foi usado."
            ),
        },
        "artefatos": {
            "zip": {"caminho": zip_path.name, "tamanho_bytes": zip_path.stat().st_size, "sha256": zip_sha},
            "executavel": {"caminho": "JH-Studio/JH-Studio.exe", "tamanho_bytes": exe.stat().st_size, "sha256": exe_sha},
            "pasta_distribuicao": {"caminho": "JH-Studio", "tamanho_bytes": size_tree, "arquivos": sum(1 for p in target.rglob("*") if p.is_file())},
        },
        "arquivos_distribuicao": collect_distribution_hashes(target),
    }
    manifest_path = DIST_DIR / "manifesto_distribuicao.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    sums = [
        f"{zip_sha}  {zip_path.name}",
        f"{exe_sha}  {BUNDLE_NAME}/JH-Studio.exe",
        f"{sha256_file(manifest_path)}  manifesto_distribuicao.json",
    ]
    # newline="\n" evita CRLF: o formato do sha256sum -c é sensível a \r no fim da linha.
    (DIST_DIR / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    return manifest


def sign_with_script(target: Path, thumbprint: str) -> str:
    script = ROOT / "scripts" / "assinar_distribuicao.ps1"
    command = [
        "powershell.exe",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
        "-Caminho",
        str(target / "JH-Studio.exe"),
        "-Thumbprint",
        thumbprint,
    ]
    completed = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if completed.stdout.strip():
        print(completed.stdout.strip())
    if completed.returncode != 0:
        print(completed.stderr.strip())
        raise SystemExit("A assinatura falhou; a distribuição não foi gerada como assinada.")
    return f"assinado (certificado {thumbprint})"


def main() -> int:
    parser = argparse.ArgumentParser(description="Compila a distribuição portátil do JH Studio.")
    parser.add_argument("--sign-thumbprint", default="", help="Thumbprint de certificado já instalado no repositório do usuário (opcional).")
    parser.add_argument("--skip-build", action="store_true", help="Reaproveita build/pyinstaller-dist existente (montagem rápida).")
    args = parser.parse_args()

    if DIST_DIR.resolve() != DIST_DIR or BUILD_DIR.resolve() != BUILD_DIR:
        raise SystemExit("Escolha destinos de build locais, sem junções.")
    if DIST_DIR.exists() and any(DIST_DIR.iterdir()):
        raise SystemExit("A pasta desta versão já contém arquivos. Preserve a montagem antes de recompilar.")
    icon = ROOT / "packaging" / "assets" / "jh_studio.ico"
    if not icon.is_file():
        subprocess.run([sys.executable, str(ROOT / "scripts" / "gerar_icone.py")], cwd=str(ROOT), check=True)

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit("PyInstaller não está instalado. Execute: .venv\\Scripts\\python.exe -m pip install -r requirements-build.txt")

    if not args.skip_build:
        run_pyinstaller()
    target = assemble_tree(False, "não assinado")
    signed = False
    signature_status = "nao_assinado"
    signer = None
    if args.sign_thumbprint:
        signature_status = sign_with_script(target, args.sign_thumbprint)
        signed = True
        signer = args.sign_thumbprint
        info_path = target / "INFORMACOES_DA_VERSAO.txt"
        info_text = info_path.read_text(encoding="utf-8").replace("Assinatura Authenticode: não assinado", f"Assinatura Authenticode: {signature_status}")
        info_path.write_text(info_text, encoding="utf-8")
        (DIST_DIR / "INFORMACOES_DA_VERSAO.txt").write_text(info_text, encoding="utf-8")

    zip_path = create_zip(target)
    manifest = write_manifest(target, zip_path, signed, signature_status, signer)
    print("Distribuição gerada:")
    print(f"  Pasta: {target} ({manifest['artefatos']['pasta_distribuicao']['tamanho_bytes']} bytes)")
    print(f"  ZIP:   {zip_path} ({manifest['artefatos']['zip']['tamanho_bytes']} bytes)")
    print(f"  EXE SHA-256: {manifest['artefatos']['executavel']['sha256']}")
    print(f"  ZIP SHA-256: {manifest['artefatos']['zip']['sha256']}")
    print(f"  Assinatura: {signature_status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
