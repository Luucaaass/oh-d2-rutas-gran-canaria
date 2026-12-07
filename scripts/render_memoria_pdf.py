#!/usr/bin/env python3
"""Renderiza memoria/memoria.md a memoria/memoria.pdf usando Chrome/Edge headless + KaTeX.

Genera un HTML temporal con Marked y KaTeX (cargados vía CDN jsDelivr) dentro de un
directorio temporal que se limpia automáticamente al finalizar, evitando ensuciar
`memoria/` con ficheros intermedios.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KATEX_CSS = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css"
MARKED_JS = "https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"
KATEX_JS = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <base href="{base_href}" />
  <title>D2 · Búsqueda de rutas óptimas en la red viaria de Gran Canaria</title>
  <link rel="stylesheet" href="{katex_css}" />
  <script src="{marked_js}"></script>
  <script src="{katex_js}"></script>
  <style>
    @page {{
      size: A4;
      margin: 15mm 14mm 16mm 14mm;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
      font-size: 9.6pt;
      line-height: 1.48;
      color: #1f2937;
      margin: 0;
      padding: 0;
    }}
    h1 {{
      font-size: 18pt;
      color: #0f172a;
      border-bottom: 2px solid #1d4ed8;
      padding-bottom: 6px;
      margin: 0 0 8px 0;
      line-height: 1.2;
    }}
    h2 {{
      font-size: 13pt;
      color: #1e3a8a;
      border-bottom: 1px solid #cbd5e1;
      padding-bottom: 3px;
      margin-top: 18px;
      margin-bottom: 8px;
      break-after: avoid;
      page-break-after: avoid;
    }}
    h3 {{
      font-size: 10.6pt;
      color: #1e40af;
      margin-top: 13px;
      margin-bottom: 5px;
      break-after: avoid;
      page-break-after: avoid;
    }}
    p {{
      margin: 0 0 7px 0;
      text-align: justify;
    }}
    ul, ol {{
      margin: 4px 0 8px 0;
      padding-left: 20px;
    }}
    li {{
      margin-bottom: 2.5px;
    }}
    hr {{
      border: 0;
      border-top: 1px solid #e2e8f0;
      margin: 12px 0;
    }}
    code {{
      font-family: Consolas, "Cascadia Mono", monospace;
      font-size: 8.4pt;
      background: #f1f5f9;
      padding: 1px 3px;
      border-radius: 3px;
      color: #0f172a;
    }}
    pre {{
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-left: 3px solid #1d4ed8;
      border-radius: 4px;
      padding: 8px 10px;
      overflow-x: hidden;
      white-space: pre-wrap;
      font-size: 8pt;
      line-height: 1.38;
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    pre code {{
      background: transparent;
      padding: 0;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 8px 0 10px 0;
      font-size: 7.4pt;
      line-height: 1.25;
      table-layout: auto;
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    table.wide-table {{
      font-size: 6.35pt;
      table-layout: fixed;
      word-wrap: break-word;
    }}
    th, td {{
      border: 1px solid #cbd5e1;
      padding: 3.5px 4px;
      text-align: left;
      vertical-align: middle;
    }}
    th {{
      background: #eff6ff;
      color: #1e3a8a;
      font-weight: 600;
    }}
    tr:nth-child(even) td {{
      background: #f8fafc;
    }}
    figure {{
      margin: 8px auto 10px auto;
      text-align: center;
      break-inside: avoid;
      page-break-inside: avoid;
    }}
    figure img {{
      max-width: 94%;
      max-height: 82mm;
      height: auto;
      border: 1px solid #e2e8f0;
      border-radius: 3px;
      padding: 2px;
      background: #ffffff;
    }}
    figcaption {{
      font-size: 7.8pt;
      color: #475569;
      margin-top: 3px;
      font-style: italic;
    }}
    .katex-display {{
      margin: 8px 0 !important;
      overflow-x: visible;
    }}
    a {{
      color: #1d4ed8;
      text-decoration: none;
    }}
  </style>
</head>
<body>
  <main id="content"></main>
  <script>
    const RAW_MD = {raw_md_json};

    function renderMarkdownWithKaTeX(src) {{
      const codeBlocks = [];
      let text = src.replace(/```[\\s\\S]*?```/g, (m) => {{
        const id = codeBlocks.length;
        codeBlocks.push(m);
        return `@@CODEBLOCK_${{id}}@@`;
      }});
      const inlineCodes = [];
      text = text.replace(/`[^`\\n]+`/g, (m) => {{
        const id = inlineCodes.length;
        inlineCodes.push(m);
        return `@@INLINECODE_${{id}}@@`;
      }});

      const mathItems = [];
      // Ecuaciones en bloque $$...$$
      text = text.replace(/\\$\\$([\\s\\S]+?)\\$\\$/g, (_, tex) => {{
        const id = mathItems.length;
        mathItems.push({{ tex: tex.trim(), display: true }});
        return `\\n@@MATH_${{id}}@@\\n`;
      }});
      // Ecuaciones en línea $...$
      text = text.replace(/\\$([^$\\n]+?)\\$/g, (_, tex) => {{
        const id = mathItems.length;
        mathItems.push({{ tex: tex.trim(), display: false }});
        return `@@MATH_${{id}}@@`;
      }});

      // Restaurar bloques de código antes de parsear Markdown
      text = text.replace(/@@INLINECODE_(\\d+)@@/g, (_, i) => inlineCodes[Number(i)]);
      text = text.replace(/@@CODEBLOCK_(\\d+)@@/g, (_, i) => codeBlocks[Number(i)]);

      marked.setOptions({{ gfm: true, breaks: false }});
      let html = marked.parse(text);

      // Renderizar fórmulas LaTeX con KaTeX
      html = html.replace(/@@MATH_(\\d+)@@/g, (_, i) => {{
        const item = mathItems[Number(i)];
        return katex.renderToString(item.tex, {{
          displayMode: item.display,
          throwOnError: false,
          strict: false,
        }});
      }});

      const container = document.getElementById("content");
      container.innerHTML = html;

      // Envolver imágenes sueltas en <figure> con pie de figura
      container.querySelectorAll("p > img").forEach((img) => {{
        const p = img.parentElement;
        if (p && p.childNodes.length === 1) {{
          const fig = document.createElement("figure");
          const cap = document.createElement("figcaption");
          cap.textContent = img.alt || "";
          p.replaceWith(fig);
          fig.appendChild(img);
          if (cap.textContent) fig.appendChild(cap);
        }}
      }});

      // Estilo compacto para tablas anchas del benchmark (>= 9 columnas)
      container.querySelectorAll("table").forEach((tbl) => {{
        const cols = tbl.querySelectorAll("thead th").length;
        if (cols >= 9) {{
          tbl.classList.add("wide-table");
        }}
      }});
    }}

    renderMarkdownWithKaTeX(RAW_MD);
  </script>
</body>
</html>
"""


