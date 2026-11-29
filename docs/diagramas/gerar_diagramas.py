"""Renderiza os diagramas Mermaid (*.mmd) desta pasta em PNG usando um navegador (Playwright).

Uso: python docs/diagramas/gerar_diagramas.py --mermaid caminho/para/mermaid.min.js
(obtenha o arquivo com: npm pack mermaid && tar xzf mermaid-*.tgz -> package/dist/mermaid.min.js)
"""
import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

PASTA = Path(__file__).resolve().parent
HTML = """<!doctype html><html><head><meta charset="utf-8"><script>{js}</script>
<style>body{{margin:0;background:#fff;font-family:Arial,sans-serif}}#d{{padding:24px;display:inline-block}}</style></head>
<body><div id="d"></div><script>
mermaid.initialize({{startOnLoad:false, theme:'base', securityLevel:'loose',
  themeVariables:{{primaryColor:'#d9ebe6', primaryBorderColor:'#12443d', primaryTextColor:'#17201e',
  lineColor:'#2d7a6e', secondaryColor:'#fdf3d8', tertiaryColor:'#f4f7f5', fontFamily:'Arial'}},
  er:{{useMaxWidth:false}}, flowchart:{{useMaxWidth:false}}, class:{{useMaxWidth:false}} }});
mermaid.render('g', {src}).then(r => {{
  document.getElementById('d').innerHTML = r.svg;
  const svg = document.querySelector('#d svg');
  const caixa = svg.viewBox.baseVal;
  svg.style.maxWidth = 'none';
  svg.setAttribute('width', caixa.width);
  svg.setAttribute('height', caixa.height);
  window.pronto = true; }})
  .catch(e => {{ document.body.innerText = 'ERRO ' + e; window.pronto = true; }});
</script></body></html>"""


def limitar_tamanho(caminho: Path, max_pixels: int = 20_000_000) -> None:
    """Reduz imagens muito grandes (o Google Docs aceita no máximo 25 megapixels)."""
    from PIL import Image

    with Image.open(caminho) as img:
        largura, altura = img.size
        if largura * altura <= max_pixels:
            return
        fator = (max_pixels / (largura * altura)) ** 0.5
        img.resize((int(largura * fator), int(altura * fator)), Image.LANCZOS).save(caminho, optimize=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mermaid", required=True)
    parser.add_argument("--escala", type=float, default=2)
    args = parser.parse_args()
    js = Path(args.mermaid).read_text(encoding="utf-8")
    with sync_playwright() as p:
        try:
            nav = p.chromium.launch(executable_path="/usr/bin/google-chrome") if Path("/usr/bin/google-chrome").exists() else p.chromium.launch()
        except Exception:  # noqa: BLE001
            nav = p.chromium.launch(channel="chrome")
        pagina = nav.new_page(device_scale_factor=args.escala, viewport={"width": 1600, "height": 1000})
        for arquivo in sorted(PASTA.glob("*.mmd")):
            html = HTML.format(js=js, src=json.dumps(arquivo.read_text(encoding="utf-8")))
            pagina.set_content(html)
            pagina.wait_for_function("window.pronto === true", timeout=60000)
            if "ERRO" in pagina.inner_text("body")[:10]:
                raise SystemExit(f"{arquivo.name}: {pagina.inner_text('body')}")
            destino = arquivo.with_suffix(".png")
            pagina.locator("#d").screenshot(path=str(destino))
            limitar_tamanho(destino)
            print("gerado", arquivo.with_suffix(".png").name)
        nav.close()


if __name__ == "__main__":
    main()
