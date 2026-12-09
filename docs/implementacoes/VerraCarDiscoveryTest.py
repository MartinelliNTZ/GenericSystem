# -*- coding: utf-8 -*-
"""Descoberta e importacao controlada de documentos CAR.

A descoberta localiza shapefiles soltos e ZIPs aninhados em ``06_CAR`` e
calcula metadados sem alterar as fontes. A importacao e uma operacao separada,
idempotente e recebe explicitamente a raiz de destino.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from openpyxl import load_workbook
from openpyxl.styles import Font

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from core.enum.ToolKey import ToolKey
from utils.BaseUtil import BaseUtil
from utils.Preferences import Preferences
from utils.ProjectStructureUtil import ProjectStructureUtil
from utils.VeraDataStructureUtil import VeraDataStructureUtil
from utils.vector.VectorLayerMetrics import VectorLayerMetrics
from utils.vector.VectorLayerSource import VectorLayerSource


class VerraCarDiscoveryConfig:
    """Configuracao da descoberta e da importacao controlada."""

    TOOL_KEY = ToolKey.UNTRACEABLE.value
    OS_KEYS: Tuple[str, ...] = ()
    CAR_FOLDER = "06_CAR"
    MAX_ARCHIVE_DEPTH = 5


class CarFileNaming:
    """Define nomes estaveis para arquivos associados a um CAR."""

    PDF_TYPES = (
        ("cancelado", "CANCELADO"),
        ("demonstrativo", "DEMONSTRATIVO"),
        ("recibo", "RECIBO"),
        ("inscricaonocar", "RECIBO"),
        ("inscricaocar", "RECIBO"),
        ("simcar", "SIMCAR"),
        ("sicar", "CONSULTA_SICAR"),
        ("mapa", "MAPA"),
        ("declaracao", "DECLARACAO"),
        ("car", "CAR"),
    )

    @classmethod
    def pdf_type(cls, file_name: str) -> str:
        """Classifica o PDF pelo nome original, mantendo uma categoria explicita."""
        normalized = cls._normalize(file_name)
        for token, document_type in cls.PDF_TYPES:
            if token in normalized:
                return document_type
        return "OUTRO"

    @classmethod
    def pdf_file_name(cls, car_number: str, original_name: str, ordinal: int = 1) -> str:
        """Gera o nome padrao do PDF, com sufixo apenas quando necessario."""
        car = cls.safe_component(car_number) or "SEM_CAR_IDENTIFICADO"
        document_type = cls.pdf_type(original_name)
        suffix = "" if ordinal <= 1 else f"_{ordinal:02d}"
        return f"{car}_{document_type}{suffix}.pdf"

    @classmethod
    def shape_stem(cls, car_number: str, category: str) -> str:
        """Gera o nome padrao do shapefile e dos seus sidecars."""
        car = cls.safe_component(car_number) or "SEM_CAR_IDENTIFICADO"
        return f"{car}_{cls.safe_component(category).upper()}"

    @staticmethod
    def safe_component(value: str) -> str:
        """Normaliza um componente para uso seguro no Windows."""
        clean = re.sub(r'[<>:"/\\|?*]+', "_", value.strip()).rstrip(" .")
        return clean or "SEM_CAR_IDENTIFICADO"

    @staticmethod
    def _normalize(value: str) -> str:
        """Remove acentos e separadores para classificação por palavras-chave."""
        decomposed = unicodedata.normalize("NFKD", value)
        without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
        return re.sub(r"[^a-z0-9]", "", without_accents.lower())


@dataclass
class LayerCandidate:
    """Metadados de uma camada CAR encontrada."""

    os_key: str
    project_name: str
    farm_folder: str
    car_number: str
    category: str
    layer_name: str
    feature_count: int
    crs: str
    geometry_types: List[str]
    fields: List[str]
    area_total_ha: Optional[float]
    fingerprint: str
    source_kind: str
    source_paths: List[str] = field(default_factory=list)
    layer_members: List[str] = field(default_factory=list)
    primary_source_path: str = ""
    primary_layer_member: str = ""
    duplicate_sources: int = 1
    conflicting_fingerprints: List[str] = field(default_factory=list)

    @property
    def source_rank(self) -> int:
        """Prioriza shape solto sobre shape dentro de ZIP."""
        return 0 if self.source_kind == "loose" else 1

    def to_dict(self) -> Dict[str, Any]:
        """Converte o candidato para um payload JSON simples."""
        return {
            "os": self.os_key,
            "projeto": self.project_name,
            "pasta_fazenda": self.farm_folder,
            "numero_car": self.car_number,
            "categoria": self.category,
            "camada": self.layer_name,
            "feicoes": self.feature_count,
            "crs": self.crs,
            "tipos_geometria": self.geometry_types,
            "campos": self.fields,
            "area_total_ha": self.area_total_ha,
            "fingerprint": self.fingerprint,
            "fonte_preferencial": self.source_kind,
            "fontes": sorted(self.source_paths),
            "membros": sorted(self.layer_members),
            "fonte_primaria": self.primary_source_path,
            "membro_primario": self.primary_layer_member,
            "chave_unica": f"{self.os_key}|{self.farm_folder}|{self.car_number}|{self.category}",
            "fontes_consolidadas": self.duplicate_sources,
            "fingerprints_conflitantes": sorted(self.conflicting_fingerprints),
        }


@dataclass
class PdfCandidate:
    """Metadados de um PDF CAR encontrado."""

    farm_folder: str
    relative_path: str
    file_name: str
    source_path: str
    car_number: str
    car_number_source: str
    fingerprint: str
    source_paths: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Converte o documento para um payload JSON simples."""
        return {
            "arquivo": self.file_name,
            "tipo_documento": CarFileNaming.pdf_type(self.file_name),
            "caminho_relativo": self.relative_path,
            "fonte_primaria": self.source_path,
            "numero_car_documento": self.car_number,
            "origem_numero_car": self.car_number_source,
            "fontes_consolidadas": len(self.source_paths),
            "fontes": sorted(self.source_paths),
        }