def find_browser(explicit_path: str | None = None) -> Path:
    """Localiza un binario de Google Chrome, Chromium o Microsoft Edge."""
    if explicit_path:
        candidate = Path(explicit_path)
        if candidate.is_file():
            return candidate
        sys.exit(f"ERROR: no se encontró el navegador indicado en --browser: {candidate}")

    candidates_in_path = (
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "chrome",
        "msedge",
    )
    for name in candidates_in_path:
        found = shutil.which(name)
        if found:
            return Path(found)

    platform_paths: list[Path] = []
    if sys.platform == "win32":
        program_files = [
            os.environ.get("PROGRAMFILES", r"C:\Program Files"),
            os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
            os.environ.get("LOCALAPPDATA", ""),
        ]
        rel_bins = (
            r"Google\Chrome\Application\chrome.exe",
            r"Microsoft\Edge\Application\msedge.exe",
            r"Chromium\Application\chrome.exe",
        )
        for base in program_files:
            if not base:
                continue
            for rel in rel_bins:
                platform_paths.append(Path(base) / rel)
    elif sys.platform == "darwin":
        platform_paths.extend(
            [
                Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
                Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
            ]
        )

    for candidate in platform_paths:
        if candidate.is_file():
            return candidate

    sys.exit(
        "ERROR: no se encontró Google Chrome, Chromium ni Microsoft Edge.\n"
        "Instala uno de ellos o pásalo explícitamente con --browser /ruta/al/navegador."
    )


