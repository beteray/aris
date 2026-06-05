from __future__ import annotations

from pathlib import Path

from jarvis.backend.config import JarvisConfig
from jarvis.connectors.app_connector_base import AppConnectorDefinition, ApplicationConnector


class VsCodeConnector(ApplicationConnector):
    def __init__(self, config: JarvisConfig) -> None:
        definition = AppConnectorDefinition.from_config(
            connector_id="vscode",
            display_name="Visual Studio Code",
            data=config.app_connector_config("vscode"),
        )
        super().__init__(definition, config)

    def open_path(self, path: Path) -> dict[str, object]:
        target_path = path.expanduser().resolve()
        if not target_path.exists():
            raise FileNotFoundError(f"VS Code target path does not exist: {target_path}")
        return self.launch(extra_args=[str(target_path)])
