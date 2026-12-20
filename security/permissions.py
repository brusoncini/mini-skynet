
from pathlib import Path


class PermissionDenied(Exception):
    """Indica uma tentativa de acesso não autorizado."""


class WorkspaceSecurity:
    ALLOWED_EXTENSIONS = frozenset({
        ".py", ".js", ".ts", ".jsx", ".tsx",
        ".html", ".css", ".json", ".md",
        ".txt", ".yaml", ".yml", ".toml",
        ".sql", ".java", ".cpp", ".c",
        ".h", ".cs", ".go", ".rs", ".php"
    })

    BLOCKED_NAMES = frozenset({
        "secrets",
        "credentials",
        "credentials.json",
        "secrets.json",
        "node_modules",
        "venv",
        "__pycache__"
    })

    def __init__(self, workspace: str | Path):
        self.workspace = Path(workspace).resolve()

        if not self.workspace.is_dir():
            raise ValueError("Workspace inexistente.")

    def validate_path(
        self,
        relative_path: str = "."
    ) -> Path:

        if ":" in relative_path or "\x00" in relative_path:
            raise PermissionDenied("Caminho inválido.")
        requested = Path(relative_path)

        if requested.is_absolute() or requested.anchor:
            raise PermissionDenied(
                "Caminhos absolutos não são permitidos."
            )

        if ".." in requested.parts:
            raise PermissionDenied(
                "Navegação para diretórios superiores bloqueada."
            )

        candidate = self.workspace
        for part in requested.parts:
            candidate = candidate / part
            if candidate.is_symlink() or getattr(candidate, "is_junction", lambda: False)():
                raise PermissionDenied("Links não autorizados.")
        target = candidate.resolve()

        if not target.is_relative_to(self.workspace):
            raise PermissionDenied(
                "Acesso fora do workspace bloqueado."
            )

        for part in (*requested.parts,
                     *target.relative_to(self.workspace).parts):
            name = part.lower()

            if name.startswith(".") or name in self.BLOCKED_NAMES:
                raise PermissionDenied(
                    "Arquivo ou diretório protegido."
                )

        return target

    def validate_file(self, relative_path: str) -> Path:
        target = self.validate_path(relative_path)

        if not target.is_file():
            raise FileNotFoundError(
                "Arquivo não encontrado."
            )

        if target.stat().st_nlink > 1:
            raise PermissionDenied("Hard links não autorizados.")

        if target.suffix.lower() not in self.ALLOWED_EXTENSIONS:
            raise PermissionDenied(
                "Extensão de arquivo não autorizada."
            )

        return target
