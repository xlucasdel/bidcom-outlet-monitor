import os
import re
import json
import urllib.request
import urllib.parse
import unicodedata
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://www.pelismkvhd.com/"
ARCHIVO = Path("titulos_peliculas.json")

TOKEN = os.environ["TELEGRAM_TOKEN"].strip()
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()


def avisar(texto):
    datos = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": texto
    }).encode()

    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    try:
        with urllib.request.urlopen(
            url, data=datos, timeout=30
        ) as respuesta:
            if not json.load(respuesta).get("ok"):
                raise ValueError()
    except Exception:
        raise SystemExit("Error de Telegram") from None


peliculas = {}

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()

    respuesta = page.goto(
        URL,
        wait_until="domcontentloaded",
        timeout=60000
    )

    if respuesta is None or respuesta.status >= 400:
        raise SystemExit("Error de acceso")

    for elemento in page.locator("h2, h3, h4, img[alt]").all():
        texto = (
            elemento.get_attribute("alt")
            or elemento.inner_text()
        ).strip()

        if re.search(
            r"temporada|episodio|capitulo|serie",
            texto, re.I
        ):
            continue

        coincidencia = re.search(
            r"^(.+?)\s*[\(\[]((?:19|20)\d{2})[\)\]]",
            texto
        )

        if not coincidencia:
            continue

        titulo = coincidencia.group(1).strip()
        anio = coincidencia.group(2)

        clave = unicodedata.normalize(
            "NFKD", titulo
        ).encode("ascii", "ignore").decode().lower()

        clave = re.sub(r"[^a-z0-9]+", " ", clave).strip()
        clave = f"{clave} {anio}"

        peliculas[clave] = f"{titulo} ({anio})"

    browser.close()

if not peliculas:
    raise SystemExit("No se identificaron titulos")

print("Peliculas identificadas:", len(peliculas))

for titulo in peliculas.values():
    print(titulo)

if not ARCHIVO.exists():
    avisar(
        "🎬 Monitor de peliculas activado.\n"
        f"Titulos registrados: {len(peliculas)}"
    )

    conocidos = set(peliculas)

else:
    conocidos = set(json.loads(
        ARCHIVO.read_text(encoding="utf-8")
    ))

    nuevos = set(peliculas) - conocidos

    for clave in sorted(nuevos):
        avisar(
            "🎬 NUEVO TITULO DETECTADO\n\n"
            + peliculas[clave]
        )
        conocidos.add(clave)

    print("Titulos nuevos:", len(nuevos))

ARCHIVO.write_text(
    json.dumps(sorted(conocidos), indent=2),
    encoding="utf-8"
)
