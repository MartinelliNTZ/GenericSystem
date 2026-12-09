# -*- coding: utf-8 -*-
"""Interface da ferramenta oficial de obtenção de CARs."""

from __future__ import annotations

import os

from PySide6.QtCore import QThreadPool, QTimer

from core.enum.ToolKey import ToolKey
from core.manager.SignalManager import SignalManager
from plugins.BasePlugin import BasePlugin
from plugins.cars_db.CarsService import (
    CarsBaseSyncConfig,
    CarsImportConfig,
    CarsWorker,
)
from resources.widgets.GroupPainel import GroupPainel
from resources.widgets.complex.GridComplexSelector import GridComplexSelector
from resources.widgets.grid.GridGroupPainel import GridGroupPainel
from resources.widgets.grid.GridLineEdit import GridLineEdit
from utils.MessageBox import MessageBox


class CarsPlugin(BasePlugin):
    """Localiza CARs e os grava nas duas estruturas oficiais sem destruição."""

    _SELECTOR_KEY = "Entrada"
    _FILTER = (
        "CARs (*.zip *.rar *.pdf *.shp *.gpkg *.kml *.kmz *.geojson *.json)"
    )

    def __init__(self, parent=None) -> None:
        self._restoring = False
        self._running = False
        self._generation = 0
        self._worker = None
        self._last_dry_run = True
        self._last_sync = False
        self._last_base_sync = False

        super().__init__(
            tool_key=ToolKey.CARS_DB.value,
            parent=parent,
            title="Obter CARs",
            buttons_config={
                "validar": {
                    "text": "VALIDAR",
                    "callback": self._on_validar,
                    "type": "secondary",
                    "description": "Analisa arquivos e pastas sem gravar destinos",
                },
                "importar": {
                    "text": "IMPORTAR",
                    "callback": self._on_importar,
                    "type": "primary",
                    "description": "Copia shapes e PDFs padronizados para a OS",
                },
                "atualizar": {
                    "text": "ATUALIZAR",
                    "callback": self._on_atualizar,
                    "type": "secondary",
                    "description": "Atualiza a VERRA_Farmer usando a VERRA_DATA como fonte",
                },
                "atualizar_base": {
                    "text": "ATUALIZAR BASE",
                    "callback": self._on_atualizar_base,
                    "type": "secondary",
                    "description": "Atualiza todas as OS usando a VERRA_DATA como fonte",
                },
            },
        )
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        QTimer.singleShot(0, self._inspect_saved_path)
        self.logger.info("Ferramenta inicializada", code="CAR_READY")

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._pool.clear()
        self._pool.waitForDone(2000)
        super().closeEvent(event)

    def load_prefs(self) -> None:
        """Restaura entrada e OS sem disparar gravações parciais."""
        source = str(self.preferences.get("source_path", "") or "")
        os_key = str(self.preferences.get("os_key", "") or "")
        self._restoring = True
        try:
            self._manual.set("os", os_key, block_signals=True)
            if source:
                self._selector[self._SELECTOR_KEY].set_path(source)
        finally:
            self._restoring = False

    def save_prefs(self) -> None:
        """Persiste somente caminhos e valores válidos do formulário."""
        source = self._selector[self._SELECTOR_KEY].path().strip()
        self.preferences["source_path"] = source
        self.preferences["os_key"] = self._manual.get("os").strip()

    def _build_ui(self) -> None:
        super()._build_ui()

        self._selector = GridComplexSelector(
            {
                self._SELECTOR_KEY: {
                    "label_text": "Arquivo ou pasta:",
                    "file_filter": self._FILTER,
                    "allow_file": True,
                    "allow_folder": True,
                    "multiple": False,
                    "selection_mode": "file",
                    "show_project_button": True,
                    "tooltip": (
                        "Selecione um ZIP, RAR, PDF, shape ou uma pasta com arquivos CAR."
                    ),
                },
            },
            title="Origem",
        )
        self._selector.set_on_input_changed(self._on_input_changed)
        self.main_layout.addWidget(self._selector)

        manual_panel = GroupPainel("Identificação da OS")
        self._manual = GridLineEdit(
            {
                "os": {
                    "label": "OS *",
                    "placeholder": "Informe a OS (ex.: 53, 119, 169A)",
                    "description": "A OS é obrigatória para localizar os destinos.",
                },
            }
        )
        self._manual.changed.connect(self._on_manual_changed)
        manual_panel.group_layout.addWidget(self._manual)
        self.main_layout.addWidget(GridGroupPainel(manual_panel))

    def _inspect_saved_path(self) -> None:
        path = self._selector[self._SELECTOR_KEY].path()
        if path and os.path.exists(path) and self._manual.get("os").strip():
            self._start_worker(dry_run=True, automatic=True)

    def _on_input_changed(self, label: str, paths: list[str]) -> None:
        if self._restoring:
            return
        self.save_prefs()
        path = paths[0] if paths else ""
        if not path:
            return
        if not self._manual.get("os").strip():
            self.page.set_badge(self.page.INFO)
            SignalManager.instance().console_message.emit(
                "Informe a OS para iniciar a análise dos CARs."
            )
            return
        self._start_worker(dry_run=True, automatic=True)

    def _on_manual_changed(self, key: str, value: str) -> None:
        if self._restoring:
            return
        self.save_prefs()
        if key == "os" and value.strip() and self._selector[self._SELECTOR_KEY].path():
            self._start_worker(dry_run=True, automatic=True)

    def _on_validar(self) -> None:
        self._start_worker(dry_run=True)

    def _on_importar(self) -> None:
        self._start_worker(dry_run=False)

    def _on_atualizar(self) -> None:
        """Atualiza a VERRA_Farmer a partir da VERRA_DATA."""
        self._start_worker(dry_run=False, sync=True)

    def _on_atualizar_base(self) -> None:
        """Atualiza todas as OS encontradas na VERRA_DATA."""
        self._start_worker(dry_run=False, base_sync=True)

    def _start_worker(
        self,
        dry_run: bool,
        automatic: bool = False,
        sync: bool = False,
        base_sync: bool = False,
    ) -> None:
        if self._running:
            return
        try:
            config = (
                CarsBaseSyncConfig()
                if base_sync
                else self._collect_config(sync=sync)
            )
        except ValueError as e:
            if not automatic:
                self._show_config_warning(e)
            return
        if base_sync and not self._confirm_base_sync():
            return
        if sync and not base_sync and not self._confirm_sync():
            return
        self.save_prefs()
        self.force_save_prefs()
        self._last_dry_run = dry_run
        self._last_sync = sync
        self._last_base_sync = base_sync
        self._running = True
        self._generation += 1
        self.page.set_badge(self.page.RUNNING)
        self.page.buttons.set_enabled("validar", False)
        self.page.buttons.set_enabled("importar", False)
        self.page.buttons.set_enabled("atualizar", False)
        self.page.buttons.set_enabled("atualizar_base", False)
        if base_sync:
            message = "Atualizando todas as OS a partir da VERRA_DATA..."
        elif sync:
            message = "Atualizando VERRA_Farmer a partir da VERRA_DATA..."
        else:
            message = "Analisando CARs..." if dry_run else "Importando CARs..."
        SignalManager.instance().hud_show.emit(
            {"message": message}
        )
        SignalManager.instance().execution_started.emit(self.tool_key)
        worker = CarsWorker(
            self._generation,
            config,
            dry_run,
            sync=sync,
            sync_base=base_sync,
        )
        worker.signals.progress.connect(self._on_progress)
        worker.signals.finished.connect(self._on_finished)
        worker.signals.invalid.connect(self._on_invalid)
        worker.signals.failed.connect(self._on_failed)
        self._worker = worker
        self._pool.start(worker)

    def _collect_config(self, sync: bool = False) -> CarsImportConfig:
        path = self._selector[self._SELECTOR_KEY].path().strip()
        os_key = self._manual.get("os").strip()
        if not path and not sync:
            raise ValueError("Selecione um arquivo ou uma pasta de CARs.")
        if not os_key:
            raise ValueError("A OS é obrigatória.")
        return CarsImportConfig(input_path=path or ".", os_key=os_key)

    def _confirm_sync(self) -> bool:
        answer = MessageBox.show_question(
            "A VERRA_Farmer será atualizada usando a VERRA_DATA como fonte.",
            title="Confirmar atualização da VERRA_Farmer",
            detail=(
                "Os arquivos serão comparados por assinatura. Os iguais serão mantidos "
                "e os diferentes serão atualizados na estrutura correta.\n\n"
                "Nenhum arquivo será movido para Old ou apagado. Continuar?"
            ),
            parent=self,
        )
        return answer == MessageBox.YES

    def _confirm_base_sync(self) -> bool:
        answer = MessageBox.show_question(
            "Todas as OS com CARs na VERRA_DATA serão comparadas e atualizadas.",
            title="Confirmar atualização da base de CARs",
            detail=(
                "A operação percorre todas as pastas de OS encontradas em "
                "VERRA_DATA/<OS>/CARs.\n\n"
                "Arquivos iguais serão mantidos e arquivos diferentes serão atualizados "
                "na VERRA_Farmer. Nenhum arquivo será movido para Old ou apagado. Continuar?"
            ),
            parent=self,
        )
        return answer == MessageBox.YES

    def _on_progress(
        self, generation: int, percent: int, message: str, eta: float, total: int
    ) -> None:
        if generation != self._generation:
            return
        SignalManager.instance().progress_update.emit(float(percent))
        SignalManager.instance().hud_update.emit(
            {"message": message, "progress": float(percent)}
        )

    def _on_finished(self, generation: int, payload: dict) -> None:
        if generation != self._generation:
            return
        self._finish_execution()
        self._emit_payload_console(payload)
        if self._last_dry_run:
            return
        if self._last_base_sync:
            failed = payload.get("failed_os", []) or []
            SignalManager.instance().console_message.emit(
                "Atualização da base concluída: "
                f"{len(payload.get('updated_os', []))}/{payload.get('os_count', 0)} OS atualizadas; "
                f"{payload.get('files_equal', 0)} iguais; "
                f"{payload.get('files_different', 0)} diferentes; "
                f"{payload.get('files_new', 0)} novas."
            )
            if failed:
                SignalManager.instance().console_message.emit(
                    f"OS não atualizadas: {len(failed)}."
                )
            self.output_message(
                str(payload.get("mother_root", "")),
                label="VERRA_Farmer",
                message="Base pública atualizada:",
            )
            MessageBox.show_info(
                "A atualização da base de CARs foi concluída.",
                title="Atualizar base concluído",
                detail=(
                    f"OS encontradas: {payload.get('os_count', 0)}\n"
                    f"OS atualizadas: {len(payload.get('updated_os', []))}\n"
                    f"OS com problema: {len(failed)}\n"
                    f"Arquivos iguais: {payload.get('files_equal', 0)}\n"
                    f"Arquivos diferentes: {payload.get('files_different', 0)}\n"
                    f"Arquivos novos: {payload.get('files_new', 0)}"
                ),
                parent=self,
            )
            return
        if self._last_sync:
            SignalManager.instance().console_message.emit(
                "VERRA_Farmer atualizada a partir da VERRA_DATA: "
                f"{payload.get('shapes_copied', 0)} shape(s), "
                f"{payload.get('pdfs_copied', 0)} PDF(s). "
                f"Iguais: {payload.get('files_equal', 0)}; "
                f"diferentes: {payload.get('files_different', 0)}; "
                f"novos: {payload.get('files_new', 0)}."
            )
            self.output_message(
                str(payload.get("mother_project", "")),
                label="VERRA_Farmer",
                message="Pasta pública atualizada:",
            )
            MessageBox.show_info(
                "A VERRA_Farmer foi atualizada por comparação com a VERRA_DATA.",
                title="Atualização concluída",
                detail=(
                    f"Arquivos iguais: {payload.get('files_equal', 0)}\n"
                    f"Arquivos diferentes: {payload.get('files_different', 0)}\n"
                    f"Arquivos novos: {payload.get('files_new', 0)}\n\n"
                    "Nenhum arquivo foi movido para Old."
                ),
                parent=self,
            )
            return
        SignalManager.instance().console_message.emit(
            "Importação concluída sem apagar fontes: "
            f"{payload.get('shapes_copied', 0)} shape(s), "
            f"{payload.get('pdfs_copied', 0)} PDF(s), "
            f"{payload.get('duplicates', 0)} duplicata(s) evitada(s)."
        )
        if payload.get("conflicts"):
            SignalManager.instance().console_message.emit(
                f"Conflitos preservados para revisão: {len(payload['conflicts'])}."
            )
        self.output_message(
            str(payload.get("data_root", "")),
            label="VERRA_DATA",
            message="Arquivos organizados em:",
        )
        MessageBox.show_info(
            "Os CARs foram organizados sem apagar nem sobrescrever arquivos existentes.",
            title="Importação de CARs concluída",
            detail=(
                f"Shapes copiados: {payload.get('shapes_copied', 0)}\n"
                f"PDFs copiados: {payload.get('pdfs_copied', 0)}\n"
                f"Duplicatas evitadas: {payload.get('duplicates', 0)}\n"
                f"Conflitos preservados: {len(payload.get('conflicts', []))}"
            ),
            parent=self,
        )

    def _on_invalid(self, generation: int, problems: list) -> None:
        if generation != self._generation:
            return
        self._finish_execution(error=True)
        detail = "\n".join(str(problem) for problem in problems)
        SignalManager.instance().console_message.emit(f"CAR bloqueado: {detail}")
        MessageBox.show_warning(detail, title="Configuração dos CARs", parent=self)

    def _on_failed(self, generation: int, message: str) -> None:
        if generation != self._generation:
            return
        self._finish_execution(error=True)
        self.logger.error("Falha na ferramenta de CARs", code="CAR_UI_ERR", error=message)
        SignalManager.instance().console_message.emit(f"ERRO: {message}")
        MessageBox.show_error(
            "Falha ao processar os CARs.",
            title="Obter CARs",
            detail=message,
            parent=self,
        )

    def _finish_execution(self, error: bool = False) -> None:
        self._running = False
        self.page.buttons.set_enabled("validar", True)
        self.page.buttons.set_enabled("importar", True)
        self.page.buttons.set_enabled("atualizar", True)
        self.page.buttons.set_enabled("atualizar_base", True)
        self.page.set_badge(self.page.ERROR if error else self.page.PRONTA)
        SignalManager.instance().hud_hide.emit()
        SignalManager.instance().execution_finished.emit(self.tool_key)
        SignalManager.instance().progress_update.emit(0.0)

    def _emit_payload_console(self, payload: dict) -> None:
        """Publica uma saída organizada no Console global e no logger."""
        source = _path_text(payload.get("input_path", ""))
        cars = payload.get("cars", []) or []
        self._console(
            "[CARs] RESUMO DA OPERAÇÃO",
            f"Entrada: {source}",
            f"OS: {payload.get('os_key', '—')}",
            f"CARs identificados: {len(cars)}",
            f"Shapes: {payload.get('shapes_found', 0)} | PDFs: {payload.get('pdfs_found', 0)}",
            f"Ignorados: {len(payload.get('ignored', []) or [])} | Problemas: {len(payload.get('problems', []) or [])}",
        )
        self._console_items("IGNORADOS", payload.get("ignored", []), "INFO")
        self._console_items("PROBLEMAS", payload.get("problems", []), "ERRO")
        self.logger.info(
            "Resultado da operação de CARs",
            code="CAR_OPERATION_SUMMARY",
            input_path=payload.get("input_path", ""),
            os_key=payload.get("os_key", ""),
            cars=len(cars),
            shapes=payload.get("shapes_found", 0),
            pdfs=payload.get("pdfs_found", 0),
            ignored=len(payload.get("ignored", []) or []),
            problems=len(payload.get("problems", []) or []),
        )

    def _console_items(self, title: str, items: list, level: str) -> None:
        values = [str(item) for item in items if str(item).strip()]
        if not values:
            return
        self._console(f"[CARs] {title} ({len(values)})", level=level)
        for index, value in enumerate(values, start=1):
            self._console(f"  {index:03d}. {value}", level=level)

    @staticmethod
    def _console(*lines: str, level: str = "INFO") -> None:
        prefix = f"[CARs][{level}]"
        signal = SignalManager.instance().console_message
        signal.emit(prefix)
        for line in lines:
            signal.emit(line)

    def _show_config_warning(self, error: ValueError) -> None:
        self.logger.warning("Configuração de CAR incompleta", code="CAR_CONFIG_INVALID", error=str(error))
        MessageBox.show_warning(str(error), title="Configuração dos CARs", parent=self)


def _path_text(value: str) -> str:
    """Retorna o nome curto da entrada para o Console global."""
    text = str(value or "").strip()
    return os.path.basename(text) if text else "—"
