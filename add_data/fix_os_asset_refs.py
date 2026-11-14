# -*- coding: utf-8 -*-
"""
fix_os_asset_refs.py — Script de DEV: normaliza o nome dos vetores das bases na OS
=================================================================================
Corrige, na FONTE OFICIAL (Firestore) e nos backups JSON, o campo ``file`` das
bases gravadas na OS (``limites``, ``zonas_manejo``, ``zonas_manejo_refinadas`` e
``areas_controle``) para
usar a CHAVE OFICIAL da OS no nome do arquivo.

O nome do vetor era derivado da numeração vinda do VETOR DE ORIGEM (sem a letra e,
às vezes, sem o zero à esquerda), o que deixou referências fora do padrão:

    OS 039  → ``.../39_limites.shp``    → passa a ``.../039_limites.shp``
    OS 181A → ``.../181_limites.shp``   → passa a ``.../181A_limites.shp``
    OS 181C → ``.../181_limites.shp``   → passa a ``.../181C_limites.shp``

Os ARQUIVOS em disco NÃO são renomeados: o ``OsTrackerService.asset_file_path``
localiza o vetor pelo SUFIXO do modo na pasta da OS quando o nome registrado não
existe em disco.

USO:
    python add_data/fix_os_asset_refs.py --dry-run   # só mostra o plano (nada grava)
    python add_data/fix_os_asset_refs.py             # grava (Firestore + backups JSON)

Este script é SOMENTE PARA DESENVOLVIMENTO (correção única das referências).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# O console do Windows pode estar em cp1252: força a saída UTF-8 para o script
# poder imprimir acentos/setas (o HomePlugin captura a saída como UTF-8).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from core.enum.ToolKey import ToolKey  # noqa: E402
from core.firebase.FirebaseTokenProvider import FirebaseTokenProvider  # noqa: E402
from core.firebase.CloudProjectDatabase import CloudProjectDatabase  # noqa: E402
from core.database.ProjectDatabaseStore import ProjectDatabaseStore  # noqa: E402
from utils.ProjectStructureUtil import ProjectStructureUtil  # noqa: E402

_TOOL_KEY = ToolKey.PROJECT_DATABASE.value

# Bases gravadas na OS e o sufixo do arquivo de cada uma em disco.
ASSET_SUFFIXES: Dict[str, str] = {
    "limites": "_limites",
    "zonas_manejo": "_zonas_manejo",
    "zonas_manejo_refinadas": "_zonas_manejo_refinadas",
    "areas_controle": "_areas_controle",
}


# ── Pasta-mãe ─────────────────────────────────────────────────────────

def _read_prefs_mother() -> str:
    """Lê ``ProjectStructure.mother_folder`` do arquivo de preferências (sem Qt)."""
    for path in (ROOT / "config").glob("*_preferences.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        mother = (data.get("ProjectStructure") or {}).get("mother_folder", "")
        if mother:
            return str(mother)
    return ""


def _resolve_mother(cli_value: str) -> Path:
    """Resolve a pasta-mãe: --mother → env var → preferência do ProjectStructure."""
    if cli_value:
        return Path(cli_value).expanduser()
    env_value = os.environ.get("AETHERIS_MOTHER_FOLDER", "").strip()
    if env_value:
        return Path(env_value).expanduser()
    return Path(_read_prefs_mother()).expanduser()


# ── Plano ─────────────────────────────────────────────────────────────

def _correct_rel(rel: str, os_key: str, suffix: str) -> str:
    """Caminho RELATIVO com o nome do vetor na chave oficial.

    Troca SOMENTE o nome do arquivo, preservando a pasta e o separador original
    (o banco grava com ``/`` — portável entre computadores).
    """
    text = str(rel)
    if "/" in text:
        sep = "/"
    elif "\\" in text:
        sep = "\\"
    else:
        return f"{os_key}{suffix}.shp"
    directory = text.rsplit(sep, 1)[0]
    return f"{directory}{sep}{os_key}{suffix}.shp"


def _plan(
    orders: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Tuple[str, str, str, str]]]:
    """Normaliza o ``file`` de cada base; devolve ``(registros alterados, mudanças)``."""
    changes: List[Tuple[str, str, str, str]] = []
    changed: List[Dict[str, Any]] = []
    for record in orders:
        os_key = ProjectStructureUtil.normalize_os(str(record.get("os", "")))
        if not os_key:
            continue
        record_changed = False
        for asset_key, suffix in ASSET_SUFFIXES.items():
            asset = record.get(asset_key)
            if not isinstance(asset, dict):
                continue
            rel = str(asset.get("file", "") or "")
            if not rel:
                continue
            corrected = _correct_rel(rel, os_key, suffix)
            if corrected != rel:
                asset["file"] = corrected
                changes.append((os_key, asset_key, rel, corrected))
                record_changed = True
        if record_changed:
            changed.append(record)
    return changed, changes


# ── Backup ────────────────────────────────────────────────────────────

def _backup_database(mother: Path) -> str:
    """Copia ``.BancoDados`` para ``.BancoDados_backup_<AAAAMMDDHHMMSS>``."""
    source = mother / ProjectDatabaseStore.DB_FOLDER
    if not source.is_dir():
        return ""
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    target = source.parent / f"{ProjectDatabaseStore.DB_FOLDER}_backup_{stamp}"
    shutil.copytree(source, target)
    return str(target)


# ── Execução ──────────────────────────────────────────────────────────

def _apply(mother: Path, dry_run: bool) -> None:
    """Normaliza as referências de vetor das bases na OS (Firestore + backups)."""
    orders = CloudProjectDatabase.load_orders(tool_key=_TOOL_KEY)
    changed, changes = _plan(orders)

    print(f"Pasta-mãe : {mother}")
    print(f"Registros : {len(orders)} OS")
    print(f"Mudanças  : {len(changes)}")
    for os_key, asset_key, old, new in changes:
        print(f"  {os_key:<6} {asset_key:<14} {old} -> {new}")

    if not changes:
        print("Nada a corrigir.")
        return
    if dry_run:
        print("[dry-run] Nada foi gravado (nem Firestore nem backups JSON).")
        return

    backup = _backup_database(mother)
    if backup:
        print(f"Backup    : {backup}")

    saved = 0
    for record in changed:
        if CloudProjectDatabase.save_order(record, mother=str(mother), tool_key=_TOOL_KEY):
            saved += 1
    CloudProjectDatabase.rebuild_consolidated(
        orders, mother=str(mother), tool_key=_TOOL_KEY
    )
    print(f"Firestore : {saved} documento(s) gravado(s)")


def main() -> None:
    """Ponto de entrada do script de correção."""
    parser = argparse.ArgumentParser(
        description="DEV: normaliza o nome dos vetores das bases na chave da OS.",
    )
    parser.add_argument("--mother", default="", help="Pasta-mãe das OS.")
    parser.add_argument(
        "--dry-run", action="store_true", help="Não grava nada (só mostra o plano).",
    )
    args = parser.parse_args()

    mother = _resolve_mother(args.mother)
    if not mother.is_dir():
        raise SystemExit(f"Pasta-mãe inexistente: {mother}")
    if not FirebaseTokenProvider.has_credentials():
        raise SystemExit(
            "Sem credenciais Firebase (conta de serviço ou login). "
            "A correção lê e grava direto no Firestore."
        )
    _apply(mother, args.dry_run)


if __name__ == "__main__":
    main()
