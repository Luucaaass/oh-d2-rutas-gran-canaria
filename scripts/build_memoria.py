#!/usr/bin/env python3
"""Consolida resultados, embebe imágenes y enlaces relativos en memoria/memoria.md."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

EXPECTED_SECTIONS: tuple[tuple[str, str], ...] = (
    ("## Red `drive`", "Red drive (distancia y tiempo)"),
    ("## Red `walk`", "Red walk (distancia y Tobler)"),
    ("## Red `bike`", "Red bike (distancia, bici, esfuerzo, preferencia)"),
    ("### Casos reales", "Casos reales de Gran Canaria"),
    ("### Optimización multicriterio Pareto", "Frente de Pareto biobjetivo"),
    ("### Extensión temporal", "Tráfico dependiente de la hora (FIFO)"),
)

ASSET_PATTERN = re.compile(r"`((?:figuras|mapas)/[^`]+)`")
MD_LINK_PATTERN = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def _human_caption(filename: str) -> str:
    stem = Path(filename).stem.replace("_", " ")
    return stem.capitalize()


def _expand_assets_in_line(line: str, results_dir: Path, out_dir: Path) -> str:
    """Convierte referencias `figuras/...` y `mapas/...` en imágenes y enlaces Markdown reales."""
    matches = ASSET_PATTERN.findall(line)
    if not matches:
        return line

    rel_prefix = Path(os.path.relpath(results_dir, out_dir)).as_posix()
    img_blocks: list[str] = []
    map_links: list[str] = []

    for token in matches:
        if "*" in token:
            found = sorted(results_dir.glob(token))
            # Evita que `mapas/drive_*.html` incluya los mapas específicos `drive_trafico_*.html`
            if token == "mapas/drive_*.html":
                found = [p for p in found if not p.name.startswith("drive_trafico_")]
        else:
            p = results_dir / token
            found = [p] if p.exists() else []

        for asset in found:
            rel_inside_results = asset.relative_to(results_dir).as_posix()
            md_path = f"{rel_prefix}/{rel_inside_results}"
            if asset.suffix.lower() == ".png":
                img_blocks.append(f"![{_human_caption(asset.name)}]({md_path})")
            elif asset.suffix.lower() == ".html":
                map_links.append(f"[{asset.name}]({md_path})")

    parts: list[str] = []
    if img_blocks:
        parts.append("\n\n".join(img_blocks))
    if map_links:
        parts.append("**Mapas interactivos:** " + " · ".join(map_links))
    return "\n\n".join(parts) if parts else line


def _transform_tables_markdown(tablas_txt: str, results_dir: Path, out_dir: Path) -> str:
    out_lines = [
        _expand_assets_in_line(line, results_dir, out_dir)
        for line in tablas_txt.splitlines()
    ]
    return "\n".join(out_lines)


def _verify_relative_links(md_text: str, out_dir: Path) -> tuple[int, int, list[str]]:
    """Comprueba que todas las rutas relativas de imágenes y enlaces existen en disco."""
    n_imgs = 0
    n_links = 0
    broken: list[str] = []
    for m in re.finditer(r"(!?)\[[^\]]*\]\(([^)]+)\)", md_text):
        is_img = m.group(1) == "!"
        target = m.group(2).strip()
        if target.startswith(("http://", "https://", "#", "mailto:")):
            continue
        resolved = (out_dir / target).resolve()
        if is_img:
            n_imgs += 1
        else:
            n_links += 1
        if not resolved.exists():
            broken.append(target)
    return n_imgs, n_links, broken


def main() -> None:
    raiz = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Inserta todas las tablas consolidadas en memoria/memoria.md.")
    parser.add_argument("--results-dir", default=str(raiz / "results"))
    parser.add_argument("--template", default=str(raiz / "memoria" / "memoria_plantilla.md"))
    parser.add_argument("--out", default=str(raiz / "memoria" / "memoria.md"))
    args = parser.parse_args()

    results_dir = Path(args.results_dir).resolve()
    tablas_path = results_dir / "tablas.md"
    if not tablas_path.exists():
        sys.exit(f"No existe {tablas_path}: ejecuta antes scripts/run_all.py con datos reales.")

    tablas_txt = tablas_path.read_text(encoding="utf-8")
    faltantes = [desc for marker, desc in EXPECTED_SECTIONS if marker not in tablas_txt]
    if faltantes:
        print("AVISO: faltan secciones en tablas.md:", file=sys.stderr)
        for desc in faltantes:
            print(f"  - {desc}", file=sys.stderr)

    plantilla = Path(args.template).read_text(encoding="utf-8")
    if "<!--RESULTADOS-->" not in plantilla:
        sys.exit(f"La plantilla {args.template} no contiene el marcador <!--RESULTADOS-->.")

    out_path = Path(args.out).resolve()
    tablas_enriquecidas = _transform_tables_markdown(tablas_txt, results_dir, out_path.parent)
    final_txt = plantilla.replace("<!--RESULTADOS-->", tablas_enriquecidas)
    out_path.write_text(final_txt, encoding="utf-8")

    n_imgs, n_links, broken = _verify_relative_links(final_txt, out_path.parent)
    if broken:
        sys.exit(f"ERROR: enlaces relativos rotos en {out_path}: {broken}")
    print(
        f"Escrito {out_path} ({len(final_txt)} caracteres, "
        f"{n_imgs} imágenes verificadas, {n_links} enlaces a mapas verificados, 0 rotos)."
    )


if __name__ == "__main__":
    main()
