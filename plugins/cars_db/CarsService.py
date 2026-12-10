# -*- coding: utf-8 -*-
"""Descoberta e importação segura de documentos e shapes de CAR."""

from __future__ import annotations

import hashlib
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from PySide6.QtCore import QObject, QRunnable, Signal

from core.enum.ToolKey import ToolKey
from utils.BaseUtil import BaseUtil
from utils.Preferences import Preferences
from utils.ProjectStructureUtil import ProjectStructureUtil
from utils.VeraDataStructureUtil import VeraDataStructureUtil
from utils.vector.VectorLayerSource import VectorLayerSource


_TOOL_KEY = ToolKey.CARS_DB.value
_CAR_PATTERN = re.compile(
    r"(?<![A-Z0-9])([A-Z]{2}-\d{7}-[A-Z0-9.]{16,40})(?![A-Z0-9])",
    re.IGNORECASE,
)
_VECTOR_EXTENSIONS = frozenset(
    {".shp", ".gpkg", ".kml", ".kmz", ".geojson", ".json"}
)
_ARCHIVE_EXTENSIONS = frozenset({".zip", ".rar"})
_SIDECAR_EXTENSIONS = frozenset(
    {".shp", ".dbf", ".shx", ".prj", ".cpg", ".qpj", ".sbn", ".sbx", ".xml"}
)
_IGNORED_MARKERS = frozenset({"TERRAID", "CARUISASHP"})
_CATEGORY_ALIASES = {
    "APP": (
        "APP",
        "AREA_PRESERVACAO_PERMANENTE",
        "AREA_DE_PRESERVACAO_PERMANENTE",
    ),
    "USO_RESTRITO": (
        "USO_RESTRITO",
        "AREAS_USO_RESTRITO",
        "AREA_USO_RESTRITO",
    ),
    "AREA_IMOVEL": (
        "AREA_IMOVEL",
        "AREA_DO_IMOVEL",
        "AREA_IMOVEL_RURAL",
    ),
    "COBERTURA_SOLO": ("COBERTURA_SOLO", "COBERTURA_DO_SOLO"),
    "RESERVA_LEGAL": (
        "RESERVA_LEGAL",
        "AREA_RESERVA_LEGAL",
        "AREA_DE_RESERVA_LEGAL",
    ),
    "AREA_CONSOLIDADA": ("AREA_CONSOLIDADA",),
    "SERVIDAO_ADMINISTRATIVA": (
        "SERVIDAO_ADMINISTRATIVA",
        "SERVIDAO",
    ),
    "MARCADORES": ("MARCADORES", "MARCADOR"),
    "CAR_COMPLETO": ("CAR_COMPLETO", "CADASTRO_AMBIENTAL_RURAL"),
}
_PDF_TYPES = {
    "DEMONSTRATIVO": ("DEMONSTRATIVO",),
    "RECIBO": ("RECIBO", "PROTOCOLO"),
    "SIMCAR": ("SIMCAR",),
    "CONSULTA_SICAR": ("CONSULTA_SICAR", "CONSULTA_SICAR"),
    "MAPA": ("MAPA",),
    "DECLARACAO": ("DECLARACAO", "DECLARAÇÃO"),
    "CAR": ("CAR",),
}


class CarsValidationError(ValueError):
    """Erro de configuração ou de identificação que pode ser mostrado na UI."""

    def __init__(self, problems: Iterable[str]) -> None:
        self.problems = [str(problem) for problem in problems if str(problem).strip()]
        super().__init__("; ".join(self.problems) or "Configuração inválida.")


@dataclass(frozen=True)
class CarsImportConfig:
    """Parâmetros da operação de descoberta/importação."""

    input_path: str
    os_key: str
    mother_root: Optional[Path] = None
    data_root: Optional[Path] = None


@dataclass(frozen=True)
class CarsBaseSyncConfig:
    """Parâmetros da atualização de todas as OS com CARs na VERRA_DATA."""

    mother_root: Optional[Path] = None
    data_root: Optional[Path] = None


@dataclass
class ShapeCandidate:
    """Shape reconhecido com seu CAR, categoria e origem."""

    car: str
    category: str
    primary: Path
    files: list[Path]
    source_kind: str
    source_archive: str = ""
    fingerprint: str = ""


@dataclass
class PdfCandidate:
    """PDF reconhecido com seu CAR e tipo documental."""

    car: str
    document_type: str
    source: Path
    source_kind: str
    source_archive: str = ""
    fingerprint: str = ""


