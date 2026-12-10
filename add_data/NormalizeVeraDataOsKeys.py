# -*- coding: utf-8 -*-
"""Migra pastas legadas da VERRA_DATA para chaves de OS com três dígitos.

O script é somente de desenvolvimento e começa em modo de simulação. Ele mescla
pastas como ``39`` em ``039``, renomeia arquivos cujo nome começa pela chave
antiga e preserva conflitos diferentes para revisão manual.

Uso:
    python add_data/NormalizeVeraDataOsKeys.py --root "C:/.../VERRA_DATA"
    python add_data/NormalizeVeraDataOsKeys.py --root "C:/.../VERRA_DATA" --apply

Os shapes não são regravados neste script. A Base de Limites normaliza o campo
OS ao ler e ao gravar; depois da migração, ``ATUALIZAR BASE`` pode ser usado
para reescrever atributos antigos também.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
from pathlib import Path
from typing import Dict, List, Tuple

_OS_FOLDER_PATTERN = re.compile(r"^(\d+)([A-Za-z]*)$")
_RESERVED_FOLDERS = {"CONSOLIDADO", "OLD"}


def _canonical_key(name: str) -> str:
    """Devolve a chave canônica para uma pasta de OS ou vazio."""
    match = _OS_FOLDER_PATTERN.fullmatch(str(name).strip())
    if match is None:
        return ""
    number, suffix = match.groups()
    return f"{number.zfill(3)}{suffix.upper()}"


def _file_name(name: str, source_key: str, target_key: str) -> str:
    """Troca somente o prefixo de OS dos arquivos da pasta migrada."""
    pattern = re.compile(rf"^{re.escape(source_key)}(?=_)", re.IGNORECASE)
    return pattern.sub(target_key, name, count=1)


def _digest(path: Path) -> str:
    """Calcula a assinatura binária de um arquivo."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _merge_folder(
    source: Path,
    target: Path,
    source_key: str,
    target_key: str,
    apply: bool,
    moved: List[Tuple[Path, Path]],
    duplicates: List[Path],
    conflicts: List[Tuple[Path, Path]],
) -> None:
    """Mescla recursivamente uma pasta antiga na pasta canônica."""
    if apply:
        target.mkdir(parents=True, exist_ok=True)

    for entry in sorted(source.iterdir(), key=lambda item: item.name.lower()):
        destination_name = (
            _file_name(entry.name, source_key, target_key)
            if entry.is_file()
            else entry.name
        )
        destination = target / destination_name

        if entry.is_dir():
            _merge_folder(
                entry,
                destination,
                source_key,
                target_key,
                apply,
                moved,
                duplicates,
                conflicts,
            )
            continue

        if destination.exists():
            if _digest(entry) == _digest(destination):
                duplicates.append(entry)
                if apply:
                    entry.unlink()
                continue
            conflicts.append((entry, destination))
            continue

        moved.append((entry, destination))
        if apply:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(entry), str(destination))

    if apply and not any(source.iterdir()):
        source.rmdir()


def _os_folders(root: Path) -> List[Path]:
    """Lista somente pastas de OS reconhecidas na raiz privada."""
    return sorted(
        (
            path
            for path in root.iterdir()
            if path.is_dir()
            and path.name.upper() not in _RESERVED_FOLDERS
            and _canonical_key(path.name)
        ),
        key=lambda path: path.name.lower(),
    )


def migrate(root: Path, apply: bool) -> Dict[str, List]:
    """Planeja ou aplica a migração e devolve o resumo da operação."""
    report: Dict[str, List] = {
        "folders": [],
        "moved": [],
        "duplicates": [],
        "conflicts": [],
    }

    for source in _os_folders(root):
        source_key = source.name
        target_key = _canonical_key(source_key)
        if source_key == target_key:
            continue

        target = root / target_key
        report["folders"].append((source, target))
        _merge_folder(
            source,
            target,
            source_key,
            target_key,
            apply,
            report["moved"],
            report["duplicates"],
            report["conflicts"],
        )

    return report


def _print_report(root: Path, report: Dict[str, List], apply: bool) -> None:
    """Exibe o plano ou o resultado sem ocultar conflitos."""
    mode = "aplicação" if apply else "simulação"
    print(f"VERRA_DATA ({mode}): {root}")
    for source, target in report["folders"]:
        print(f"  Pasta: {source.name} -> {target.name}")
    print(f"Arquivos movidos: {len(report['moved'])}")
    print(f"Duplicatas iguais: {len(report['duplicates'])}")
    print(f"Conflitos preservados: {len(report['conflicts'])}")
    for source, target in report["conflicts"]:
        print(f"  CONFLITO: {source} <> {target}")


def main() -> None:
    """Ponto de entrada do migrador."""
    parser = argparse.ArgumentParser(
        description="Normaliza pastas de OS da VERRA_DATA para três dígitos."
    )
    parser.add_argument("--root", required=True, help="Raiz VERRA_DATA a migrar.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Aplica a migração; sem esta opção apenas simula.",
    )
    args = parser.parse_args()
    root = Path(args.root).expanduser()
    if not root.is_dir():
        raise SystemExit(f"VERRA_DATA não encontrada: {root}")

    report = migrate(root, args.apply)
    _print_report(root, report, args.apply)


if __name__ == "__main__":
    main()
