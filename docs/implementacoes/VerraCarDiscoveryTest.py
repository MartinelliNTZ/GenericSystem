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
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from openpyxl import load_workbook
from openpyxl.styles import Font
from shapely.ops import unary_union

try:
    from shapely.validation import make_valid
except ImportError:  # compatibilidade com Shapely antigo
    make_valid = None

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from core.enum.ToolKey import ToolKey
from utils.BaseUtil import BaseUtil
from utils.Preferences import Preferences
from utils.ProjectStructureUtil import ProjectStructureUtil
from utils.VeraDataStructureUtil import VeraDataStructureUtil
from utils.vector.VectorLayerSource import VectorLayerSource

try:
    import rarfile
except ImportError:
    rarfile = None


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
    conflict_details: List[Dict[str, Any]] = field(default_factory=list)
    feature_fingerprint: str = ""
    geometry_fingerprint: str = ""

    @property
    def source_rank(self) -> int:
        """Prioriza a fonte original compactada sobre shape solto."""
        return 0 if self.source_kind == "archive" else 1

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
            "detalhes_conflito": self.conflict_details,
            "fingerprint_feicoes": self.feature_fingerprint,
            "fingerprint_geometrias": self.geometry_fingerprint,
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
        "app": "APP",
        "areadeusorestrito": "USO_RESTRITO",
        "areadoimovel": "AREA_IMOVEL",
        "coberturadosolo": "COBERTURA_SOLO",
        "reservalegal": "RESERVA_LEGAL",
        "areaconsolidada": "AREA_CONSOLIDADA",
        "servidaoadministrativa": "SERVIDAO_ADMINISTRATIVA",
        "marcadores": "MARCADORES",
        "marcadoresareadepreservacaopermanente": "MARCADORES",
    }
    VALID_CATEGORIES = frozenset(
        {
            "APP",
            "USO_RESTRITO",
            "AREA_IMOVEL",
            "COBERTURA_SOLO",
            "RESERVA_LEGAL",
            "AREA_CONSOLIDADA",
            "SERVIDAO_ADMINISTRATIVA",
            "MARCADORES",
            "CAR_COMPLETO",
        }
    )
    IGNORED_PATH_PARTS = frozenset({"terraid"})
    CAR_PATTERN = re.compile(r"^[A-Z]{2}-\d{7}-[A-Z0-9.]+$", re.IGNORECASE)

    def __init__(self, logger: Optional[logging.Logger] = None) -> None:
        self.logger = logger or BaseUtil._get_logger(
            VerraCarDiscoveryConfig.TOOL_KEY,
            self.__class__.__name__,
        )
        self._errors: List[str] = []
        self._ignored_layers: List[Dict[str, str]] = []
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
        self._ignored_layers = []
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
            "camadas_ignoradas": list(self._ignored_layers),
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
                "os": os_key,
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
            if path.is_file() and self._is_archive(path):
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
            "os": os_key,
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
        """Extrai um ZIP/RAR somente para uma pasta temporaria e o inspeciona."""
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
        except Exception as e:
            self._record_error(f"Falha ao abrir arquivo compactado {archive_path}: {e}")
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
                    "archive",
                    physical_archive,
                    Path(member),
                )
                if candidate:
                    candidates.append(candidate)
            if path.is_file() and self._is_archive(path):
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

    @staticmethod
    def _is_archive(path: Path) -> bool:
        """Reconhece os formatos compactados usados nas pastas CAR."""
        return path.suffix.lower() in {".zip", ".rar"}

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
            if self._is_ignored_shape(shape_path, source_path):
                self._ignored_layers.append(
                    {
                        "os": os_key,
                        "pasta_fazenda": farm_folder,
                        "origem": str(source_path),
                        "membro": str(layer_member),
                        "motivo": self._ignored_shape_reason(shape_path, source_path),
                    }
                )
                return None
            gdf = VectorLayerSource.read_geodataframe(
                str(shape_path),
                tool_key=VerraCarDiscoveryConfig.TOOL_KEY,
            )
            category = self._category(shape_path)
            if category not in self.VALID_CATEGORIES:
                self._ignored_layers.append(
                    {
                        "os": os_key,
                        "pasta_fazenda": farm_folder,
                        "origem": str(source_path),
                        "membro": str(layer_member),
                        "motivo": f"categoria_nao_utilizada:{category}",
                    }
                )
                return None
            area_total = self._area_total(gdf)
            return LayerCandidate(
                os_key=os_key,
                project_name=project.name,
                farm_folder=farm_folder,
                car_number=self._car_number(shape_path, source_path, gdf),
                category=category,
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
                feature_fingerprint=self._feature_fingerprint(gdf),
                geometry_fingerprint=self._geometry_fingerprint(gdf),
            )
        except (OSError, ValueError, KeyError) as e:
            self._record_error(f"Falha ao ler camada {shape_path}: {e}")
            return None
        except Exception as e:
            self._record_error(f"Falha inesperada ao ler camada {shape_path}: {e}")
            return None

    def _area_total(self, gdf: Any) -> Optional[float]:
        """Calcula a area espacial unica em hectares para camadas poligonais.

        Feicoes iguais ou sobrepostas nao podem ser somadas duas vezes no
        resumo. A fonte compactada permanece intacta; somente a metrica usa
        a uniao espacial das geometrias.
        """
        geometry_types = set(str(value) for value in gdf.geom_type.dropna().unique())
        if not geometry_types.issubset({"Polygon", "MultiPolygon"}):
            return None
        if gdf.crs is None:
            return None

        geometry_frame = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
        geometries = list(geometry_frame.geometry)
        if not geometries:
            return None

        valid_geometries = []
        for geometry in geometries:
            if geometry.is_valid:
                valid_geometries.append(geometry)
                continue
            try:
                repaired = make_valid(geometry) if make_valid else geometry.buffer(0)
            except Exception:
                repaired = geometry.buffer(0)
            if repaired is not None and not repaired.is_empty:
                valid_geometries.append(repaired)
        if not valid_geometries:
            return None

        target_crs = (
            gdf.estimate_utm_crs()
            if getattr(gdf.crs, "is_geographic", False)
            else gdf.crs
        )
        if target_crs is None:
            target_crs = "EPSG:6933"
        projected = geometry_frame.copy()
        projected["geometry"] = valid_geometries
        projected = projected.to_crs(target_crs)
        unique_geometry = unary_union(
            [
                geometry
                for geometry in projected.geometry
                if geometry is not None and not geometry.is_empty
            ]
        )
        return round(float(unique_geometry.area) / 10000.0, 4)

    def _merge_duplicates(self, candidates: Iterable[LayerCandidate]) -> List[LayerCandidate]:
        """Mantem uma camada por chave logica e consolida fontes repetidas."""
        by_content: Dict[Tuple[str, str, str], LayerCandidate] = {}
        for candidate in candidates:
            content_key = (self._car_identity(candidate.car_number), candidate.category, candidate.fingerprint)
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
            logical_key = (
                self._car_identity(candidate.car_number) or candidate.layer_name,
                candidate.category,
            )
            by_logical_key.setdefault(logical_key, []).append(candidate)

        selected: List[LayerCandidate] = []
        for group in by_logical_key.values():
            winner = min(group, key=lambda item: (item.source_rank, item.layer_name, item.source_paths))
            winner.conflicting_fingerprints = [
                item.fingerprint for item in group if item.fingerprint != winner.fingerprint
            ]
            winner.conflict_details = [
                self._candidate_comparison(item, winner)
                for item in sorted(group, key=lambda value: (value.source_rank, value.layer_name, value.source_paths))
            ] if len(group) > 1 else []
            selected.append(winner)
        return sorted(selected, key=lambda item: (item.category, item.layer_name, item.car_number))

    @classmethod
    def _category(cls, shape_path: Path) -> str:
        """Normaliza o nome CAR da pasta/camada para a coluna padronizada."""
        for part in reversed(shape_path.parts):
            key = cls._normalize(part.rsplit(".", 1)[0])
            if "marcadores" in key:
                return "MARCADORES"
            if "servidaoadministrativa" in key:
                return "SERVIDAO_ADMINISTRATIVA"
            if "areaconsolidada" in key:
                return "AREA_CONSOLIDADA"
            if "areadoimovel" in key or "areaimovel" in key:
                return "AREA_IMOVEL"
            if key.startswith("carcompleto"):
                return "CAR_COMPLETO"
            if key.startswith("car") and key not in {"car", "cars"}:
                return "CAR_COMPLETO"
            if key in cls.CATEGORY_ALIASES:
                return cls.CATEGORY_ALIASES[key]
        return "OUTRA"

    @classmethod
    def _car_number(cls, shape_path: Path, source_path: Path, gdf: Any) -> str:
        """Extrai o CAR primeiro da tabela e depois dos caminhos."""
        for field_name in getattr(gdf, "columns", []):
            if not cls._is_car_field(field_name):
                continue
            for value in gdf[field_name].dropna().tolist():
                car_number = cls._extract_car_number(str(value))
                if car_number:
                    return car_number
        parts = list(shape_path.parts) + list(source_path.parts)
        for part in parts:
            value = Path(part).stem.upper()
            car_number = cls._extract_car_number(value)
            if car_number:
                return car_number
        return ""

    @classmethod
    def _is_car_field(cls, field_name: Any) -> bool:
        """Identifica campos de recibo/CAR sem depender de uma grafia unica."""
        key = cls._normalize(str(field_name))
        return key in {
            "recibo",
            "car",
            "numerocar",
            "codimovel",
            "codigoimovel",
            "codigocar",
            "carcodigo",
        } or "recibo" in key

    @classmethod
    def _extract_car_number(cls, value: str) -> str:
        """Extrai o identificador CAR de texto com ou sem pontuacao."""
        compact = re.sub(r"\s+", "", value.strip().upper())
        state_match = re.search(r"[A-Z]{2}-\d{7}-[A-Z0-9.]+", compact)
        if state_match and cls.CAR_PATTERN.fullmatch(state_match.group(0)):
            return state_match.group(0)
        regional_match = re.search(r"CAR[A-Z]{2}\d+", compact)
        if regional_match:
            return regional_match.group(0)
        return ""

    @classmethod
    def _car_identity(cls, value: str) -> str:
        """Cria uma chave de comparacao que ignora pontos e separadores."""
        return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())

    @classmethod
    def _is_ignored_shape(cls, shape_path: Path, source_path: Path) -> bool:
        """Ignora TerraID e o shape geral CAR_UISA_SHP."""
        parts = [cls._normalize(part) for part in (*shape_path.parts, *source_path.parts)]
        if any(part in cls.IGNORED_PATH_PARTS for part in parts):
            return True
        return cls._normalize(shape_path.stem) == "caruisashp"

    @classmethod
    def _ignored_shape_reason(cls, shape_path: Path, source_path: Path) -> str:
        """Explica por que uma camada nao representa um CAR individual."""
        if any(cls._normalize(part) in cls.IGNORED_PATH_PARTS for part in (*shape_path.parts, *source_path.parts)):
            return "pasta_terraid"
        if cls._normalize(shape_path.stem) == "caruisashp":
            return "camada_geral_car_uisa"
        return "camada_ignorada"

    @staticmethod
    def _feature_fingerprint(gdf: Any) -> str:
        """Assina feicoes e atributos independentemente da ordem das linhas."""
        values: List[str] = []
        columns = [column for column in gdf.columns if column != "geometry"]
        for _, row in gdf.iterrows():
            geometry = row.get("geometry")
            geometry_value = geometry.wkb_hex if geometry is not None and not geometry.is_empty else ""
            attributes = [str(row.get(column, "")) for column in columns]
            values.append(json.dumps([geometry_value, attributes], ensure_ascii=False, default=str))
        return hashlib.sha256("\n".join(sorted(values)).encode("utf-8")).hexdigest()

    @staticmethod
    def _geometry_fingerprint(gdf: Any) -> str:
        """Assina somente as geometrias, independentemente da ordem."""
        values = []
        for geometry in gdf.geometry:
            values.append(geometry.wkb_hex if geometry is not None and not geometry.is_empty else "")
        return hashlib.sha256("\n".join(sorted(values)).encode("utf-8")).hexdigest()

    @staticmethod
    def _candidate_comparison(candidate: LayerCandidate, winner: LayerCandidate) -> Dict[str, Any]:
        """Retorna os dados necessários para explicar um conflito."""
        return {
            "fonte": candidate.source_kind,
            "origens": sorted(candidate.source_paths),
            "membros": sorted(candidate.layer_members),
            "camada": candidate.layer_name,
            "numero_car": candidate.car_number,
            "categoria": candidate.category,
            "feicoes": candidate.feature_count,
            "area_total_ha": candidate.area_total_ha,
            "crs": candidate.crs,
            "tipos_geometria": candidate.geometry_types,
            "campos": candidate.fields,
            "fingerprint": candidate.fingerprint,
            "fingerprint_feicoes": candidate.feature_fingerprint,
            "fingerprint_geometrias": candidate.geometry_fingerprint,
            "igual_ao_vencedor": candidate.fingerprint == winner.fingerprint,
            "feicoes_iguais_ao_vencedor": candidate.feature_fingerprint == winner.feature_fingerprint,
            "geometrias_iguais_ao_vencedor": candidate.geometry_fingerprint == winner.geometry_fingerprint,
        }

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
        """Extrai ZIP/RAR impedindo caminhos que escapem da pasta temporaria."""
        target_resolved = target.resolve()
        if archive_path.suffix.lower() == ".zip":
            with zipfile.ZipFile(archive_path) as archive:
                for member in archive.infolist():
                    destination = (target / member.filename).resolve()
                    if not destination.is_relative_to(target_resolved):
                        raise ValueError(f"Entrada de ZIP fora do destino: {member.filename}")
                archive.extractall(target)
            return
        if rarfile is None:
            raise OSError("Suporte a RAR indisponivel: instale o pacote rarfile e o utilitario UnRAR.")
        with rarfile.RarFile(archive_path) as archive:
            for member in archive.infolist():
                destination = (target / member.filename).resolve()
                if not destination.is_relative_to(target_resolved):
                    raise ValueError(f"Entrada de RAR fora do destino: {member.filename}")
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
        self._remove_legacy_other_shapes(target, summary)
        for project in report.get("fazendas", []):
            self._import_project(project, target, summary)
        self._remove_resolved_legacy_shapes(report, target, summary)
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
            "arquivos_substituidos_por_arquivo_original": 0,
            "shapes_importados": 0,
            "pdfs_importados": 0,
            "pdfs_renomeados": 0,
            "shapes_sem_car_ignorados": 0,
            "pdfs_sem_car_ignorados": 0,
            "pastas_legadas_reconciliadas": 0,
            "shapes_outros_removidos": 0,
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

    def _remove_resolved_legacy_shapes(
        self,
        report: Dict[str, Any],
        target: Path,
        summary: Dict[str, Any],
    ) -> None:
        """Remove shapes legados quando o CAR real ja foi resolvido e importado."""
        fingerprints_by_os: Dict[str, set[str]] = {}
        for project in report.get("fazendas", []):
            os_key = str(project.get("os", "")).strip()
            fingerprints = fingerprints_by_os.setdefault(os_key, set())
            for farm in project.get("fazendas", []):
                for layer in farm.get("camadas", []):
                    if not VerraCarImporter._is_real_car(str(layer.get("numero_car", ""))):
                        continue
                    fingerprint = str(layer.get("fingerprint", "")).strip()
                    if fingerprint:
                        fingerprints.add(fingerprint)
                    fingerprints.update(str(value).strip() for value in layer.get("fingerprints_conflitantes", []))

        for os_key, fingerprints in fingerprints_by_os.items():
            cars_root = VeraDataStructureUtil.cars_folder(target, os_key)
            if not cars_root.is_dir():
                continue
            for car_folder in sorted(cars_root.glob("SEM_CAR_IDENTIFICADO*")):
                shapes_root = car_folder / "Shapes"
                if not shapes_root.is_dir():
                    continue
                for shape in sorted(shapes_root.glob("*.shp")):
                    try:
                        if VerraCarDiscovery._fingerprint(shape) not in fingerprints:
                            continue
                        self._remove_shape_set(shape, summary)
                    except (OSError, ValueError) as e:
                        message = f"Falha ao limpar shape legado {shape}: {e}"
                        self.logger.error(message, code="CAR_IMPORT_LEGACY_CLEAN_ERR", error=str(e))
                        summary["erros"].append(message)
                self._remove_empty_shape_directories(shapes_root)

    def _remove_legacy_other_shapes(self, target: Path, summary: Dict[str, Any]) -> None:
        """Remove conjuntos antigos classificados como OUTRA na base privada."""
        for shape in sorted(target.glob("*/CARs/*/Shapes/*_OUTRA.shp")):
            try:
                self._remove_shape_set(shape, summary)
                summary["shapes_outros_removidos"] += 1
            except OSError as e:
                message = f"Falha ao remover shape OUTRA legado {shape}: {e}"
                self.logger.error(message, code="CAR_IMPORT_OTHER_CLEAN_ERR", error=str(e))
                summary["erros"].append(message)
        for shapes_root in self._shape_roots(target):
            self._remove_empty_shape_directories(shapes_root)

    def _remove_shape_set(self, shape: Path, summary: Dict[str, Any]) -> None:
        """Remove somente os sidecars do shape legado ja reconciliado."""
        for suffix in self.SIDECAR_SUFFIXES:
            sidecar = shape.with_suffix(suffix)
            if not sidecar.is_file():
                continue
            sidecar.unlink()
            summary["arquivos_duplicados_removidos"] += 1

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
                if not self._is_real_car(str(layer.get("numero_car", ""))):
                    summary["shapes_sem_car_ignorados"] += 1
                    summary["conflitos"].append({
                        "tipo": "shape_sem_car_ignorado",
                        "chave": layer.get("chave_unica", ""),
                    })
                    continue
                if layer.get("fingerprints_conflitantes"):
                    summary["conflitos"].append({
                        "tipo": "shape_conflitante_fonte_original_priorizada",
                        "chave": layer.get("chave_unica", ""),
                        "detalhes": layer.get("detalhes_conflito", []),
                    })
                self._copy_shape(os_key, layer, target_root, summary)
            pdf_ordinals: Dict[Tuple[str, str], int] = {}
            pdfs = sorted(farm.get("pdfs", []), key=lambda item: str(item.get("arquivo", "")).lower())
            for pdf in pdfs:
                if not self._is_real_car(str(pdf.get("numero_car_documento", ""))):
                    summary["pdfs_sem_car_ignorados"] += 1
                    continue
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
    def _is_real_car(value: str) -> bool:
        """Impede a criação de pastas ficticias para documentos sem CAR."""
        return bool(re.match(r"^[A-Z]{2}-\d{7}-[A-Z0-9.]+$", value.strip().upper()))

    @staticmethod
    def _pdf_target_car(pdf: Dict[str, Any], shape_cars: set[str]) -> str:
        """Escolhe a pasta CAR do PDF sem misturar identificadores."""
        pdf_car = str(pdf.get("numero_car_documento", "")).strip().upper()
        pdf_identity = VerraCarDiscovery._car_identity(pdf_car)
        for shape_car in shape_cars:
            if VerraCarDiscovery._car_identity(shape_car) == pdf_identity:
                return shape_car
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
        car_number = str(layer.get("numero_car", "")).strip().upper()
        category = self._safe_component(str(layer.get("categoria", "OUTRA")))
        car_folder = self._car_folder(target_root, os_key, car_number)
        target_dir = car_folder / "Shapes"
        target_car = car_folder.name
        try:
            with tempfile.TemporaryDirectory(prefix="verra_car_import_") as temp:
                shape_path = self._materialize_shape(layer, Path(temp))
                if shape_path is None:
                    summary["erros"].append(f"Shape nao materializado: {layer.get('chave_unica', '')}")
                    return
                copied = self._copy_shape_set(
                    shape_path,
                    target_dir,
                    CarFileNaming.shape_stem(target_car, category),
                    summary,
                    prefer_archive=str(layer.get("fonte_preferencial", "")) == "archive",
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
        for nested in sorted(target.rglob("*")):
            if not nested.is_file() or not VerraCarDiscovery._is_archive(nested):
                continue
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
        prefer_archive: bool = False,
    ) -> bool:
        """Copia os sidecars disponíveis sem substituir divergências."""
        found = False
        for suffix in self.SIDECAR_SUFFIXES:
            source = shape_path.with_suffix(suffix)
            if not source.is_file():
                continue
            found = True
            self._copy_file(
                source,
                target_dir / f"{target_stem}{suffix}",
                summary,
                prefer_archive=prefer_archive,
            )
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
        target_dir = self._car_folder(target_root, os_key, car_number) / "PDF"
        target_car = target_dir.parent.name
        target_name = CarFileNaming.pdf_file_name(
            target_car,
            str(pdf.get("arquivo", source.name)),
            ordinal,
        )
        target = target_dir / target_name
        if target.is_file():
            if self._same_file(source, target):
                summary["arquivos_ja_iguais"] += 1
                return
            target = self._next_pdf_target(target_dir, target_car, str(pdf.get("arquivo", source.name)), ordinal, source)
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

    @staticmethod
    def _car_folder(target_root: Path, os_key: str, car_number: str) -> Path:
        """Reutiliza pasta existente quando a grafia do CAR apenas mudou."""
        cars_root = VeraDataStructureUtil.cars_folder(target_root, os_key)
        requested = VerraCarDiscovery._car_identity(car_number)
        for folder in sorted(path for path in cars_root.iterdir() if path.is_dir()) if cars_root.is_dir() else []:
            if VerraCarDiscovery._car_identity(folder.name) == requested:
                return folder
        return cars_root / CarFileNaming.safe_component(car_number)

    def _copy_file(
        self,
        source: Path,
        target: Path,
        summary: Dict[str, Any],
        prefer_archive: bool = False,
    ) -> bool:
        """Copia sem duplicar e atualiza o destino quando a fonte e original."""
        try:
            if target.is_file():
                if VerraCarDiscovery._file_fingerprint(source) == VerraCarDiscovery._file_fingerprint(target):
                    summary["arquivos_ja_iguais"] += 1
                    return False
                if prefer_archive:
                    shutil.copy2(source, target)
                    summary["arquivos_substituidos_por_arquivo_original"] += 1
                    summary["conflitos"].append({
                        "tipo": "arquivo_destino_substituido_por_fonte_original",
                        "origem": str(source),
                        "destino": str(target),
                    })
                    return True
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
        "SHAPE AREA CONSOLIDADA (ha)",
        "SHAPE SERVIDAO ADMINISTRATIVA (ha)",
        "SHAPE MARCADORES (ha)",
        "SHAPE CAR COMPLETO (ha)",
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
        "SHAPE AREA CONSOLIDADA (ha)",
        "SHAPE SERVIDAO ADMINISTRATIVA (ha)",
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
        "SHAPE AREA CONSOLIDADA (ha)": "AREA_CONSOLIDADA",
        "SHAPE SERVIDAO ADMINISTRATIVA (ha)": "SERVIDAO_ADMINISTRATIVA",
        "SHAPE MARCADORES (ha)": "MARCADORES",
        "SHAPE CAR COMPLETO (ha)": "CAR_COMPLETO",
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
                        if not VerraCarImporter._is_real_car(car_number):
                            continue
                        grouped.setdefault(car_number, [])
                if not grouped:
                    continue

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
            totals[os_key]["SHAPE AREA CONSOLIDADA (ha)"] += self._number(record.get("SHAPE AREA CONSOLIDADA (ha)")) or 0.0
            totals[os_key]["SHAPE SERVIDAO ADMINISTRATIVA (ha)"] += self._number(record.get("SHAPE SERVIDAO ADMINISTRATIVA (ha)")) or 0.0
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


