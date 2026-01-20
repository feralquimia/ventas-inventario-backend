# documentar_proyecto.py
# Genera un SOLO archivo Markdown con el tree y el contenido de los archivos del proyecto.
#
# Ejemplos:
#   python documentar_proyecto.py --root . --out DOCUMENTACION.md
#   python documentar_proyecto.py --root . --out DOCUMENTACION.md --include-env
#
# No truncar NADA:
#   python documentar_proyecto.py --root . --out DOCUMENTACION.md --no-truncate
#
# No truncar SOLO archivos principales (patrones glob):
#   python documentar_proyecto.py --root . --out DOCUMENTACION.md --full "run.py" "config.py" "app/**/*.py"
#
# Nota: Los patrones usan estilo glob:
#   app/**/*.py  -> todos los .py dentro de app y subcarpetas
#   app/refrigeracion/routes.py -> un archivo específico

from __future__ import annotations

import argparse
import os
from pathlib import Path
from datetime import datetime
from typing import List, Tuple, Optional
from fnmatch import fnmatch

# -------------------------------
# EXCLUSIONES POR DEFECTO
# -------------------------------
EXCLUDE_DIRS_DEFAULT = {
    "venv", ".venv", "__pycache__", ".git", ".idea", ".vscode",
    "node_modules", "dist", "build", ".mypy_cache", ".pytest_cache",
    ".ruff_cache", ".tox", ".history", ".cache"
}

EXCLUDE_FILES_DEFAULT = {
    ".DS_Store", "Thumbs.db"
}

EXCLUDE_EXT_DEFAULT = {
    ".pyc", ".pyo", ".pyd", ".so", ".dll", ".exe", ".bin", ".class", ".o",
    ".a", ".lib", ".zip", ".7z", ".rar", ".tar", ".gz", ".bz2", ".xz",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tiff",
    ".mp3", ".wav", ".mp4", ".avi", ".mov", ".mkv", ".pdf", ".db",
    ".sqlite", ".sqlite3"
}

EXCLUDE_NAME_PATTERNS_DEFAULT = {
    ".env",
}

# -------------------------------
# Helpers
# -------------------------------
def guess_lang(path: Path) -> str:
    ext = path.suffix.lower()
    mapping = {
        ".py": "python",
        ".js": "javascript",
        ".ts": "typescript",
        ".jsx": "javascript",
        ".tsx": "typescript",
        ".html": "html",
        ".css": "css",
        ".scss": "scss",
        ".json": "json",
        ".yml": "yaml",
        ".yaml": "yaml",
        ".sql": "sql",
        ".md": "markdown",
        ".txt": "text",
        ".ini": "ini",
        ".env": "bash",
        ".sh": "bash",
        ".bat": "bat",
        ".ps1": "powershell",
        ".java": "java",
        ".cs": "csharp",
        ".xml": "xml",
    }
    return mapping.get(ext, "")

def is_text_file(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            chunk = f.read(4096)
        if b"\x00" in chunk:
            return False
        return True
    except Exception:
        return False

def should_exclude_file(
    path: Path,
    exclude_files: set,
    exclude_ext: set,
    exclude_name_patterns: set,
    include_env: bool
) -> bool:
    name = path.name

    if name in exclude_files:
        return True

    if path.suffix.lower() in exclude_ext:
        return True

    if not include_env:
        for pat in exclude_name_patterns:
            if name == pat or name.startswith(pat + "."):
                return True

    return False

def should_exclude_dir(dir_name: str, exclude_dirs: set) -> bool:
    return dir_name in exclude_dirs

def build_tree(root: Path, files: List[Path]) -> str:
    root_name = root.name
    lines = [f"{root_name}/"]

    rels = [p.relative_to(root) for p in files]
    rels_sorted = sorted(rels, key=lambda x: str(x).lower())

    seen_dirs = set()
    for rel in rels_sorted:
        parts = rel.parts
        for i in range(1, len(parts)):
            d = Path(*parts[:i])
            if d not in seen_dirs:
                indent = "  " * i
                lines.append(f"{indent}{d.name}/")
                seen_dirs.add(d)
        indent = "  " * len(parts)
        lines.append(f"{indent}{parts[-1]}")

    return "\n".join(lines)

def read_file_limited(path: Path, max_bytes: Optional[int], max_lines: int) -> Tuple[str, bool]:
    """
    Lee el archivo con límites (streaming, no carga todo si hay límite).
    max_bytes:
      - None o <=0 => sin límite
    max_lines:
      - 0 => sin límite
    """
    truncated = False

    with open(path, "rb") as f:
        if max_bytes is None or max_bytes <= 0:
            raw = f.read()
        else:
            raw = f.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raw = raw[:max_bytes]
                truncated = True

    try:
        text = raw.decode("utf-8", errors="replace")
    except Exception:
        text = raw.decode(errors="replace")

    if max_lines and max_lines > 0:
        lines = text.splitlines()
        if len(lines) > max_lines:
            text = "\n".join(lines[:max_lines])
            truncated = True

    return text, truncated

def collect_files(
    root: Path,
    exclude_dirs: set,
    exclude_files: set,
    exclude_ext: set,
    exclude_name_patterns: set,
    include_env: bool
) -> List[Path]:
    all_files: List[Path] = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not should_exclude_dir(d, exclude_dirs)]

        for fname in filenames:
            fpath = Path(dirpath) / fname

            if should_exclude_file(
                fpath, exclude_files=exclude_files, exclude_ext=exclude_ext,
                exclude_name_patterns=exclude_name_patterns, include_env=include_env
            ):
                continue

            try:
                _ = fpath.relative_to(root)
            except Exception:
                continue

            all_files.append(fpath)

    all_files.sort(key=lambda p: str(p.relative_to(root)).lower())
    return all_files