@dataclass
class CarsScan:
    """Resultado serializável da descoberta."""

    input_path: str
    os_key: str
    shapes: list[ShapeCandidate] = field(default_factory=list)
    pdfs: list[PdfCandidate] = field(default_factory=list)
    ignored: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    def payload(self) -> dict[str, Any]:
        cars = sorted({item.car for item in self.shapes + self.pdfs})
        return {
            "input_path": self.input_path,
            "os_key": self.os_key,
            "cars": cars,
            "files_scanned": len(self.shapes) + len(self.pdfs),
            "shapes_found": len(self.shapes),
            "pdfs_found": len(self.pdfs),
            "ignored": list(self.ignored),
            "problems": list(self.problems),
        }


class CarsService(BaseUtil):
    """Serviço sem UI para localizar, padronizar e copiar CARs sem apagar dados."""

    @classmethod
    def inspect(cls, config: CarsImportConfig) -> dict[str, Any]:
        """Analisa arquivo/pasta e não cria nem modifica nenhum destino."""
        cls._validate_input(config)
        with tempfile.TemporaryDirectory(prefix="verra_cars_scan_") as temp:
            scan = cls._discover(config, Path(temp))
        payload = scan.payload()
        payload["source"] = cls._source_summary(config.input_path)
        return payload

    @classmethod
    def import_items(
        cls,
        config: CarsImportConfig,
        progress_cb: Optional[Callable[[int, str, float, int], None]] = None,
    ) -> dict[str, Any]:
        """Importa apenas shapes/PDFs e nunca remove ou sobrescreve arquivos."""
        cls._validate_input(config)
        mother_root, data_root, project = cls._resolve_destinations(config)
        with tempfile.TemporaryDirectory(prefix="verra_cars_import_") as temp:
            scan = cls._discover(config, Path(temp), progress_cb)
            payload = cls._copy_scan(
                scan,
                [
                    project / "06_CAR",
                    VeraDataStructureUtil.cars_folder(data_root, scan.os_key),
                ],
                progress_cb,
            )
        payload.update(scan.payload())
        payload["mother_project"] = str(project)
        payload["data_root"] = str(data_root)
        payload["mother_root"] = str(mother_root)
        return payload

    @classmethod
    def sync_data_to_farmer(
        cls,
        config: CarsImportConfig,
        progress_cb: Optional[Callable[[int, str, float, int], None]] = None,
    ) -> dict[str, Any]:
        """Atualiza a pasta pública usando a VERRA_DATA como fonte oficial.

        A operação compara as assinaturas e atualiza somente o que divergir. Nenhum
        arquivo é movido para ``Old`` e nenhuma pasta de backup é criada.
        """
        if not str(config.os_key).strip():
            raise CarsValidationError(["A OS é obrigatória."])
        mother_root, data_root, project = cls._resolve_destinations(config)
        os_key = ProjectStructureUtil.normalize_os(config.os_key)
        data_cars = VeraDataStructureUtil.cars_folder(data_root, os_key)
        if not data_cars.is_dir():
            raise CarsValidationError(
                [f"A VERRA_DATA não possui a pasta de CARs da OS: {data_cars}"]
            )

        source_config = CarsImportConfig(
            input_path=str(data_cars),
            os_key=os_key,
            mother_root=mother_root,
            data_root=data_root,
        )
        with tempfile.TemporaryDirectory(prefix="verra_cars_sync_") as temp:
            scan = cls._discover(source_config, Path(temp), progress_cb)
            if not scan.shapes and not scan.pdfs:
                raise CarsValidationError(
                    ["Nenhum shape ou PDF de CAR reconhecido na VERRA_DATA; nada foi atualizado."]
                )
            comparison = cls._compare_with_project(scan, project / "06_CAR")
            payload = cls._copy_scan(
                scan,
                [project / "06_CAR"],
                progress_cb,
                replace_different=True,
            )
        payload.update(scan.payload())
        payload.update(comparison)
        payload["mother_project"] = str(project)
        payload["data_root"] = str(data_root)
        payload["mother_root"] = str(mother_root)
        payload["data_source"] = str(data_cars)
        return payload

    @classmethod
    def sync_all_data_to_farmer(
        cls,
        config: CarsBaseSyncConfig,
        progress_cb: Optional[Callable[[int, str, float, int], None]] = None,
    ) -> dict[str, Any]:
        """Atualiza todas as OS com CARs na VERRA_DATA."""
        mother = config.mother_root
        data = config.data_root
        if mother is None or not Path(mother).is_dir() or data is None:
            resolved_mother, resolved_data = cls.resolve_roots()
            mother = mother or resolved_mother
            data = data or resolved_data
        if mother is None or not Path(mother).is_dir():
            raise CarsValidationError(
                ["A pasta-mãe VERRA_Farmer não está configurada ou não existe."]
            )
        data_root = Path(data)
        os_keys = cls._data_os_keys(data_root)
        if not os_keys:
            raise CarsValidationError(
                ["Nenhuma OS com a pasta CARs foi encontrada na VERRA_DATA."]
            )

        totals = cls._empty_base_sync_payload(data_root, os_keys)
        for index, os_key in enumerate(os_keys):
            config_os = CarsImportConfig(
                input_path=str(VeraDataStructureUtil.cars_folder(data_root, os_key)),
                os_key=os_key,
                mother_root=Path(mother),
                data_root=data_root,
            )
            try:
                result = cls.sync_data_to_farmer(
                    config_os,
                    cls._base_progress(progress_cb, index, len(os_keys)),
                )
            except CarsValidationError as e:
                cls._get_logger(_TOOL_KEY, cls.__name__).warning(
                    "OS não atualizada na sincronização da base",
                    code="CAR_BASE_OS_SKIP",
                    os_key=os_key,
                    error=str(e),
                )
                totals["failed_os"].append({"os": os_key, "problems": e.problems})
                continue
            except Exception as e:
                cls._get_logger(_TOOL_KEY, cls.__name__).error(
                    "Falha ao atualizar OS na base de CARs",
                    code="CAR_BASE_OS_ERR",
                    os_key=os_key,
                    error=str(e),
                )
                totals["failed_os"].append({"os": os_key, "problems": [str(e)]})
                continue
            cls._merge_base_sync_payload(totals, result)
            totals["updated_os"].append(os_key)
        totals["problems"] = [
            f"OS {item['os']}: {problem}"
            for item in totals["failed_os"]
            for problem in item["problems"]
        ]
        if progress_cb is not None:
            progress_cb(100, "Atualização de todas as OS concluída", 0.0, len(os_keys))
        return totals

    @staticmethod
    def _data_os_keys(data_root: Path) -> list[str]:
        if not data_root.is_dir():
            return []
        return sorted(
            {
                ProjectStructureUtil.normalize_os(path.name)
                for path in data_root.iterdir()
                if path.is_dir()
                and (path / VeraDataStructureUtil.CARS_FOLDER).is_dir()
            }
        )

    @staticmethod
    def _empty_base_sync_payload(data_root: Path, os_keys: list[str]) -> dict[str, Any]:
        return {
            "input_path": str(data_root),
            "source": "VERRA_DATA",
            "os_key": "TODAS",
            "cars": [],
            "shapes_found": 0,
            "pdfs_found": 0,
            "shapes_copied": 0,
            "pdfs_copied": 0,
            "duplicates": 0,
            "files_equal": 0,
            "files_different": 0,
            "files_new": 0,
            "updated_os": [],
            "failed_os": [],
            "os_count": len(os_keys),
            "destinations": [],
            "ignored": [],
            "problems": [],
            "conflicts": [],
        }

    @staticmethod
    def _merge_base_sync_payload(total: dict[str, Any], result: dict[str, Any]) -> None:
        for key in (
            "shapes_found",
            "pdfs_found",
            "shapes_copied",
            "pdfs_copied",
            "duplicates",
            "files_equal",
            "files_different",
            "files_new",
        ):
            total[key] += int(result.get(key, 0) or 0)
        total["cars"] = sorted(set(total["cars"]) | set(result.get("cars", [])))
        total["destinations"].extend(result.get("destinations", []))
        total["ignored"].extend(result.get("ignored", []))
        total["conflicts"].extend(result.get("conflicts", []))

    @staticmethod
    def _base_progress(
        callback: Optional[Callable[[int, str, float, int], None]],
        index: int,
        total_os: int,
    ) -> Optional[Callable[[int, str, float, int], None]]:
        if callback is None:
            return None

        def notify(percent: int, message: str, eta: float, total: int) -> None:
            scaled = int(((index + (percent / 100.0)) / total_os) * 100)
            callback(min(scaled, 100), f"OS {index + 1}/{total_os}: {message}", eta, total_os)

        return notify

    @classmethod
    def resolve_roots(cls, tool_key: str = _TOOL_KEY) -> tuple[Optional[Path], Path]:
        """Resolve a pasta-mãe configurada e a VERRA_DATA atual."""
        prefs = Preferences.load_tool_prefs(
            ToolKey.PROJECT_STRUCTURE,
            caller_tool_key=tool_key,
        )
        raw_mother = str(prefs.get("mother_folder", "") or "").strip()
        mother = Path(raw_mother).expanduser() if raw_mother else None
        return mother, VeraDataStructureUtil.root(tool_key=tool_key)

    @classmethod
    def _resolve_destinations(
        cls,
        config: CarsImportConfig,
    ) -> tuple[Path, Path, Path]:
        mother = config.mother_root
        data = config.data_root
        if mother is None or not Path(mother).is_dir():
            resolved_mother, resolved_data = cls.resolve_roots()
            mother = mother or resolved_mother
            data = data or resolved_data
        if mother is None or not Path(mother).is_dir():
            raise CarsValidationError(
                ["A pasta-mãe VERRA_Farmer não está configurada ou não existe."]
            )
        data = Path(data or VeraDataStructureUtil.root(tool_key=_TOOL_KEY))
        os_key = ProjectStructureUtil.normalize_os(config.os_key)
        project = ProjectStructureUtil.project_folder(
            Path(mother), os_key, tool_key=_TOOL_KEY
        )
        if project is None:
            raise CarsValidationError(
                [f"Nenhuma pasta de projeto encontrada para a OS '{os_key}'."]
            )
        return Path(mother), data, project

    @classmethod
    def _validate_input(cls, config: CarsImportConfig) -> None:
        path = Path(config.input_path).expanduser()
        problems = []
        if not path.exists():
            problems.append(f"A entrada não existe: {path}")
        if not str(config.os_key).strip():
            problems.append("A OS é obrigatória.")
        if problems:
            raise CarsValidationError(problems)

    @classmethod
    def _discover(
        cls,
        config: CarsImportConfig,
        temp_root: Path,
        progress_cb: Optional[Callable[[int, str, float, int], None]] = None,
    ) -> CarsScan:
        os_key = ProjectStructureUtil.normalize_os(config.os_key)
        scan = CarsScan(str(Path(config.input_path).expanduser()), os_key)
        roots = cls._materialize_archives(Path(config.input_path), temp_root, scan)
        seen_shapes: set[str] = set()
        seen_pdfs: set[str] = set()
        files = list(cls._iter_files(Path(config.input_path), roots))
        total = max(len(files), 1)
        for index, (path, archive_source) in enumerate(files, start=1):
            cls._progress(progress_cb, int(index * 100 / total), f"Lendo {path.name}", total)
            ext = path.suffix.lower()
            if ext == ".pdf":
                cls._add_pdf(scan, path, archive_source, seen_pdfs)
                continue
            if ext not in _VECTOR_EXTENSIONS or str(path.resolve()).lower() in seen_shapes:
                continue
            seen_shapes.add(str(path.resolve()).lower())
            cls._add_shapes(scan, path, archive_source)
        cls._deduplicate(scan)
        return scan

    @classmethod
    def _materialize_archives(
        cls,
        input_path: Path,
        temp_root: Path,
        scan: CarsScan,
    ) -> list[tuple[Path, Path]]:
        archives = []
        if input_path.is_file() and input_path.suffix.lower() in _ARCHIVE_EXTENSIONS:
            archives.append(input_path)
        elif input_path.is_dir():
            archives.extend(
                path for path in input_path.rglob("*")
                if path.is_file() and path.suffix.lower() in _ARCHIVE_EXTENSIONS
            )
        extracted: list[tuple[Path, Path]] = []
        queue = [(path, 0) for path in sorted(set(archives))]
        counter = 0
        while queue:
            archive, depth = queue.pop(0)
            if depth > 3:
                message = f"Arquivo compactado ignorado por profundidade: {archive}"
                scan.problems.append(message)
                cls._get_logger(_TOOL_KEY, cls.__name__).warning(
                    message,
                    code="CAR_ARCHIVE_DEPTH",
                    path=str(archive),
                )
                continue
            target = temp_root / f"archive_{counter:03d}"
            counter += 1
            try:
                cls._extract_archive(archive, target)
            except Exception as e:
                cls._get_logger(_TOOL_KEY, cls.__name__).error(
                    "Falha ao extrair arquivo CAR",
                    code="CAR_ARCHIVE_ERR",
                    path=str(archive),
                    error=str(e),
                )
                scan.problems.append(f"Não foi possível ler o compactado: {archive.name} ({e})")
                continue
            extracted.append((target, archive))
            queue.extend(
                (nested, depth + 1)
                for nested in sorted(target.rglob("*"))
                if nested.is_file() and nested.suffix.lower() in _ARCHIVE_EXTENSIONS
            )
        return extracted

    @classmethod
    def _extract_archive(cls, archive: Path, target: Path) -> None:
        target.mkdir(parents=True, exist_ok=True)
        if archive.suffix.lower() == ".zip":
            with zipfile.ZipFile(archive) as source:
                for member in source.infolist():
                    destination = (target / member.filename).resolve()
                    if target.resolve() not in destination.parents and destination != target.resolve():
                        raise ValueError(f"Membro inseguro no ZIP: {member.filename}")
                source.extractall(target)
            return
        try:
            import rarfile
        except ImportError as e:
            CarsService._get_logger(_TOOL_KEY, "CarsService").error(
                "Suporte a RAR indisponível",
                code="CAR_RAR_DEP_MISSING",
                error=str(e),
            )
            raise OSError("Suporte a RAR indisponível nesta instalação.") from e
        with rarfile.RarFile(archive) as source:
            for member in source.infolist():
                destination = (target / member.filename).resolve()
                if target.resolve() not in destination.parents and destination != target.resolve():
                    raise ValueError(f"Membro inseguro no RAR: {member.filename}")
            source.extractall(target)

    @classmethod
    def _iter_files(
        cls,
        input_path: Path,
        extracted_roots: list[tuple[Path, Path]],
    ) -> Iterable[tuple[Path, Optional[Path]]]:
        if input_path.is_file() and input_path.suffix.lower() not in _ARCHIVE_EXTENSIONS:
            yield input_path, None
        elif input_path.is_dir():
            for path in sorted(input_path.rglob("*")):
                if path.is_file() and path.suffix.lower() not in _ARCHIVE_EXTENSIONS:
                    yield path, None
        for root, archive in extracted_roots:
            for path in sorted(root.rglob("*")):
                if path.is_file() and path.suffix.lower() not in _ARCHIVE_EXTENSIONS:
                    yield path, archive

    @classmethod
    def _add_shapes(
        cls,
        scan: CarsScan,
        path: Path,
        archive_source: Optional[Path],
    ) -> None:
        marker_text = cls._normalize(path.name + " " + str(path.parent))
        if any(marker in marker_text for marker in _IGNORED_MARKERS):
            reason = "Shape ignorado por ser TerraID/CAR_UISA_SHP"
            scan.ignored.append(f"{reason}: {path}")
            cls._get_logger(_TOOL_KEY, cls.__name__).info(
                reason,
                code="CAR_SHAPE_IGNORED_MARKER",
                path=str(path),
            )
            return
        cars, read_problem = cls._cars_from_shape(path)
        if read_problem:
            scan.problems.append(read_problem)
        if not cars:
            reason = f"Shape sem CAR identificável: {path}"
            scan.ignored.append(reason)
            cls._get_logger(_TOOL_KEY, cls.__name__).warning(
                reason,
                code="CAR_SHAPE_IGNORED_NO_CAR",
                path=str(path),
            )
            return
        category = cls._category(path)
        files = cls._shape_files(path)
        fingerprint = cls._fingerprint(files)
        for car in cars:
            scan.shapes.append(
                ShapeCandidate(
                    car=car,
                    category=category,
                    primary=path,
                    files=files,
                    source_kind="archive" if archive_source else "loose",
                    source_archive=str(archive_source or ""),
                    fingerprint=fingerprint,
                )
            )

    @classmethod
    def _add_pdf(
        cls,
        scan: CarsScan,
        path: Path,
        archive_source: Optional[Path],
        seen: set[str],
    ) -> None:
        fingerprint = cls._fingerprint([path])
        key = f"{fingerprint}:{path.name.lower()}"
        if key in seen:
            return
        seen.add(key)
        cars = cls._cars_from_text(str(path))
        if not cars:
            try:
                raw = path.read_bytes()[:4_000_000].decode("latin-1", errors="ignore")
                cars = cls._cars_from_text(raw)
            except OSError as e:
                scan.problems.append(f"Falha ao ler PDF {path}: {e}")
                cls._get_logger(_TOOL_KEY, cls.__name__).warning(
                    "Falha ao ler texto do PDF",
                    code="CAR_PDF_READ_WARN",
                    path=str(path),
                    error=str(e),
                )
        if not cars:
            reason = f"PDF sem CAR identificável: {path}"
            scan.ignored.append(reason)
            cls._get_logger(_TOOL_KEY, cls.__name__).warning(
                reason,
                code="CAR_PDF_IGNORED_NO_CAR",
                path=str(path),
            )
            return
        document_type = cls._pdf_type(path)
        for car in cars:
            scan.pdfs.append(
                PdfCandidate(
                    car=car,
                    document_type=document_type,
                    source=path,
                    source_kind="archive" if archive_source else "loose",
                    source_archive=str(archive_source or ""),
                    fingerprint=fingerprint,
                )
            )

    @classmethod
    def _cars_from_shape(cls, path: Path) -> tuple[list[str], str]:
        values: list[str] = []
        read_ok = False
        read_problem = ""
        try:
            gdf = VectorLayerSource.read_geodataframe(str(path), tool_key=_TOOL_KEY)
            read_ok = True
            for field_name in VectorLayerSource.list_fields(gdf):
                normalized = cls._normalize(field_name)
                if not cls._is_car_field(normalized):
                    continue
                for value in gdf[field_name].dropna().tolist():
                    values.extend(cls._cars_from_text(str(value)))
        except Exception as e:
            read_problem = f"Falha ao ler tabela de atributos do shape {path}: {e}"
            cls._get_logger(_TOOL_KEY, cls.__name__).warning(
                "Shape não pôde ser lido para buscar o CAR na tabela",
                code="CAR_ATTRIBUTE_READ_WARN",
                path=str(path),
                error=str(e),
            )
        if not read_ok and path.suffix.lower() != ".shp":
            return [], read_problem
        values.extend(cls._cars_from_text(str(path)))
        return sorted(set(values)), read_problem

    @classmethod
    def _deduplicate(cls, scan: CarsScan) -> None:
        scan.shapes = cls._unique_shapes(scan.shapes, scan)
        scan.pdfs = cls._unique_pdfs(scan.pdfs)

    @staticmethod
    def _unique_shapes(items: list[ShapeCandidate], scan: CarsScan) -> list[ShapeCandidate]:
        result: list[ShapeCandidate] = []
        seen: set[tuple[str, str, str]] = set()
        for item in sorted(items, key=lambda value: (value.car, value.category, value.source_kind != "archive", str(value.primary))):
            key = (item.car, item.category, item.fingerprint)
            if key in seen:
                reason = f"Shape duplicado: {item.primary}"
                scan.ignored.append(reason)
                CarsService._get_logger(_TOOL_KEY, "CarsService").info(
                    reason,
                    code="CAR_SHAPE_IGNORED_DUPLICATE",
                    path=str(item.primary),
                )
                continue
            seen.add(key)
            result.append(item)
        return result

    @staticmethod
    def _unique_pdfs(items: list[PdfCandidate]) -> list[PdfCandidate]:
        result: list[PdfCandidate] = []
        seen: set[tuple[str, str, str]] = set()
        for item in sorted(items, key=lambda value: (value.car, value.document_type, value.source_kind != "archive", str(value.source))):
            key = (item.car, item.document_type, item.fingerprint)
            if key in seen:
                continue
            seen.add(key)
            result.append(item)
        return result

    @classmethod
    def _copy_scan(
        cls,
        scan: CarsScan,
        targets: list[Path],
        progress_cb: Optional[Callable[[int, str, float, int], None]],
        replace_different: bool = False,
    ) -> dict[str, Any]:
        shapes_copied = 0
        pdfs_copied = 0
        duplicates = 0
        conflicts: list[str] = []
        total = max(len(scan.shapes) + len(scan.pdfs), 1)
        done = 0
        for item in scan.shapes:
            for target_root in targets:
                status, detail = cls._copy_shape(item, target_root, replace_different)
                shapes_copied += status == "copied"
                duplicates += status == "duplicate"
                if status == "conflict":
                    conflicts.append(detail)
            done += 1
            cls._progress(progress_cb, int(done * 100 / total), f"Importando shape {item.car}", total)
        pdf_ordinals: dict[tuple[Path, str, str], int] = {}
        for item in scan.pdfs:
            for target_root in targets:
                key = (target_root, item.car, item.document_type)
                ordinal = pdf_ordinals.get(key, 0) + 1
                status, detail, ordinal = cls._copy_pdf(
                    item,
                    target_root,
                    ordinal,
                    replace_different,
                )
                pdf_ordinals[key] = ordinal
                pdfs_copied += status == "copied"
                duplicates += status == "duplicate"
                if status == "conflict":
                    conflicts.append(detail)
            done += 1
            cls._progress(progress_cb, int(done * 100 / total), f"Importando PDF {item.car}", total)
        return {
            "shapes_copied": int(shapes_copied),
            "pdfs_copied": int(pdfs_copied),
            "duplicates": int(duplicates),
            "conflicts": conflicts,
            "destinations": [str(target) for target in targets],
        }

    @classmethod
    def _compare_with_project(
        cls,
        scan: CarsScan,
        project_cars: Path,
    ) -> dict[str, int]:
        """Compara assinaturas antes da atualização para informar o que mudou."""
        equal = 0
        different = 0
        new = 0
        for item in scan.shapes:
            target_dir = project_cars / item.car / "Shapes"
            if cls._find_shape_duplicate(item, target_dir):
                equal += 1
            elif target_dir.is_dir() and any(
                path.name.startswith(f"{item.car}_{item.category}")
                for path in target_dir.iterdir()
                if path.is_file()
            ):
                different += 1
            else:
                new += 1
        for item in scan.pdfs:
            target_dir = project_cars / item.car / "PDF"
            matches = (
                list(target_dir.glob(f"{item.car}_{item.document_type}*.pdf"))
                if target_dir.is_dir()
                else []
            )
            if any(cls._fingerprint([path]) == item.fingerprint for path in matches):
                equal += 1
            elif matches:
                different += 1
            else:
                new += 1
        return {
            "files_equal": equal,
            "files_different": different,
            "files_new": new,
        }

    @classmethod
    @classmethod
    def _copy_shape(
        cls,
        item: ShapeCandidate,
        target_root: Path,
        replace_different: bool = False,
    ) -> tuple[str, str]:
        target_dir = target_root / item.car / "Shapes"
        stem_base = f"{item.car}_{item.category}"
        existing = cls._find_shape_duplicate(item, target_dir)
        if existing:
            return "duplicate", str(existing)
        stem = cls._existing_stem(target_dir, stem_base) if replace_different else ""
        stem = stem or cls._next_stem(target_dir, stem_base, item.primary.suffix.lower())
        destination_files = [target_dir / f"{stem}{source.suffix.lower()}" for source in item.files]
        if any(path.exists() for path in destination_files) and not replace_different:
            return "conflict", f"Shape preservado por conflito: {target_dir / stem}"
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            for source, destination in zip(item.files, destination_files):
                shutil.copy2(source, destination)
        except OSError as e:
            cls._get_logger(_TOOL_KEY, cls.__name__).error(
                "Falha ao copiar shape CAR",
                code="CAR_SHAPE_COPY_ERR",
                source=str(item.primary),
                target=str(target_dir),
                error=str(e),
            )
            return "conflict", f"Falha ao copiar shape {item.primary.name}: {e}"
        return "copied", str(destination_files[0])

    @classmethod
    def _copy_pdf(
        cls,
        item: PdfCandidate,
        target_root: Path,
        ordinal: int,
        replace_different: bool = False,
    ) -> tuple[str, str, int]:
        target_dir = target_root / item.car / "PDF"
        base = f"{item.car}_{item.document_type}"
        target_dir.mkdir(parents=True, exist_ok=True)
        for existing in sorted(target_dir.glob(f"{base}*.pdf")):
            if cls._fingerprint([existing]) == item.fingerprint:
                return "duplicate", str(existing), ordinal
        if replace_different:
            suffix = "" if ordinal == 1 else f"_{ordinal:02d}"
            target = target_dir / f"{base}{suffix}.pdf"
            while target.exists() and ordinal > 1:
                ordinal += 1
                target = target_dir / f"{base}_{ordinal:02d}.pdf"
            try:
                shutil.copy2(item.source, target)
            except OSError as e:
                cls._get_logger(_TOOL_KEY, cls.__name__).error(
                    "Falha ao atualizar PDF CAR",
                    code="CAR_PDF_UPDATE_ERR",
                    source=str(item.source),
                    target=str(target),
                    error=str(e),
                )
                return "conflict", f"Falha ao atualizar PDF {item.source.name}: {e}", ordinal
            return "copied", str(target), ordinal
        candidate_ordinal = ordinal
        while True:
            suffix = "" if candidate_ordinal == 1 else f"_{candidate_ordinal:02d}"
            target = target_dir / f"{base}{suffix}.pdf"
            if not target.exists():
                break
            candidate_ordinal += 1
        try:
            shutil.copy2(item.source, target)
        except OSError as e:
            cls._get_logger(_TOOL_KEY, cls.__name__).error(
                "Falha ao copiar PDF CAR",
                code="CAR_PDF_COPY_ERR",
                source=str(item.source),
                target=str(target),
                error=str(e),
            )
            return "conflict", f"Falha ao copiar PDF {item.source.name}: {e}", candidate_ordinal
        return "copied", str(target), candidate_ordinal

    @staticmethod
    def _existing_stem(target_dir: Path, base: str) -> str:
        """Retorna o nome canônico já existente para uma atualização."""
        if not target_dir.is_dir():
            return ""
        return base if any(
            path.is_file() and path.stem == base
            for path in target_dir.iterdir()
        ) else ""

    @classmethod
    def _find_shape_duplicate(cls, item: ShapeCandidate, target_dir: Path) -> Optional[Path]:
        if not target_dir.is_dir():
            return None
        for primary in target_dir.iterdir():
            if primary.suffix.lower() not in _VECTOR_EXTENSIONS:
                continue
            files = cls._shape_files(primary)
            if cls._fingerprint(files) == item.fingerprint:
                return primary
        return None

    @staticmethod
    def _next_stem(target_dir: Path, base: str, extension: str) -> str:
        if not target_dir.exists():
            return base
        index = 1
        while True:
            suffix = "" if index == 1 else f"_{index:02d}"
            stem = f"{base}{suffix}"
            if not any(
                path.stem == stem
                for path in target_dir.iterdir()
                if path.is_file()
            ):
                return stem
            index += 1

    @staticmethod
    def _shape_files(path: Path) -> list[Path]:
        if path.suffix.lower() != ".shp":
            return [path]
        return sorted(
            candidate
            for candidate in path.parent.glob(f"{path.stem}.*")
            if candidate.is_file() and candidate.suffix.lower() in _SIDECAR_EXTENSIONS
        )

    @staticmethod
    def _fingerprint(files: Iterable[Path]) -> str:
        digest = hashlib.sha256()
        for path in sorted((Path(item) for item in files), key=lambda value: value.suffix.lower()):
            digest.update(path.suffix.lower().encode("utf-8"))
            try:
                with path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
            except OSError as e:
                CarsService._get_logger(_TOOL_KEY, "CarsService").warning(
                    "Falha ao calcular assinatura",
                    code="CAR_HASH_WARN",
                    path=str(path),
                    error=str(e),
                )
        return digest.hexdigest()

    @staticmethod
    def _category(path: Path) -> str:
        normalized = CarsService._normalize(path.stem + " " + str(path.parent))
        for category, aliases in _CATEGORY_ALIASES.items():
            if any(CarsService._normalize(alias) in normalized for alias in aliases):
                return category
        return "OUTRO"

    @staticmethod
    def _pdf_type(path: Path) -> str:
        normalized = CarsService._normalize(path.stem + " " + str(path.parent))
        for document_type, aliases in _PDF_TYPES.items():
            if any(CarsService._normalize(alias) in normalized for alias in aliases):
                return document_type
        return "OUTRO"

    @staticmethod
    def _is_car_field(normalized: str) -> bool:
        compact = normalized.replace("_", "")
        return any(
            token in compact
            for token in ("CAR", "RECIBO", "CODIMOVEL", "NUMEROIMOVEL")
        )

    @staticmethod
    def _cars_from_text(value: str) -> list[str]:
        return sorted({match.upper() for match in _CAR_PATTERN.findall(value or "")})

    @staticmethod
    def _normalize(value: str) -> str:
        text = str(value or "").upper()
        text = text.replace("Á", "A").replace("Ã", "A").replace("Â", "A")
        text = text.replace("É", "E").replace("Ê", "E")
        text = text.replace("Í", "I").replace("Ó", "O").replace("Ô", "O")
        text = text.replace("Ú", "U").replace("Ç", "C")
        return re.sub(r"[^A-Z0-9]+", "_", text).strip("_")

    @staticmethod
    def _source_summary(path: str) -> str:
        source = Path(path)
        return "pasta" if source.is_dir() else source.suffix.lower().lstrip(".") or "arquivo"

    @staticmethod
    def _progress(
        callback: Optional[Callable[[int, str, float, int], None]],
        percent: int,
        message: str,
        total: int,
    ) -> None:
        if callback is not None:
            callback(percent, message, 0.0, total)