def build_html(md_path: Path) -> str:
    """Construye el documento HTML autocontenido con rutas relativas a md_path.parent."""
    md_text = md_path.read_text(encoding="utf-8")
    base_href = md_path.parent.resolve().as_uri() + "/"
    return HTML_TEMPLATE.format(
        base_href=base_href,
        katex_css=KATEX_CSS,
        marked_js=MARKED_JS,
        katex_js=KATEX_JS,
        raw_md_json=json.dumps(md_text, ensure_ascii=False),
    )


def render_pdf(
    md_path: Path,
    pdf_path: Path,
    browser_path: Path,
    virtual_time_budget_ms: int = 15000,
    timeout_s: int = 120,
) -> None:
    """Renderiza md_path en pdf_path usando un directorio temporal que se elimina al salir."""
    html_content = build_html(md_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="d2rutas_pdf_") as tmp_str:
        tmp_dir = Path(tmp_str)
        tmp_html = tmp_dir / "memoria_render.html"
        tmp_pdf = tmp_dir / "memoria.pdf"
        tmp_profile = tmp_dir / "chrome_profile"
        tmp_html.write_text(html_content, encoding="utf-8")

        cmd = [
            str(browser_path),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--allow-file-access-from-files",
            "--no-pdf-header-footer",
            f"--virtual-time-budget={virtual_time_budget_ms}",
            f"--user-data-dir={tmp_profile}",
            f"--print-to-pdf={tmp_pdf}",
            tmp_html.resolve().as_uri(),
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        if result.returncode != 0 or not tmp_pdf.is_file() or tmp_pdf.stat().st_size == 0:
            stderr = (result.stderr or "").strip()
            sys.exit(
                f"ERROR: el navegador terminó con código {result.returncode} sin generar PDF.\n"
                f"Comando: {' '.join(cmd)}\n{stderr}"
            )

        shutil.copy2(tmp_pdf, pdf_path)


def main() -> None:
    raiz = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Exporta memoria/memoria.md a memoria/memoria.pdf con KaTeX vía Chrome/Edge headless."
    )
    parser.add_argument(
        "--input",
        default=str(raiz / "memoria" / "memoria.md"),
        help="Ruta al Markdown de entrada (por defecto: memoria/memoria.md).",
    )
    parser.add_argument(
        "--output",
        default=str(raiz / "memoria" / "memoria.pdf"),
        help="Ruta al PDF de salida (por defecto: memoria/memoria.pdf).",
    )
    parser.add_argument(
        "--browser",
        default=None,
        help="Ruta opcional al ejecutable de Chrome, Chromium o Edge.",
    )
    parser.add_argument(
        "--virtual-time-budget",
        type=int,
        default=15000,
        help="Presupuesto de tiempo virtual en ms para cargar KaTeX e imágenes (por defecto: 15000).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Tiempo máximo de espera del navegador en segundos (por defecto: 120).",
    )
    args = parser.parse_args()

    md_path = Path(args.input).resolve()
    pdf_path = Path(args.output).resolve()
    if not md_path.is_file():
        sys.exit(f"ERROR: no existe {md_path}. Ejecuta antes python scripts/build_memoria.py.")

    browser = find_browser(args.browser)
    render_pdf(
        md_path=md_path,
        pdf_path=pdf_path,
        browser_path=browser,
        virtual_time_budget_ms=args.virtual_time_budget,
        timeout_s=args.timeout,
    )
    size_mb = pdf_path.stat().st_size / (1024 * 1024)
    print(f"PDF generado correctamente en {pdf_path} ({size_mb:.2f} MiB) con {browser.name}.")


if __name__ == "__main__":
    main()