class VerraCarExceptionReport:
    """Escreve o relatorio operacional das excecoes encontradas."""

    EXPECTED_CATEGORIES = ("APP", "AREA_IMOVEL", "COBERTURA_SOLO", "RESERVA_LEGAL", "USO_RESTRITO")

    def write(
        self,
        report: Dict[str, Any],
        import_summary: Dict[str, Any],
        path: Path,
    ) -> Dict[str, Any]:
        """Gera um Markdown com resumo, excecoes e comparativo de conflitos."""
        projects = list(report.get("fazendas", []))
        farms = [farm for project in projects for farm in project.get("fazendas", [])]
        conflicts = [
            layer
            for farm in farms
            for layer in farm.get("camadas", [])
            if layer.get("fingerprints_conflitantes")
        ]
        lines = [
            "# Relatorio de excecoes dos CARs",
            "",
            f"- Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
            f"- Origem: `{report.get('pasta_mae', '')}`",
            f"- Destino: `{report.get('verra_data', '')}`",
            "- Regra de origem: ZIP/RAR original tem prioridade sobre shape solto.",
            "- Duplicatas binariamente iguais sao consolidadas; arquivos diferentes nao sao duplicados.",
            "- Areas de camadas poligonais sao calculadas pela uniao espacial das feicoes; feicoes sobrepostas nao sao somadas duas vezes.",
            "- TerraID e `CAR_UISA_SHP` sao ignorados por nao representarem CAR individual.",
            "",
        ]
        lines.extend(self._summary_table(projects, farms, conflicts, report))
        lines.extend(self._import_summary(import_summary))
        lines.extend(self._group_no_car(projects))
        lines.extend(self._group_empty(farms, projects))
        lines.extend(self._group_pdf_only(farms))
        lines.extend(self._group_shapes_only(farms))
        lines.extend(self._group_unidentified(farms))
        lines.extend(self._group_ignored(report.get("camadas_ignoradas", [])))
        lines.extend(self._group_category_gaps(farms))
        lines.extend(self._group_conflicts(conflicts))
        lines.extend(self._group_destination_extras(report))
        lines.extend(self._group_pdfs_without_car(farms))
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return {"arquivo": str(destination), "conflitos": len(conflicts)}

    def _summary_table(
        self,
        projects: Sequence[Dict[str, Any]],
        farms: Sequence[Dict[str, Any]],
        conflicts: Sequence[Dict[str, Any]],
        report: Dict[str, Any],
    ) -> List[str]:
        no_car = [project.get("os", "") for project in projects if project.get("status") == "pasta_06_CAR_ausente"]
        pdf_only = self._farms_by_status(farms, "pdf_only")
        shapes_only = self._farms_by_status(farms, "shapes_only")
        unidentified_layers = self._unidentified_layers(farms)
        unidentified_pdfs = self._unidentified_pdfs(farms)
        ignored = report.get("camadas_ignoradas", [])
        os_values = lambda values: ", ".join(sorted({str(value) for value in values}, key=self._sort_os)) or "—"
        return [
            "## Resumo executivo",
            "",
            "| Grupo | OSs envolvidas | Problema | Tratamento definido |",
            "|---|---|---|---|",
            f"| 1 — sem `06_CAR` | {os_values(no_car)} | OS sem CAR na origem | **OK — manter sem CAR** |",
            f"| 2 — vazias/sem CAR | {os_values([farm.get('os', '') for farm in farms if self._farm_status(farm) == 'empty'])}, 133, 393 | Pastas vazias, técnicas ou sem CAR | **OK por enquanto** |",
            f"| 3 — somente PDF | {os_values([farm.get('os', '') for farm in pdf_only])} | PDF sem shape | Sem ação neste momento |",
            f"| 4 — somente shape | {os_values([farm.get('os', '') for farm in shapes_only])} | Shape sem PDF | Transferir shape válido para `VERRA_DATA` |",
            f"| 5 — CAR não identificado no shape | {os_values([layer.get('os', '') for layer in unidentified_layers])} | Falta ler/vincular o campo CAR | Reprocessar atributo/nome |",
            f"| 6 — PDF sem CAR | {os_values([pdf.get('os', '') for pdf in unidentified_pdfs])} | PDF sem identificação suficiente | Ignorar por enquanto |",
            f"| 7 — camadas ignoradas/reclassificadas | {os_values([item.get('os', '') for item in ignored])} | TerraID, camada geral ou categoria não utilizada | Não importar |",
            f"| 8 — conflitos | {os_values([layer.get('os', '') for layer in conflicts])} | Mais de um conteúdo para a mesma chave lógica | ZIP/RAR original vence |",
            "",
        ]

    @staticmethod
    def _import_summary(summary: Dict[str, Any]) -> List[str]:
        return [
            "## Resultado da importação desta execução",
            "",
            f"- Shapes importados/conferidos: `{summary.get('shapes_importados', 0)}`.",
            f"- PDFs importados: `{summary.get('pdfs_importados', 0)}`.",
            f"- Arquivos já iguais: `{summary.get('arquivos_ja_iguais', 0)}`.",
            f"- Arquivos substituídos pela fonte original compactada: `{summary.get('arquivos_substituidos_por_arquivo_original', 0)}`.",
            f"- Shapes legados `OUTRA` removidos: `{summary.get('shapes_outros_removidos', 0)}`.",
            f"- Shapes sem CAR ignorados: `{summary.get('shapes_sem_car_ignorados', 0)}`.",
            f"- PDFs sem CAR ignorados: `{summary.get('pdfs_sem_car_ignorados', 0)}`.",
            f"- Erros: `{len(summary.get('erros', []))}`.",
            "",
        ]

    def _group_no_car(self, projects: Sequence[Dict[str, Any]]) -> List[str]:
        values = [project.get("os", "") for project in projects if project.get("status") == "pasta_06_CAR_ausente"]
        return ["## Grupo 1 — OS sem `06_CAR`", "", f"**OSs:** {self._format_os(values)}", "", "Classificação: **OK**. A origem não possui pasta CAR; nada deve ser transferido.", ""]

    def _group_empty(self, farms: Sequence[Dict[str, Any]], projects: Sequence[Dict[str, Any]]) -> List[str]:
        values = [self._farm_label(farm) for farm in farms if self._farm_status(farm) == "empty"]
        return ["## Grupo 2 — pastas vazias, técnicas ou OS sem CAR", "", f"**Unidades:** {self._format_values(values)}", "", "Classificação: **OK por enquanto**. `TerraID` não é CAR; `CAR_UISA_SHP` também não é CAR individual. As OS 133 e 393 permanecem sem CAR até que novos dados sejam fornecidos.", ""]

    def _group_pdf_only(self, farms: Sequence[Dict[str, Any]]) -> List[str]:
        values = [self._farm_label(farm) for farm in farms if self._farm_status(farm) == "pdf_only"]
        return ["## Grupo 3 — somente PDF", "", f"**Unidades:** {self._format_values(values)}", "", "Classificação: sem ação nesta etapa. Não existe shape válido correspondente na origem.", ""]

    def _group_shapes_only(self, farms: Sequence[Dict[str, Any]]) -> List[str]:
        values = [self._farm_label(farm) for farm in farms if self._farm_status(farm) == "shapes_only"]
        return ["## Grupo 4 — somente shape", "", f"**Unidades:** {self._format_values(values)}", "", "Tratamento aplicado: transferir somente os shapes válidos. O CAR é obtido primeiro da tabela de atributos e, se ausente, do nome da pasta/arquivo. A OS 221, CAR `PI-2208908-1925BE220C4A44C0B0C543E8E6699407`, usa preferencialmente o recibo da tabela de atributos.", ""]

    def _group_unidentified(self, farms: Sequence[Dict[str, Any]]) -> List[str]:
        values = self._unidentified_layers(farms)
        lines = ["## Grupo 5 — shape sem CAR identificável", ""]
        if not values:
            return lines + ["Nenhum shape válido permaneceu sem CAR após a leitura da tabela de atributos.", ""]
        lines.append(f"**Total:** {len(values)}")
        lines.append("")
        for layer in values:
            lines.append(f"- OS {layer.get('os', '')} — `{layer.get('chave_unica', '')}` — fontes: {self._format_values(layer.get('fontes', []))}")
        lines.append("")
        return lines

    def _group_ignored(self, ignored: Sequence[Dict[str, Any]]) -> List[str]:
        lines = ["## Grupo 7 — camadas ignoradas ou fora do padrão CAR", ""]
        if not ignored:
            return lines + ["Nenhuma camada foi ignorada.", ""]
        by_reason: Dict[str, List[Dict[str, Any]]] = {}
        for item in ignored:
            by_reason.setdefault(str(item.get("motivo", "")), []).append(item)
        for reason, values in sorted(by_reason.items()):
            os_values = self._format_os([item.get("os", "") for item in values])
            lines.append(f"### `{reason}` — {len(values)} ocorrência(s) — OSs: {os_values}")
            for item in values:
                lines.append(f"- OS {item.get('os', '')} / `{item.get('pasta_fazenda', '')}` — `{item.get('membro', item.get('origem', ''))}`")
            lines.append("")
        return lines

    def _group_category_gaps(self, farms: Sequence[Dict[str, Any]]) -> List[str]:
        lines = ["## Cobertura de categorias", "", "As categorias abaixo são reconhecidas como válidas:", "", "`APP`, `AREA_IMOVEL`, `COBERTURA_SOLO`, `RESERVA_LEGAL`, `USO_RESTRITO`, `AREA_CONSOLIDADA`, `SERVIDAO_ADMINISTRATIVA`, `MARCADORES` e `CAR_COMPLETO`.", ""]
        for farm in farms:
            layers = farm.get("camadas", [])
            if not layers:
                continue
            present = {str(layer.get("categoria", "")) for layer in layers}
            missing = [category for category in self.EXPECTED_CATEGORIES if category not in present]
            if missing:
                lines.append(f"- {self._farm_label(farm)} — faltantes na origem: `{', '.join(missing)}`")
        lines.append("")
        return lines

    def _group_conflicts(self, conflicts: Sequence[Dict[str, Any]]) -> List[str]:
        lines = ["## Grupo 8 — conflitos de conteúdo", ""]
        if not conflicts:
            return lines + ["Nenhum conflito foi encontrado.", ""]
        lines.append(f"**Total de chaves lógicas em conflito:** {len(conflicts)}")
        lines.append("")
        for index, layer in enumerate(conflicts, start=1):
            lines.extend(self._conflict_block(index, layer))
        return lines

    def _conflict_block(self, index: int, layer: Dict[str, Any]) -> List[str]:
        lines = [
            f"### Conflito {index} — OS {layer.get('os', '')} — `{layer.get('chave_unica', '')}`",
            "",
            f"- Categoria: `{layer.get('categoria', '')}`",
            f"- CAR: `{layer.get('numero_car', '') or 'não identificado'}`",
            f"- Fonte vencedora: **{layer.get('fonte_preferencial', '')}**; regra: ZIP/RAR original primeiro.",
            "",
            "| Fonte | Arquivo/origem | Membro | Feições | Área (ha) | Fingerprint | Feições idênticas? | Geometrias idênticas? |",
            "|---|---|---|---:|---:|---|---|---|",
        ]
        for detail in layer.get("detalhes_conflito", []):
            origin = "<br>".join(str(value) for value in detail.get("origens", []))
            member = "<br>".join(str(value) for value in detail.get("membros", []))
            area = detail.get("area_total_ha")
            area_text = "—" if area is None else f"{area:.4f}"
            lines.append(
                f"| {detail.get('fonte', '')} | `{origin}` | `{member}` | {detail.get('feicoes', 0)} | {area_text} | `{str(detail.get('fingerprint', ''))[:16]}` | {self._yes_no(detail.get('feicoes_iguais_ao_vencedor'))} | {self._yes_no(detail.get('geometrias_iguais_ao_vencedor'))} |"
            )
        lines.extend([
            "",
            "Interpretação: `fingerprint` diferente significa que os arquivos do shapefile não são binariamente idênticos. As duas colunas de identidade indicam se as feições completas ou somente as geometrias coincidem com a versão vencedora.",
            "A coluna `Área (ha)` representa a área espacial única (união das geometrias), não a soma de registros sobrepostos.",
            "",
        ])
        return lines

    def _group_pdfs_without_car(self, farms: Sequence[Dict[str, Any]]) -> List[str]:
        values = self._unidentified_pdfs(farms)
        lines = ["## Grupo 6 — PDFs sem CAR identificável", "", "Classificação: **ignorar por enquanto**, conforme definido.", ""]
        by_os: Dict[str, List[str]] = {}
        for pdf in values:
            by_os.setdefault(str(pdf.get("os", "")), []).append(str(pdf.get("arquivo", "")))
        for os_key in sorted(by_os, key=self._sort_os):
            lines.append(f"- OS {os_key} — {len(by_os[os_key])} PDF(s): {self._format_values(by_os[os_key])}")
        lines.append("")
        return lines

    def _group_destination_extras(self, report: Dict[str, Any]) -> List[str]:
        """Lista pastas CAR reais legadas que nao aparecem no inventario atual."""
        root = Path(str(report.get("verra_data", "")))
        expected: Dict[str, set[str]] = {}
        for project in report.get("fazendas", []):
            os_key = str(project.get("os", "")).strip()
            values = expected.setdefault(os_key, set())
            for farm in project.get("fazendas", []):
                for layer in farm.get("camadas", []):
                    car = str(layer.get("numero_car", "")).strip()
                    if VerraCarImporter._is_real_car(car):
                        values.add(VerraCarDiscovery._car_identity(car))
                for pdf in farm.get("pdfs", []):
                    car = str(pdf.get("numero_car_documento", "")).strip()
                    if VerraCarImporter._is_real_car(car):
                        values.add(VerraCarDiscovery._car_identity(car))
        extras: List[Tuple[str, str, int, int]] = []
        for os_folder in sorted(path for path in root.iterdir() if path.is_dir()) if root.is_dir() else []:
            cars_root = os_folder / VeraDataStructureUtil.CARS_FOLDER
            if not cars_root.is_dir():
                continue
            known = expected.get(os_folder.name, set())
            for car_folder in sorted(path for path in cars_root.iterdir() if path.is_dir() and not path.name.startswith("SEM_CAR_IDENTIFICADO")):
                if VerraCarDiscovery._car_identity(car_folder.name) in known:
                    continue
                shapes = len(list((car_folder / "Shapes").glob("*.shp"))) if (car_folder / "Shapes").is_dir() else 0
                pdfs = len(list((car_folder / "PDF").glob("*.pdf"))) if (car_folder / "PDF").is_dir() else 0
                extras.append((os_folder.name, car_folder.name, shapes, pdfs))
        lines = ["## Pastas CAR reais preexistentes fora do inventario atual", ""]
        if not extras:
            return lines + ["Nenhuma pasta adicional foi encontrada.", ""]
        lines.append("Estas pastas já existiam na `VERRA_DATA` e não foram removidas automaticamente porque possuem identificador real, mas não aparecem na leitura atual da origem. A decisão de excluir ou reconciliar deve ser manual.")
        lines.append("")
        lines.append("| OS | Pasta CAR | Shapes | PDFs |")
        lines.append("|---|---|---:|---:|")
        for os_key, folder, shapes, pdfs in extras:
            lines.append(f"| {os_key} | `{folder}` | {shapes} | {pdfs} |")
        lines.append("")
        return lines

    @staticmethod
    def _farm_status(farm: Dict[str, Any]) -> str:
        has_layers = bool(farm.get("camadas"))
        has_pdfs = bool(farm.get("pdfs"))
        if has_layers and has_pdfs:
            return "mixed"
        if has_layers:
            return "shapes_only"
        if has_pdfs:
            return "pdf_only"
        return "empty"

    @classmethod
    def _farm_label(cls, farm: Dict[str, Any]) -> str:
        return f"OS {farm.get('os', '')} / `{farm.get('pasta_fazenda', '')}`"

    @classmethod
    def _farms_by_status(cls, farms: Sequence[Dict[str, Any]], status: str) -> List[Dict[str, Any]]:
        return [farm for farm in farms if cls._farm_status(farm) == status]

    @classmethod
    def _unidentified_layers(cls, farms: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [
            dict(layer, os=farm.get("os", ""))
            for farm in farms
            for layer in farm.get("camadas", [])
            if not str(layer.get("numero_car", "")).strip()
        ]

    @classmethod
    def _unidentified_pdfs(cls, farms: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [
            dict(pdf, os=farm.get("os", ""))
            for farm in farms
            for pdf in farm.get("pdfs", [])
            if not str(pdf.get("numero_car_documento", "")).strip()
        ]

    @staticmethod
    def _format_os(values: Sequence[Any]) -> str:
        clean = {str(value).strip() for value in values if str(value).strip()}
        return ", ".join(sorted(clean, key=VerraCarExceptionReport._sort_os)) or "—"

    @staticmethod
    def _format_values(values: Sequence[Any]) -> str:
        clean = [str(value) for value in values if str(value)]
        return ", ".join(f"`{value}`" for value in clean) or "—"

    @staticmethod
    def _sort_os(value: Any) -> Tuple[int, str]:
        text = str(value)
        match = re.match(r"(\d+)", text)
        return (int(match.group(1)) if match else 10**9, text)

    @staticmethod
    def _yes_no(value: Any) -> str:
        return "sim" if value else "não"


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
        exception_report = VerraCarExceptionReport().write(
            report,
            import_summary,
            _REPOSITORY_ROOT / "docs" / "implementacoes" / "VerraCarExceptionsReport.md",
        )
        result = {
            "descoberta": report,
            "importacao": import_summary,
            "resumo_os": workbook_summary,
            "relatorio_excecoes": exception_report,
        }
        sys.stdout.write(json.dumps(result, ensure_ascii=True, indent=2))
        sys.stdout.write("\n")
        return 0
    except Exception as e:
        logger.error("Falha no teste de descoberta CAR", code="CAR_DISCOVERY_FATAL", error=str(e))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