def _normalize_rel(rel: Path) -> str:
    # Para que los globs funcionen igual en Windows/Linux
    return rel.as_posix()

def matches_any_pattern(rel_posix: str, patterns: List[str]) -> bool:
    for pat in patterns:
        # normalizamos patrón también
        pat_norm = pat.replace("\\", "/")
        if fnmatch(rel_posix, pat_norm):
            return True
    return False

# -------------------------------
# Main
# -------------------------------
def main():
    parser = argparse.ArgumentParser(description="Documenta un proyecto en un archivo Markdown.")
    parser.add_argument("--root", required=True, help="Ruta raíz del proyecto (ej: .)")
    parser.add_argument("--out", required=True, help="Archivo de salida Markdown (ej: DOCUMENTACION.md)")

    parser.add_argument("--include-env", action="store_true", help="Incluye .env y .env.* (por defecto se excluye)")
    parser.add_argument("--max-bytes", type=int, default=300_000, help="Máximo bytes por archivo (default 300000)")
    parser.add_argument("--max-lines", type=int, default=1500, help="Máximo líneas por archivo (default 1500). 0 = sin límite")

    # NUEVO:
    parser.add_argument("--no-truncate", action="store_true", help="No trunca ningún archivo (sin límites)")
    parser.add_argument("--full", nargs="*", default=[], help="Patrones glob de archivos que NO se truncarán")

    args = parser.parse_args()

    root = Path(args.root).resolve()
    out = Path(args.out).resolve()

    if not root.exists() or not root.is_dir():
        raise SystemExit(f"ERROR: --root no existe o no es carpeta: {root}")

    exclude_dirs = set(EXCLUDE_DIRS_DEFAULT)
    exclude_files = set(EXCLUDE_FILES_DEFAULT)
    exclude_ext = set(EXCLUDE_EXT_DEFAULT)
    exclude_name_patterns = set(EXCLUDE_NAME_PATTERNS_DEFAULT)

    files = collect_files(
        root=root,
        exclude_dirs=exclude_dirs,
        exclude_files=exclude_files,
        exclude_ext=exclude_ext,
        exclude_name_patterns=exclude_name_patterns,
        include_env=args.include_env
    )

    tree = build_tree(root, files)

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    out.parent.mkdir(parents=True, exist_ok=True)

    with open(out, "w", encoding="utf-8") as f:
        f.write("# Documentación del Proyecto\n\n")
        f.write(f"**Ruta raíz:** `{root}`  \n")
        f.write(f"**Generado:** `{now}`  \n")
        f.write(f"**Archivos incluidos:** `{len(files)}`  \n\n")

        f.write("## Exclusiones por defecto\n")
        f.write("- Directorios: " + ", ".join(sorted(exclude_dirs)) + "\n")
        f.write("- Archivos: " + ", ".join(sorted(exclude_files)) + "\n")
        f.write("- Extensiones: " + ", ".join(sorted(exclude_ext)) + "\n")
        if not args.include_env:
            f.write("- Nota: `.env` se excluye (usa `--include-env` si lo quieres incluir)\n")
        f.write("\n")

        f.write("## Árbol del proyecto (tree)\n\n")
        f.write("```text\n")
        f.write(tree + "\n")
        f.write("```\n\n")

        f.write("## Contenido de archivos\n\n")

        for path in files:
            rel = path.relative_to(root)
            rel_posix = _normalize_rel(rel)

            if not is_text_file(path):
                f.write(f"### `{rel_posix}`\n\n")
                f.write("> Archivo omitido: parece binario o no legible como texto.\n\n")
                continue

            # Determinar límites por archivo
            if args.no_truncate or matches_any_pattern(rel_posix, args.full):
                max_bytes = None     # sin límite
                max_lines = 0        # sin límite
            else:
                max_bytes = args.max_bytes
                max_lines = args.max_lines

            try:
                content, truncated = read_file_limited(path, max_bytes=max_bytes, max_lines=max_lines)
            except Exception as e:
                f.write(f"### `{rel_posix}`\n\n")
                f.write(f"> No se pudo leer el archivo: `{e}`\n\n")
                continue

            size = path.stat().st_size
            mtime = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            lang = guess_lang(path)

            f.write(f"### `{rel_posix}`\n\n")
            f.write(f"- Tamaño: `{size}` bytes  \n")
            f.write(f"- Modificado: `{mtime}`  \n")
            if truncated:
                f.write("- Nota: **TRUNCADO** por límite (bytes/líneas)\n")
            f.write("\n")

            f.write(f"```{lang}\n")
            f.write(content.rstrip() + "\n")
            f.write("```\n\n")

    print(f"✅ Documentación generada en: {out}")

if __name__ == "__main__":
    main()