class VerraCarDiscovery:
    """Descobre camadas CAR sem modificar as fontes."""

    CATEGORY_ALIASES = {
        "areadepreservacaopermanente": "APP",
        "areadeusorestrito": "USO_RESTRITO",
        "areadoimovel": "AREA_IMOVEL",
        "coberturadosolo": "COBERTURA_SOLO",
        "reservalegal": "RESERVA_LEGAL",
    }
    CAR_PATTERN = re.compile(r"^[A-Z]{2}-\d{7}-[A-Z0-9.]+$", re.IGNORECASE)

    def __init__(self, logger: Optional[logging.Logger] = None) -> None:
        self.logger = logger or BaseUtil._get_logger(
            VerraCarDiscoveryConfig.TOOL_KEY,
            self.__class__.__name__,
        )
        self._errors: List[str] = []
        self._pdf_index: Dict[str, Dict[str, Any]] = {}

    def scan(
        self,
        mother_root: Path,
        data_root: Optional[Path] = None,
        os_keys: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """Gera o inventario das OS selecionadas."""
        root = Path(mother_root).expanduser()
        if not root.is_dir():
            raise FileNotFoundError(f"Pasta-mae nao encontrada: {root}")

        self._errors = []
        self._pdf_index = self._load_pdf_index(data_root)
        selected = tuple(os_keys) if os_keys else tuple(VerraCarDiscoveryConfig.OS_KEYS)
        if not selected:
            selected = self._all_os_keys(root)
        projects = self._selected_projects(root, selected)
        with tempfile.TemporaryDirectory(prefix="verra_car_discovery_") as temp:
            farms = [self._scan_project(project, Path(temp)) for project in projects]

        return {
            "modo": "somente_leitura",
            "pasta_mae": str(root),
            "verra_data": str(data_root or VeraDataStructureUtil.root()),
            "os_solicitadas": list(selected),
            "fazendas": farms,
            "erros": list(self._errors),
        }

    def _all_os_keys(self, mother_root: Path) -> Tuple[str, ...]:
        """Retorna todas as OS reconhecidas na pasta-mae."""
        projects = ProjectStructureUtil.discover_projects(
            mother_root,
            tool_key=VerraCarDiscoveryConfig.TOOL_KEY,
        )
        values = {
            ProjectStructureUtil.extract_os(project.name)
            for project in projects
            if ProjectStructureUtil.extract_os(project.name)
        }
        return tuple(sorted(values, key=lambda value: (int(value) if value.isdigit() else 10**9, value)))

    def _selected_projects(
        self,
        mother_root: Path,
        os_keys: Sequence[str],
    ) -> List[Path]:
        """Localiza projetos pela estrutura oficial das OS."""
        projects = ProjectStructureUtil.discover_projects(
            mother_root,
            tool_key=VerraCarDiscoveryConfig.TOOL_KEY,
        )
        return [
            project
            for project in projects
            if any(ProjectStructureUtil.same_os(ProjectStructureUtil.extract_os(project.name), key) for key in os_keys)
        ]

    def _scan_project(self, project: Path, temp_root: Path) -> Dict[str, Any]:
        """Varre o ``06_CAR`` de uma OS."""
        os_key = ProjectStructureUtil.extract_os(project.name)
        car_root = project / VerraCarDiscoveryConfig.CAR_FOLDER
        farm_folders = [path for path in sorted(car_root.iterdir()) if path.is_dir()] if car_root.is_dir() else []
        if not car_root.is_dir():
            return self._project_payload(project, os_key, [], [], "pasta_06_CAR_ausente")

        root_pdfs = sorted(car_root.glob("*.pdf"))
        extra_pdfs = root_pdfs if len(farm_folders) == 1 else []
        farms = [
            self._scan_farm(project, os_key, car_root, farm, temp_root, extra_pdfs)
            for farm in farm_folders
        ]
        pdfs = sorted(str(path.relative_to(car_root)) for path in car_root.rglob("*.pdf"))
        if not farms and pdfs:
            pdf_candidates = self._pdf_candidates(car_root, car_root)
            farms = [{
                "pasta_fazenda": "NAO_CLASSIFICADA",
                "camadas": [],
                "pdfs": [candidate.to_dict() for candidate in pdf_candidates],
            }]
        status = "camadas_encontradas" if any(farm["camadas"] for farm in farms) else "somente_pdf_ou_vazio"
        return self._project_payload(project, os_key, farms, pdfs, status)

    @staticmethod
    def _project_payload(
        project: Path,
        os_key: str,
        farms: List[Dict[str, Any]],
        pdfs: List[str],
        status: str,
    ) -> Dict[str, Any]:
        """Monta o registro de uma OS."""
        return {
            "os": os_key,
            "projeto": project.name,
            "status": status,
            "pdfs": pdfs,
            "fazendas": farms,
        }

    def _scan_farm(
        self,
        project: Path,
        os_key: str,
        car_root: Path,
        farm_root: Path,
        temp_root: Path,
        extra_pdfs: Sequence[Path] = (),
    ) -> Dict[str, Any]:
        """Varre uma pasta de fazenda e elimina camadas duplicadas."""
        candidates: List[LayerCandidate] = []
        for path in sorted(farm_root.rglob("*")):
            if path.is_file() and path.suffix.lower() == ".shp":
                candidate = self._read_candidate(
                    path,
                    project,
                    os_key,
                    farm_root.name,
                    "loose",
                    path,
                    path.relative_to(car_root),
                )
                if candidate:
                    candidates.append(candidate)
            if path.is_file() and path.suffix.lower() == ".zip":
                candidates.extend(
                    self._scan_archive(
                        path,
                        project,
                        os_key,
                        farm_root.name,
                        temp_root,
                        (),
                    )
                )

        unique = self._merge_duplicates(candidates)
        pdf_candidates = self._pdf_candidates(car_root, farm_root, extra_pdfs)
        return {
            "pasta_fazenda": farm_root.name,
            "pdfs": [candidate.to_dict() for candidate in pdf_candidates],
            "camadas": [candidate.to_dict() for candidate in unique],
        }

    def _load_pdf_index(self, data_root: Optional[Path]) -> Dict[str, Dict[str, Any]]:
        """Carrega o indice existente de PDFs, quando disponivel."""
        if data_root is None:
            return {}
        index_path = Path(data_root) / "car_dados.json"
        if not index_path.is_file():
            return {}
        try:
            payload = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as e:
            self._record_error(f"Falha ao ler indice de PDFs {index_path}: {e}")
            return {}

        index: Dict[str, Dict[str, Any]] = {}
        for value in payload.values() if isinstance(payload, dict) else []:
            if not isinstance(value, dict):
                continue
            number = str(value.get("numero_do_car", "") or "").strip().upper()
            if not number:
                continue
            names = [value.get("arquivo_pdf", ""), Path(str(value.get("path_pdf", ""))).name]
            for name in names:
                key = str(name or "").strip().lower()
                if key:
                    index[key] = value
        return index

    def _pdf_candidates(
        self,
        car_root: Path,
        farm_root: Path,
        extra_pdfs: Sequence[Path] = (),
    ) -> List[PdfCandidate]:
        """Localiza PDFs e consolida copias binarias iguais."""
        paths = set(farm_root.rglob("*.pdf"))
        paths.update(extra_pdfs)
        by_fingerprint: Dict[str, PdfCandidate] = {}
        for path in sorted(paths):
            try:
                candidate = self._pdf_candidate(path, car_root, farm_root.name)
            except OSError as e:
                self._record_error(f"Falha ao ler PDF {path}: {e}")
                continue
            current = by_fingerprint.get(candidate.fingerprint)
            if current is None:
                by_fingerprint[candidate.fingerprint] = candidate
                continue
            current.source_paths = sorted(set(current.source_paths + candidate.source_paths))
            if self._pdf_rank(candidate.source_path) < self._pdf_rank(current.source_path):
                current.source_path = candidate.source_path
                current.file_name = candidate.file_name
                current.relative_path = candidate.relative_path
        return sorted(by_fingerprint.values(), key=lambda item: item.file_name.lower())

    def _pdf_candidate(self, path: Path, car_root: Path, farm_folder: str) -> PdfCandidate:
        """Monta os metadados de um PDF sem alterar o documento."""
        file_name = path.name
        indexed_data = self._pdf_index.get(file_name.lower(), {})
        indexed = str(indexed_data.get("numero_do_car", "") or "").strip().upper()
        car_number, number_source = self._pdf_number(path, indexed)
        return PdfCandidate(
            farm_folder=farm_folder,
            relative_path=str(path.relative_to(car_root)),
            file_name=file_name,
            source_path=str(path),
            car_number=car_number,
            car_number_source=number_source,
            fingerprint=self._file_fingerprint(path),
            source_paths=[str(path)],
        )

    def _pdf_number(self, path: Path, indexed: str) -> Tuple[str, str]:
        """Resolve o CAR do documento pelo nome ou pelo indice existente."""
        state_match = re.search(r"\b[A-Z]{2}-\d{7}-[A-Z0-9.]+\b", path.stem, re.IGNORECASE)
        if state_match:
            return state_match.group(0).upper(), "nome_arquivo"
        regional_match = re.search(r"\bCAR[A-Z]{2}\d+\b", path.stem, re.IGNORECASE)
        if regional_match:
            return regional_match.group(0).upper(), "nome_arquivo"
        if indexed:
            return indexed, "car_dados.json"
        return "", ""

    @staticmethod
    def _pdf_rank(path: str) -> Tuple[int, int, str]:
        """Prefere o nome canônico ao nome duplicado com ``(2)``."""
        name = Path(path).stem.lower()
        return (1 if re.search(r"\s\(\d+\)$", name) else 0, len(name), name)

    def _scan_archive(
        self,
        archive_path: Path,
        project: Path,
        os_key: str,
        farm_folder: str,
        temp_root: Path,
        chain: Tuple[str, ...],
        origin_archive: Optional[Path] = None,
    ) -> List[LayerCandidate]:
        """Extrai um ZIP somente para uma pasta temporaria e o inspeciona."""
        if len(chain) >= VerraCarDiscoveryConfig.MAX_ARCHIVE_DEPTH:
            self._record_error(f"Profundidade maxima de ZIP atingida: {archive_path}")
            return []

        target = temp_root / f"archive_{len(list(temp_root.iterdir()))}"
        try:
            target.mkdir(parents=True, exist_ok=False)
            self._safe_extract(archive_path, target)
        except (OSError, ValueError, zipfile.BadZipFile) as e:
            self._record_error(f"Falha ao abrir ZIP {archive_path}: {e}")
            shutil.rmtree(target, ignore_errors=True)
            return []

        candidates: List[LayerCandidate] = []
        next_chain = chain + (archive_path.name,)
        physical_archive = origin_archive or archive_path
        for path in sorted(target.rglob("*")):
            if path.is_file() and path.suffix.lower() == ".shp":
                member = "/".join(next_chain + (str(path.relative_to(target)),))
                candidate = self._read_candidate(
                    path,
                    project,
                    os_key,
                    farm_folder,
                    "zip",
                    physical_archive,
                    Path(member),
                )
                if candidate:
                    candidates.append(candidate)
            if path.is_file() and path.suffix.lower() == ".zip":
                candidates.extend(
                    self._scan_archive(
                        path,
                        project,
                        os_key,
                        farm_folder,
                        temp_root,
                        next_chain,
                        physical_archive,
                    )
                )
        return candidates

    def _read_candidate(
        self,
        shape_path: Path,
        project: Path,
        os_key: str,
        farm_folder: str,
        source_kind: str,
        source_path: Path,
        layer_member: Path,
    ) -> Optional[LayerCandidate]:
        """Lê uma camada e calcula a área sem alterar o arquivo."""
        try:
            gdf = VectorLayerSource.read_geodataframe(
                str(shape_path),
                tool_key=VerraCarDiscoveryConfig.TOOL_KEY,
            )
            area_total = self._area_total(gdf)
            return LayerCandidate(
                os_key=os_key,
                project_name=project.name,
                farm_folder=farm_folder,
                car_number=self._car_number(shape_path, source_path),
                category=self._category(shape_path),
                layer_name=shape_path.stem,
                feature_count=len(gdf),
                crs=str(gdf.crs or ""),
                geometry_types=sorted(str(value) for value in gdf.geom_type.dropna().unique()),
                fields=VectorLayerSource.list_fields(gdf),
                area_total_ha=area_total,
                fingerprint=self._fingerprint(shape_path),
                source_kind=source_kind,
                source_paths=[str(source_path)],
                layer_members=[str(layer_member)],
                primary_source_path=str(source_path),
                primary_layer_member=str(layer_member),
            )
        except (OSError, ValueError, KeyError) as e:
            self._record_error(f"Falha ao ler camada {shape_path}: {e}")
            return None
        except Exception as e:
            self._record_error(f"Falha inesperada ao ler camada {shape_path}: {e}")
            return None

    def _area_total(self, gdf: Any) -> Optional[float]:
        """Calcula a área total em hectares para camadas poligonais."""
        geometry_types = set(str(value) for value in gdf.geom_type.dropna().unique())
        if not geometry_types.issubset({"Polygon", "MultiPolygon"}):
            return None
        measured = VectorLayerMetrics.calculate_area_hectares(
            gdf,
            field_name="AREA_HA",
            precision=4,
            tool_key=VerraCarDiscoveryConfig.TOOL_KEY,
        )
        return round(float(measured["AREA_HA"].sum()), 4)

    def _merge_duplicates(self, candidates: Iterable[LayerCandidate]) -> List[LayerCandidate]:
        """Mantem uma camada por chave logica e consolida fontes repetidas."""
        by_content: Dict[Tuple[str, str, str], LayerCandidate] = {}
        for candidate in candidates:
            content_key = (candidate.car_number, candidate.category, candidate.fingerprint)
            current = by_content.get(content_key)
            if current is None:
                by_content[content_key] = candidate
                continue
            current.source_paths = sorted(set(current.source_paths + candidate.source_paths))
            current.layer_members = sorted(set(current.layer_members + candidate.layer_members))
            current.duplicate_sources = len(current.source_paths)
            if candidate.source_rank < current.source_rank:
                current.source_kind = candidate.source_kind
                current.layer_name = candidate.layer_name
                current.primary_source_path = candidate.primary_source_path
                current.primary_layer_member = candidate.primary_layer_member

        by_logical_key: Dict[Tuple[str, str], List[LayerCandidate]] = {}
        for candidate in by_content.values():
            logical_key = (candidate.car_number or candidate.layer_name, candidate.category)
            by_logical_key.setdefault(logical_key, []).append(candidate)

        selected: List[LayerCandidate] = []
        for group in by_logical_key.values():
            winner = min(group, key=lambda item: (item.source_rank, item.layer_name, item.source_paths))
            winner.conflicting_fingerprints = [
                item.fingerprint for item in group if item.fingerprint != winner.fingerprint
            ]
            selected.append(winner)
        return sorted(selected, key=lambda item: (item.category, item.layer_name, item.car_number))

    @classmethod
    def _category(cls, shape_path: Path) -> str:
        """Normaliza o nome CAR da pasta/camada para a coluna padronizada."""
        for part in reversed(shape_path.parts):
            key = cls._normalize(part.rsplit(".", 1)[0])
            if key in cls.CATEGORY_ALIASES:
                return cls.CATEGORY_ALIASES[key]
        return "OUTRA"

    @classmethod
    def _car_number(cls, shape_path: Path, source_path: Path) -> str:
        """Extrai o numero do CAR quando ele aparece no caminho."""
        parts = list(shape_path.parts) + list(source_path.parts)
        for part in parts:
            value = Path(part).stem.upper()
            state_matches = re.findall(r"[A-Z]{2}-\d{7}-[A-Z0-9.]+", value)
            for match in state_matches:
                if cls.CAR_PATTERN.fullmatch(match):
                    return match
            regional_match = re.search(r"CAR[A-Z]{2}\d+", value)
            if regional_match:
                return regional_match.group(0)
        return ""

    @staticmethod
    def _normalize(value: str) -> str:
        """Normaliza texto para comparacao de nomes de camadas."""
        decomposed = unicodedata.normalize("NFKD", value)
        without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
        return re.sub(r"[^a-z0-9]", "", without_accents.lower())

    @staticmethod
    def _fingerprint(shape_path: Path) -> str:
        """Calcula a assinatura dos arquivos que compoem o shapefile."""
        digest = hashlib.sha256()
        for suffix in (".shp", ".shx", ".dbf", ".prj", ".cpg", ".fix"):
            sidecar = shape_path.with_suffix(suffix)
            if not sidecar.is_file():
                continue
            digest.update(suffix.encode("utf-8"))
            digest.update(sidecar.read_bytes())
        return digest.hexdigest()

    @staticmethod
    def _file_fingerprint(path: Path) -> str:
        """Calcula a assinatura binaria de um arquivo."""
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    @staticmethod
    def _safe_extract(archive_path: Path, target: Path) -> None:
        """Extrai ZIP impedindo caminhos que escapem da pasta temporaria."""
        target_resolved = target.resolve()
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                destination = (target / member.filename).resolve()
                if not destination.is_relative_to(target_resolved):
                    raise ValueError(f"Entrada de ZIP fora do destino: {member.filename}")
            archive.extractall(target)

    def _record_error(self, message: str) -> None:
        """Registra erro no logger e no relatorio."""
        self._errors.append(message)
        self.logger.error(message, code="CAR_DISCOVERY_ERR")


class VerraCarImporter:
    """Materializa um relatorio CAR em uma copia da VERRA_DATA."""

    SIDECAR_SUFFIXES = (".shp", ".shx", ".dbf", ".prj", ".cpg", ".fix")

    def __init__(self, logger: Optional[logging.Logger] = None) -> None:
        self.logger = logger or BaseUtil._get_logger(
            VerraCarDiscoveryConfig.TOOL_KEY,
            self.__class__.__name__,
        )

    def import_report(
        self,
        report: Dict[str, Any],
        target_root: Path,
        allow_real_root: bool = False,
    ) -> Dict[str, Any]:
        """Copia shapes e PDFs para ``<OS>/CARs/<CAR>`` sem sobrescrever dados."""
        target = Path(target_root).expanduser()
        self._guard_target(target, allow_real_root)
        summary = self._empty_summary(target)
        self._flatten_existing_shapes(target, summary)
        for project in report.get("fazendas", []):
            self._import_project(project, target, summary)
        return summary

    @staticmethod
    def _empty_summary(target: Path) -> Dict[str, Any]:
        """Cria o acumulador da importacao."""
        return {
            "modo": "importacao_idempotente",
            "destino": str(target),
            "arquivos_copiados": 0,
            "arquivos_ja_iguais": 0,
            "arquivos_renomeados": 0,
            "arquivos_achatados": 0,
            "arquivos_duplicados_removidos": 0,
            "shapes_importados": 0,
            "pdfs_importados": 0,
            "pdfs_renomeados": 0,
            "conflitos": [],
            "erros": [],
        }

    def _flatten_existing_shapes(self, target: Path, summary: Dict[str, Any]) -> None:
        """Move os arquivos de subpastas de Shapes para a pasta Shapes do CAR."""
        for shapes_root in self._shape_roots(target):
            nested_files = [
                path for path in shapes_root.rglob("*")
                if path.is_file() and path.parent != shapes_root
            ]
            for source in sorted(nested_files):
                self._flatten_shape_file(source, shapes_root / source.name, summary)
            self._remove_empty_shape_directories(shapes_root)

    @staticmethod
    def _shape_roots(target: Path) -> List[Path]:
        """Localiza somente Shapes dentro da estrutura oficial de CARs."""
        roots: List[Path] = []
        for os_folder in sorted(path for path in target.iterdir() if path.is_dir()):
            cars_folder = os_folder / VeraDataStructureUtil.CARS_FOLDER
            if not cars_folder.is_dir():
                continue
            for car_folder in sorted(path for path in cars_folder.iterdir() if path.is_dir()):
                shapes_root = car_folder / "Shapes"
                if shapes_root.is_dir():
                    roots.append(shapes_root)
        return roots

    def _flatten_shape_file(
        self,
        source: Path,
        target: Path,
        summary: Dict[str, Any],
    ) -> None:
        """Move um arquivo de shape sem substituir conteúdo diferente."""
        try:
            if target.is_file():
                if self._same_file(source, target):
                    source.unlink()
                    summary["arquivos_duplicados_removidos"] += 1
                    return
                summary["conflitos"].append({
                    "tipo": "shape_flatten_collision",
                    "origem": str(source),
                    "destino": str(target),
                })
                return
            source.rename(target)
            summary["arquivos_achatados"] += 1
        except OSError as e:
            message = f"Falha ao achatar shape {source} para {target}: {e}"
            self.logger.error(message, code="CAR_IMPORT_SHAPE_FLATTEN_ERR", error=str(e))
            summary["erros"].append(message)

    def _remove_empty_shape_directories(self, shapes_root: Path) -> None:
        """Remove somente subpastas vazias deixadas pelo achatamento."""
        for directory in sorted(
            (path for path in shapes_root.rglob("*") if path.is_dir()),
            key=lambda path: len(path.parts),
            reverse=True,
        ):
            try:
                if not any(directory.iterdir()):
                    directory.rmdir()
            except OSError as e:
                self.logger.error(
                    f"Falha ao remover pasta vazia de Shapes {directory}",
                    code="CAR_IMPORT_SHAPE_DIR_ERR",
                    error=str(e),
                )

    def _guard_target(self, target: Path, allow_real_root: bool) -> None:
        """Impede escrita acidental na VERRA_DATA configurada."""
        configured = VeraDataStructureUtil.root().expanduser().resolve()
        if target.resolve() == configured and not allow_real_root:
            raise PermissionError(
                "Importacao real bloqueada no teste; use uma copia temporaria da VERRA_DATA."
            )

    def _import_project(
        self,
        project: Dict[str, Any],
        target_root: Path,
        summary: Dict[str, Any],
    ) -> None:
        """Importa todos os CARs de uma OS."""
        os_key = str(project.get("os", "")).strip()
        for farm in project.get("fazendas", []):
            layers = farm.get("camadas", [])
            shape_cars = {str(layer.get("numero_car", "")) for layer in layers if layer.get("numero_car")}
            for layer in layers:
                if layer.get("fingerprints_conflitantes"):
                    summary["conflitos"].append({
                        "tipo": "shape_conflitante",
                        "chave": layer.get("chave_unica", ""),
                    })
                    continue
                self._copy_shape(os_key, layer, target_root, summary)
            pdf_ordinals: Dict[Tuple[str, str], int] = {}
            pdfs = sorted(farm.get("pdfs", []), key=lambda item: str(item.get("arquivo", "")).lower())
            for pdf in pdfs:
                target_car = self._pdf_target_car(pdf, shape_cars)
                document_type = CarFileNaming.pdf_type(str(pdf.get("arquivo", "")))
                ordinal_key = (target_car, document_type)
                pdf_ordinals[ordinal_key] = pdf_ordinals.get(ordinal_key, 0) + 1
                self._copy_pdf(
                    os_key,
                    target_car,
                    pdf,
                    pdf_ordinals[ordinal_key],
                    target_root,
                    summary,
                )

    @staticmethod
    def _pdf_target_car(pdf: Dict[str, Any], shape_cars: set[str]) -> str:
        """Escolhe a pasta CAR do PDF sem misturar identificadores."""
        pdf_car = str(pdf.get("numero_car_documento", "")).strip().upper()
        if pdf_car in shape_cars:
            return pdf_car
        if len(shape_cars) == 1:
            return next(iter(shape_cars))
        return pdf_car or "SEM_CAR_IDENTIFICADO"

    def _copy_shape(
        self,
        os_key: str,
        layer: Dict[str, Any],
        target_root: Path,
        summary: Dict[str, Any],
    ) -> None:
        """Copia um conjunto completo de sidecars de shapefile."""
        car_number = self._layer_car_number(layer)
        category = self._safe_component(str(layer.get("categoria", "OUTRA")))
        target_dir = (
            VeraDataStructureUtil.cars_folder(target_root, os_key)
            / self._safe_component(car_number)
            / "Shapes"
        )
        try:
            with tempfile.TemporaryDirectory(prefix="verra_car_import_") as temp:
                shape_path = self._materialize_shape(layer, Path(temp))
                if shape_path is None:
                    summary["erros"].append(f"Shape nao materializado: {layer.get('chave_unica', '')}")
                    return
                copied = self._copy_shape_set(
                    shape_path,
                    target_dir,
                    CarFileNaming.shape_stem(car_number, category),
                    summary,
                )
                if copied:
                    summary["shapes_importados"] += 1
        except (OSError, ValueError) as e:
            message = f"Falha ao importar shape {layer.get('chave_unica', '')}: {e}"
            self.logger.error(message, code="CAR_IMPORT_SHAPE_ERR", error=str(e))
            summary["erros"].append(message)
        except Exception as e:
            message = f"Falha inesperada ao importar shape {layer.get('chave_unica', '')}: {e}"
            self.logger.error(message, code="CAR_IMPORT_SHAPE_FATAL", error=str(e))
            summary["erros"].append(message)

    def _materialize_shape(self, layer: Dict[str, Any], temp_root: Path) -> Optional[Path]:
        """Localiza a camada primaria em disco ou dentro de ZIPs aninhados."""
        source_kind = str(layer.get("fonte_preferencial", ""))
        source = Path(str(layer.get("fonte_primaria", "")))
        if source_kind == "loose":
            return source if source.is_file() else None
        return self._find_shape_in_archive(
            source,
            str(layer.get("categoria", "")),
            str(layer.get("fingerprint", "")),
            temp_root,
        )

    def _find_shape_in_archive(
        self,
        archive_path: Path,
        category: str,
        fingerprint: str,
        temp_root: Path,
        depth: int = 0,
    ) -> Optional[Path]:
        """Extrai recursivamente um ZIP temporario ate achar a camada."""
        if depth >= VerraCarDiscoveryConfig.MAX_ARCHIVE_DEPTH:
            return None
        target = temp_root / f"level_{depth}_{len(list(temp_root.iterdir()))}"
        target.mkdir(parents=True, exist_ok=False)
        VerraCarDiscovery._safe_extract(archive_path, target)
        for shape in sorted(target.rglob("*.shp")):
            if (
                VerraCarDiscovery._category(shape) == category
                and VerraCarDiscovery._fingerprint(shape) == fingerprint
            ):
                return shape
        for nested in sorted(target.rglob("*.zip")):
            match = self._find_shape_in_archive(
                nested,
                category,
                fingerprint,
                temp_root,
                depth + 1,
            )
            if match is not None:
                return match
        return None

    def _copy_shape_set(
        self,
        shape_path: Path,
        target_dir: Path,
        target_stem: str,
        summary: Dict[str, Any],
    ) -> bool:
        """Copia os sidecars disponíveis sem substituir divergências."""
        found = False
        for suffix in self.SIDECAR_SUFFIXES:
            source = shape_path.with_suffix(suffix)
            if not source.is_file():
                continue
            found = True
            self._copy_file(source, target_dir / f"{target_stem}{suffix}", summary)
        return found

    def _copy_pdf(
        self,
        os_key: str,
        car_number: str,
        pdf: Dict[str, Any],
        ordinal: int,
        target_root: Path,
        summary: Dict[str, Any],
    ) -> None:
        """Copia ou renomeia um PDF para o nome padrao do CAR."""
        source = Path(str(pdf.get("fonte_primaria", "")))
        target_dir = (
            VeraDataStructureUtil.cars_folder(target_root, os_key)
            / self._safe_component(car_number)
            / "PDF"
        )
        target_name = CarFileNaming.pdf_file_name(
            car_number,
            str(pdf.get("arquivo", source.name)),
            ordinal,
        )
        target = target_dir / target_name
        if target.is_file():
            if self._same_file(source, target):
                summary["arquivos_ja_iguais"] += 1
                return
            target = self._next_pdf_target(target_dir, car_number, str(pdf.get("arquivo", source.name)), ordinal, source)
        if self._rename_existing_pdf(source, target, summary):
            summary["arquivos_renomeados"] += 1
            summary["pdfs_renomeados"] += 1
            return
        if self._copy_file(source, target, summary):
            summary["pdfs_importados"] += 1

    def _next_pdf_target(
        self,
        target_dir: Path,
        car_number: str,
        original_name: str,
        ordinal: int,
        source: Path,
    ) -> Path:
        """Encontra um nome livre sem substituir outro documento."""
        current = ordinal
        while True:
            candidate = target_dir / CarFileNaming.pdf_file_name(car_number, original_name, current)
            if not candidate.is_file() or self._same_file(source, candidate):
                return candidate
            current += 1

    def _rename_existing_pdf(self, source: Path, target: Path, summary: Dict[str, Any]) -> bool:
        """Migra um PDF antigo para o nome padrao apenas quando o hash coincide."""
        if target.exists() or not target.parent.exists():
            return False
        source_hash = VerraCarDiscovery._file_fingerprint(source)
        for existing in sorted(target.parent.glob("*.pdf")):
            if existing == target:
                continue
            try:
                if VerraCarDiscovery._file_fingerprint(existing) != source_hash:
                    continue
                existing.rename(target)
                return True
            except OSError as e:
                message = f"Falha ao padronizar PDF {existing} para {target}: {e}"
                self.logger.error(message, code="CAR_IMPORT_PDF_RENAME_ERR", error=str(e))
                summary["erros"].append(message)
                return False
        return False

    @staticmethod
    def _same_file(source: Path, target: Path) -> bool:
        """Compara arquivos por assinatura binaria."""
        return VerraCarDiscovery._file_fingerprint(source) == VerraCarDiscovery._file_fingerprint(target)

    def _copy_file(self, source: Path, target: Path, summary: Dict[str, Any]) -> bool:
        """Copia um arquivo ou marca conflito sem sobrescrever o destino."""
        try:
            if target.is_file():
                if VerraCarDiscovery._file_fingerprint(source) == VerraCarDiscovery._file_fingerprint(target):
                    summary["arquivos_ja_iguais"] += 1
                    return False
                summary["conflitos"].append({
                    "tipo": "arquivo_diferente",
                    "origem": str(source),
                    "destino": str(target),
                })
                return False
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            summary["arquivos_copiados"] += 1
            return True
        except OSError as e:
            message = f"Falha ao copiar {source} para {target}: {e}"
            self.logger.error(message, code="CAR_IMPORT_COPY_ERR", error=str(e))
            summary["erros"].append(message)
            return False

    @staticmethod
    def _safe_component(value: str) -> str:
        """Normaliza um componente de caminho para o Windows."""
        return CarFileNaming.safe_component(value)

    @staticmethod
    def _layer_car_number(layer: Dict[str, Any]) -> str:
        """Gera uma pasta estável para shape sem CAR legível, evitando colisões."""
        car_number = str(layer.get("numero_car", "")).strip().upper()
        if car_number:
            return car_number
        fingerprint = str(layer.get("fingerprint", "")).strip().upper()
        return f"SEM_CAR_IDENTIFICADO_{fingerprint[:12] or 'SEM_HASH'}"


class CarResumoWorkbook:
    """Atualiza a aba de CARs e os totais por OS do resumo existente."""

    CARS_SHEET = "CARs"
    SUMMARY_SHEET = "Resumo"
    CARS_HEADERS = (
        "OS",
        "FAZENDA",
        "CAR",
        "CAR DO DOCUMENTO",
        "AREA TOTAL CAR (ha)",
        "AREA CONSOLIDADA (ha)",
        "AREA APP (ha)",
        "AREA USO RESTRITO (ha)",
        "AREA RESERVA LEGAL (ha)",
        "SHAPE AREA APP (ha)",
        "SHAPE AREA USO RESTRITO (ha)",
        "SHAPE AREA IMOVEL (ha)",
        "SHAPE COBERTURA SOLO (ha)",
        "SHAPE AREA RESERVA LEGAL (ha)",
        "PDF",
        "STATUS",
    )
    SUMMARY_HEADERS = (
        "QTD CARs",
        "AREA TOTAL CAR (ha)",
        "AREA CONSOLIDADA CAR (ha)",
        "AREA APP CAR (ha)",
        "AREA USO RESTRITO CAR (ha)",
        "AREA RESERVA LEGAL CAR (ha)",
        "SHAPE AREA IMOVEL (ha)",
        "SHAPE COBERTURA SOLO (ha)",
    )
    DOCUMENT_FIELDS = {
        "AREA TOTAL CAR (ha)": "area_total_ha",
        "AREA CONSOLIDADA (ha)": "area_consolidada_ha",
        "AREA APP (ha)": "area_app_ha",
        "AREA USO RESTRITO (ha)": "area_uso_restrito_ha",
        "AREA RESERVA LEGAL (ha)": "area_reserva_legal_ha",
    }
    SHAPE_FIELDS = {
        "SHAPE AREA APP (ha)": "APP",
        "SHAPE AREA USO RESTRITO (ha)": "USO_RESTRITO",
        "SHAPE AREA IMOVEL (ha)": "AREA_IMOVEL",
        "SHAPE COBERTURA SOLO (ha)": "COBERTURA_SOLO",
        "SHAPE AREA RESERVA LEGAL (ha)": "RESERVA_LEGAL",
    }

    def __init__(self, logger: Optional[logging.Logger] = None) -> None:
        self.logger = logger or BaseUtil._get_logger(
            VerraCarDiscoveryConfig.TOOL_KEY,
            self.__class__.__name__,
        )

    def update(self, report: Dict[str, Any], data_root: Path) -> Dict[str, Any]:
        """Atualiza ``resumo_os.xlsx`` atomicamente e preserva as demais abas."""
        root = Path(data_root).expanduser()
        workbook_path = root / "resumo_os.xlsx"
        if not workbook_path.is_file():
            raise FileNotFoundError(f"Planilha de resumo nao encontrada: {workbook_path}")

        records = self._build_records(report, root)
        workbook = load_workbook(workbook_path)
        self._replace_cars_sheet(workbook, records)
        summary_rows = self._update_summary_sheet(workbook, records)
        self._save_atomic(workbook, workbook_path)
        return {
            "arquivo": str(workbook_path),
            "aba_cars": self.CARS_SHEET,
            "linhas_cars": len(records),
            "linhas_resumo_atualizadas": summary_rows,
        }

    def _build_records(self, report: Dict[str, Any], data_root: Path) -> List[Dict[str, Any]]:
        """Cria uma linha por CAR logico, mesmo quando a OS tem varias fazendas."""
        pdf_index = self._load_pdf_data(data_root)
        records: List[Dict[str, Any]] = []
        for project in report.get("fazendas", []):
            os_key = str(project.get("os", "")).strip()
            for farm in project.get("fazendas", []):
                layers = list(farm.get("camadas", []))
                pdfs = list(farm.get("pdfs", []))
                shape_cars = {str(layer.get("numero_car", "")).strip().upper() for layer in layers}
                shape_cars.discard("")
                grouped: Dict[str, List[Dict[str, Any]]] = {}
                for layer in layers:
                    car_number = self._layer_car_number(layer)
                    grouped.setdefault(car_number, []).append(layer)

                if not grouped:
                    for pdf in pdfs:
                        car_number = VerraCarImporter._pdf_target_car(pdf, set())
                        grouped.setdefault(car_number, [])
                if not grouped:
                    grouped["SEM_CAR_IDENTIFICADO"] = []

                for car_number, car_layers in sorted(grouped.items()):
                    pdf = self._select_pdf(pdfs, car_number, shape_cars, len(grouped))
                    original_pdf_name = str(pdf.get("arquivo", "")) if pdf else ""
                    pdf_name = (
                        CarFileNaming.pdf_file_name(car_number, original_pdf_name)
                        if original_pdf_name
                        else ""
                    )
                    pdf_data = pdf_index.get(original_pdf_name.lower(), {}) if original_pdf_name else {}
                    record = {
                        "OS": os_key,
                        "FAZENDA": str(farm.get("pasta_fazenda", "")),
                        "CAR": car_number,
                        "CAR DO DOCUMENTO": str(pdf.get("numero_car_documento", "")) if pdf else "",
                        "PDF": pdf_name,
                        "STATUS": self._status(car_layers, pdf),
                    }
                    for header, field_name in self.DOCUMENT_FIELDS.items():
                        record[header] = self._number(pdf_data.get(field_name))
                    for header, category in self.SHAPE_FIELDS.items():
                        record[header] = self._shape_area(car_layers, category)
                    if record["AREA TOTAL CAR (ha)"] is None:
                        record["AREA TOTAL CAR (ha)"] = self._shape_area(car_layers, "AREA_IMOVEL")
                    records.append(record)
        return sorted(records, key=lambda item: (self._sort_os(str(item["OS"])), str(item["FAZENDA"]), str(item["CAR"])))

    @staticmethod
    def _load_pdf_data(data_root: Path) -> Dict[str, Dict[str, Any]]:
        """Carrega campos numericos ja extraidos do inventario de PDFs."""
        index_path = data_root / "car_dados.json"
        if not index_path.is_file():
            return {}
        try:
            payload = json.loads(index_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return {}
        result: Dict[str, Dict[str, Any]] = {}
        for value in payload.values() if isinstance(payload, dict) else []:
            if not isinstance(value, dict):
                continue
            names = [value.get("arquivo_pdf", ""), Path(str(value.get("path_pdf", ""))).name]
            for name in names:
                key = str(name or "").strip().lower()
                if key:
                    result[key] = value
        return result

    @staticmethod
    def _select_pdf(
        pdfs: Sequence[Dict[str, Any]],
        car_number: str,
        shape_cars: set[str],
        logical_group_count: int,
    ) -> Optional[Dict[str, Any]]:
        """Relaciona o PDF por CAR e usa a regra de uma unica camada quando necessario."""
        exact = [
            pdf for pdf in pdfs
            if str(pdf.get("numero_car_documento", "")).strip().upper() == car_number
        ]
        if exact:
            return exact[0]
        if len(shape_cars) == 1 and pdfs:
            return pdfs[0]
        if logical_group_count == 1 and len(pdfs) == 1:
            return pdfs[0]
        return None

    @staticmethod
    def _layer_car_number(layer: Dict[str, Any]) -> str:
        """Gera uma chave estável para shape sem CAR legível, evitando colisões."""
        car_number = str(layer.get("numero_car", "")).strip().upper()
        if car_number:
            return car_number
        fingerprint = str(layer.get("fingerprint", "")).strip().upper()
        return f"SEM_CAR_IDENTIFICADO_{fingerprint[:12] or 'SEM_HASH'}"

    @staticmethod
    def _status(layers: Sequence[Dict[str, Any]], pdf: Optional[Dict[str, Any]]) -> str:
        """Resume a cobertura documental do CAR."""
        if any(layer.get("fingerprints_conflitantes") for layer in layers):
            return "CONFLITO"
        if layers and pdf:
            return "SHAPES_E_PDF"
        if layers:
            return "SHAPES_SEM_PDF"
        if pdf:
            return "SOMENTE_PDF"
        return "SEM_DOCUMENTO"

    @classmethod
    def _shape_area(cls, layers: Sequence[Dict[str, Any]], category: str) -> Optional[float]:
        """Retorna a area da categoria, sem somar camadas repetidas."""
        values = [
            cls._number(layer.get("area_total_ha"))
            for layer in layers
            if str(layer.get("categoria", "")) == category
        ]
        values = [value for value in values if value is not None]
        return round(values[0], 4) if values else None

    @staticmethod
    def _number(value: Any) -> Optional[float]:
        """Converte numeros brasileiros e numeros JSON para hectares."""
        if value is None or value == "":
            return None
        if isinstance(value, (int, float)):
            return round(float(value), 4)
        text = str(value).strip().replace("\u00a0", " ")
        if not text:
            return None
        try:
            if "," in text and text.rfind(",") > text.rfind("."):
                text = text.replace(".", "").replace(",", ".")
            else:
                text = text.replace(",", "")
            return round(float(text), 4)
        except ValueError:
            return None

    @staticmethod
    def _sort_os(value: str) -> Tuple[int, str]:
        return (int(value) if value.isdigit() else 10**9, value)

    def _replace_cars_sheet(self, workbook: Any, records: Sequence[Dict[str, Any]]) -> None:
        """Recria somente a aba solicitada, mantendo as outras abas intactas."""
        if self.CARS_SHEET in workbook.sheetnames:
            del workbook[self.CARS_SHEET]
        index = 1 if self.SUMMARY_SHEET in workbook.sheetnames else 0
        worksheet = workbook.create_sheet(self.CARS_SHEET, index=index)
        worksheet.append(self.CARS_HEADERS)
        for record in records:
            worksheet.append([record.get(header) for header in self.CARS_HEADERS])
        self._style_table(worksheet, len(self.CARS_HEADERS), len(records) + 1)

    def _update_summary_sheet(self, workbook: Any, records: Sequence[Dict[str, Any]]) -> int:
        """Adiciona os totais CAR ao lado do resumo existente, sem apagar seus valores."""
        worksheet = workbook[self.SUMMARY_SHEET] if self.SUMMARY_SHEET in workbook.sheetnames else workbook.create_sheet(self.SUMMARY_SHEET, 0)
        header_map = {
            self._header_key(cell.value): cell.column
            for cell in worksheet[1]
            if cell.value is not None
        }
        os_column = header_map.get("OS")
        if os_column is None:
            os_column = worksheet.max_column + 1
            worksheet.cell(row=1, column=os_column, value="OS")
            worksheet.cell(row=1, column=os_column).font = Font(bold=True)

        columns: Dict[str, int] = {}
        for header in self.SUMMARY_HEADERS:
            column = header_map.get(self._header_key(header))
            if column is None:
                column = worksheet.max_column + 1
                worksheet.cell(row=1, column=column, value=header)
                worksheet.cell(row=1, column=column).font = Font(bold=True)
            columns[header] = column

        row_by_os: Dict[str, int] = {}
        for row in range(2, worksheet.max_row + 1):
            value = worksheet.cell(row=row, column=os_column).value
            if value is not None and str(value).strip():
                row_by_os[str(value).strip()] = row

        totals = self._totals_by_os(records)
        for os_key in sorted(totals, key=self._sort_os):
            row = row_by_os.get(os_key)
            if row is None:
                row = worksheet.max_row + 1
                worksheet.cell(row=row, column=os_column, value=os_key)
                row_by_os[os_key] = row
            for header, value in totals[os_key].items():
                worksheet.cell(row=row, column=columns[header], value=value)

        for row in range(2, worksheet.max_row + 1):
            worksheet.cell(row=row, column=os_column).number_format = "@"
            worksheet.cell(row=row, column=columns["QTD CARs"]).number_format = "0"
            for header in self.SUMMARY_HEADERS[1:]:
                worksheet.cell(row=row, column=columns[header]).number_format = "#,##0.00"
        return len(totals)

    def _totals_by_os(self, records: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """Agrega valores de todos os CARs para alimentar a aba Resumo."""
        totals: Dict[str, Dict[str, Any]] = {}
        for record in records:
            os_key = str(record.get("OS", "")).strip()
            if not os_key:
                continue
            if os_key not in totals:
                totals[os_key] = {header: 0.0 for header in self.SUMMARY_HEADERS}
                totals[os_key]["QTD CARs"] = 0
            totals[os_key]["QTD CARs"] += 1
            totals[os_key]["AREA TOTAL CAR (ha)"] += self._number(record.get("AREA TOTAL CAR (ha)")) or 0.0
            totals[os_key]["AREA CONSOLIDADA CAR (ha)"] += self._number(record.get("AREA CONSOLIDADA (ha)")) or 0.0
            totals[os_key]["AREA APP CAR (ha)"] += self._number(record.get("AREA APP (ha)")) or 0.0
            totals[os_key]["AREA USO RESTRITO CAR (ha)"] += self._number(record.get("AREA USO RESTRITO (ha)")) or 0.0
            totals[os_key]["AREA RESERVA LEGAL CAR (ha)"] += self._number(record.get("AREA RESERVA LEGAL (ha)")) or 0.0
            totals[os_key]["SHAPE AREA IMOVEL (ha)"] += self._number(record.get("SHAPE AREA IMOVEL (ha)")) or 0.0
            totals[os_key]["SHAPE COBERTURA SOLO (ha)"] += self._number(record.get("SHAPE COBERTURA SOLO (ha)")) or 0.0
        for values in totals.values():
            for header in self.SUMMARY_HEADERS[1:]:
                values[header] = round(values[header], 4)
        return totals

    @staticmethod
    def _header_key(value: Any) -> str:
        return re.sub(r"\s+", " ", str(value or "").strip()).upper()

    @staticmethod
    def _style_table(worksheet: Any, column_count: int, row_count: int) -> None:
        """Aplica somente o estilo minimo compatível com a planilha atual."""
        for cell in worksheet[1]:
            cell.font = Font(bold=True)
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = f"A1:P{max(row_count, 1)}"
        for column in range(1, column_count + 1):
            worksheet.column_dimensions[chr(64 + column) if column <= 26 else f"A{column - 26}"].width = 18
        for row in range(2, row_count + 1):
            worksheet.cell(row=row, column=1).number_format = "@"
            for column in range(5, 15):
                worksheet.cell(row=row, column=column).number_format = "#,##0.00"

    @staticmethod
    def _save_atomic(workbook: Any, path: Path) -> None:
        """Salva a planilha por arquivo temporario e troca atomica."""
        descriptor, temporary_name = tempfile.mkstemp(prefix=f"{path.stem}_", suffix=".xlsx", dir=path.parent)
        os.close(descriptor)
        temporary = Path(temporary_name)
        try:
            workbook.save(temporary)
            os.replace(temporary, path)
        finally:
            if temporary.exists():
                temporary.unlink()


def configured_paths() -> Tuple[Path, Path]:
    """Resolve as pastas pelas preferencias oficiais do projeto."""
    preferences = Preferences.load_tool_prefs(
        ToolKey.PROJECT_STRUCTURE,
        caller_tool_key=VerraCarDiscoveryConfig.TOOL_KEY,
    )
    mother_text = str(preferences.get("mother_folder", "") or "").strip()
    if not mother_text:
        raise ValueError("A preferencia ProjectStructure.mother_folder esta vazia.")
    return Path(mother_text).expanduser(), VeraDataStructureUtil.root()


def main() -> int:
    """Descobre, importa e atualiza o resumo das OS encontradas."""
    logger = BaseUtil._get_logger(
        VerraCarDiscoveryConfig.TOOL_KEY,
        "VerraCarDiscoveryTest",
    )
    try:
        mother_root, data_root = configured_paths()
        report = VerraCarDiscovery(logger).scan(
            mother_root,
            data_root=data_root,
        )
        import_summary = VerraCarImporter(logger).import_report(
            report,
            data_root,
            allow_real_root=True,
        )
        workbook_summary = CarResumoWorkbook(logger).update(report, data_root)
        result = {
            "descoberta": report,
            "importacao": import_summary,
            "resumo_os": workbook_summary,
        }
        sys.stdout.write(json.dumps(result, ensure_ascii=True, indent=2))
        sys.stdout.write("\n")
        return 0
    except Exception as e:
        logger.error("Falha no teste de descoberta CAR", code="CAR_DISCOVERY_FATAL", error=str(e))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
