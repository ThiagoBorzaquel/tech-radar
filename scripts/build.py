#!/usr/bin/env python3
"""Build static, crawlable section routes for Vercel and GitHub Pages."""
import argparse
import datetime as dt
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
SITE_URL = "https://tech-radar-coral.vercel.app"
SECTIONS = {
    "noticias": ("Notícias de tecnologia", "Notícias de tecnologia, IA, cripto, cibersegurança e games em português e inglês."),
    "mercado": ("Mercado tech", "Cotações de empresas e índices ligados a tecnologia, chips, IA e games."),
    "cripto": ("Criptomoedas", "Preços, mercado, rede Bitcoin, sentimento e notícias de criptoativos."),
    "seguranca": ("Cibersegurança", "Vulnerabilidades exploradas, vazamentos e notícias de cibersegurança."),
    "ia": ("IA e desenvolvimento", "Modelos de IA, papers, repositórios e notícias de desenvolvimento."),
    "espaco": ("Espaço", "Lançamentos espaciais e notícias de espaço e exploração."),
    "servicos": ("Status de serviços", "Disponibilidade de OpenAI, GitHub, Cloudflare e AWS."),
    "games": ("Games", "Lançamentos, jogos populares, ofertas e notícias de games."),
}
STATIC_FILES = ("privacidade.html", "termos.html", "manifest.webmanifest", "sw.js", "robots.txt")


def section_page(template, slug, heading, description, base_path=""):
    path = f"/{slug}/"
    title = f"{heading} — Tech Radar"
    canonical = SITE_URL + path
    html = template.replace(
        "<title>Tech Radar — IA, cripto, cibersegurança, hacks e tecnologia em tempo real</title>",
        f"<title>{title}</title>",
    )
    html = html.replace(
        '<link rel="canonical" href="https://tech-radar-coral.vercel.app/">',
        f'<link rel="canonical" href="{canonical}">',
    )
    html = html.replace(
        '<meta property="og:url" content="https://tech-radar-coral.vercel.app/">',
        f'<meta property="og:url" content="{canonical}">',
    )
    html = html.replace(
        '<meta property="og:title" content="Tech Radar — tecnologia em tempo real">',
        f'<meta property="og:title" content="{title}">',
    )
    html = html.replace(
        '<meta property="og:description" content="IA, cripto, cibersegurança, hacks, big techs e notícias. Fontes públicas.">',
        f'<meta property="og:description" content="{description}">',
    )
    html = html.replace(
        '<meta name="description" content="Painel de tecnologia: índices e big techs, IA (modelos e papers), criptoativos, vulnerabilidades exploradas, vazamentos, GitHub, Hacker News, lançamentos espaciais, games e notícias. Fontes públicas, atualizado a cada 10 minutos.">',
        f'<meta name="description" content="{description}">',
    )
    html = html.replace(
        '"url":"https://tech-radar-coral.vercel.app/"',
        f'"url":"{canonical}"',
    )
    fallback = (
        f'<main class="w" id="app"><h1>{heading}</h1>'
        f'<p>{description}</p><p>Dados atualizados de fontes públicas. '
        f'<a href="{base_path}/">Abrir o painel completo</a>.</p></main>'
    )
    html = html.replace('<main class="w" id="app"></main>', fallback)
    return html


def build(output, data_version=None, base_path=""):
    output.mkdir(parents=True, exist_ok=True)
    template = (ROOT / "index.html").read_text(encoding="utf-8")
    base_path = "/" + base_path.strip("/") if base_path.strip("/") else ""
    if base_path:
        template = template.replace('href="/manifest.webmanifest"', f'href="{base_path}/manifest.webmanifest"')
        template = template.replace('href="/assets/pwa-icon.svg"', f'href="{base_path}/assets/pwa-icon.svg"')
        template = template.replace('href="/privacidade.html"', f'href="{base_path}/privacidade.html"')
        template = template.replace('href="/termos.html"', f'href="{base_path}/termos.html"')
        template = template.replace('"/tech-radar/data/data.json"', f'"{base_path}/data/data.json"')
        template = template.replace('GH_PAGES?"/tech-radar/sw.js"', f'GH_PAGES?"{base_path}/sw.js"')
    if data_version:
        template = template.replace(f"{base_path}/data/data.json", f"{base_path}/data/data-{data_version}.json")
    (output / "index.html").write_text(template, encoding="utf-8")

    for slug, (heading, description) in SECTIONS.items():
        route = output / slug
        route.mkdir(parents=True, exist_ok=True)
        (route / "index.html").write_text(
            section_page(template, slug, heading, description, base_path), encoding="utf-8"
        )

    for filename in STATIC_FILES:
        content = (ROOT / filename).read_text(encoding="utf-8")
        if filename == "manifest.webmanifest" and base_path:
            content = content.replace('"/', f'"{base_path}/')
        if filename == "privacidade.html" or filename == "termos.html":
            if base_path:
                content = content.replace('href="/"', f'href="{base_path}/"')
        (output / filename).write_text(content, encoding="utf-8")
    shutil.copytree(ROOT / "assets", output / "assets", dirs_exist_ok=True)

    data_dir = output / "data"
    data_dir.mkdir(exist_ok=True)
    source_data = ROOT / "data" / "data.json"
    if source_data.exists():
        destination = f"data-{data_version}.json" if data_version else "data.json"
        shutil.copy2(source_data, data_dir / destination)

    today = dt.date.today().isoformat()
    urls = [("/", "1.0")] + [(f"/{slug}/", "0.8") for slug in SECTIONS]
    urls += [("/privacidade.html", "0.2"), ("/termos.html", "0.2")]
    sitemap = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    sitemap.extend(
        f"  <url><loc>{SITE_URL}{path}</loc><lastmod>{today}</lastmod><priority>{priority}</priority></url>"
        for path, priority in urls
    )
    sitemap.append("</urlset>")
    (output / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")
    (output / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n",
        encoding="utf-8",
    )
    with (output / "sitemap.xml").open(encoding="utf-8") as sitemap_file:
        if f"{SITE_URL}/noticias/" not in sitemap_file.read():
            raise ValueError("Sitemap is missing the news route")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--data-version")
    parser.add_argument("--base-path", default="")
    args = parser.parse_args()
    build(args.output.resolve(), args.data_version, args.base_path)