class _CarsSignals(QObject):
    progress = Signal(int, int, str, float, int)
    finished = Signal(int, object)
    invalid = Signal(int, list)
    failed = Signal(int, str)


class CarsWorker(QRunnable):
    """Executa inspeção/importação em background sem tocar na interface."""

    def __init__(
        self,
        generation: int,
        config: CarsImportConfig | CarsBaseSyncConfig,
        dry_run: bool,
        sync: bool = False,
        sync_base: bool = False,
    ) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.generation = generation
        self.config = config
        self.dry_run = dry_run
        self.sync = sync
        self.sync_base = sync_base
        self.signals = _CarsSignals()

    def run(self) -> None:
        try:
            def progress(percent: int, message: str, eta: float, total: int) -> None:
                self.signals.progress.emit(self.generation, percent, message, eta, total)

            if self.dry_run:
                payload = CarsService.inspect(self.config)
            elif self.sync_base:
                payload = CarsService.sync_all_data_to_farmer(self.config, progress)
            elif self.sync:
                payload = CarsService.sync_data_to_farmer(self.config, progress)
            else:
                payload = CarsService.import_items(self.config, progress)
            self.signals.finished.emit(self.generation, payload)
        except CarsValidationError as e:
            CarsService._get_logger(_TOOL_KEY, "CarsWorker").warning(
                "Validação de CAR bloqueada",
                code="CAR_VALIDATION_ERR",
                error=str(e),
            )
            self.signals.invalid.emit(self.generation, e.problems)
        except Exception as e:
            CarsService._get_logger(_TOOL_KEY, "CarsWorker").error(
                "Falha na ferramenta de CARs",
                code="CAR_WORKER_ERR",
                error=str(e),
            )
            self.signals.failed.emit(self.generation, str(e))
