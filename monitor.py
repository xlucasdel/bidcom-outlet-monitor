import os
import json
import re
import urllib.request
import urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://nino.ar/equipos-usados/"
ARCHIVO = Path("productos_nino.json")
MIGRACION = Path("nino_catalogo_completo.flag")

TOKEN = os.environ["TELEGRAM_TOKEN"].strip()
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()


def avisar(texto):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    datos = urllib.parse.urlencode({
        "chat_id": CHAT_ID,
        "text": texto
    }).encode()

    try:
        with urllib.request.urlopen(
            url, data=datos, timeout=30
        ) as respuesta:
            if not json.load(respuesta).get("ok"):
                raise ValueError()
    except Exception:
        raise SystemExit("Error de Telegram") from None


productos = {}

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()

    total_paginas = 3

    numero = 1

    while numero <= total_paginas:

        direccion = (
            URL if numero == 1
            else f"{URL}page/{numero}/"
        )

        print(f"Revisando pagina {numero}")

        respuesta = page.goto(
            direccion,
            wait_until="domcontentloaded",
            timeout=60000
        )

        if respuesta is None or respuesta.status >= 400:
            raise SystemExit(
                f"Error al acceder a pagina {numero}"
            )

        page.locator(
            'a[href*="/productos/"]'
        ).first.wait_for(
            state="attached",
            timeout=30000
        )

        texto_pagina = page.locator("body").inner_text()

        paginas = re.search(
            r"p[aá]gina\s*(?:\d+\s*)?de\s*(\d+)",
            texto_pagina,
            re.I
        )

        if paginas and numero == 1:
            total_paginas = int(paginas.group(1))

        if total_paginas > 30:
            raise SystemExit("Cantidad de paginas inesperada")

        encontrados = {}

        enlaces = page.locator('a[href*="/productos/"]')

        for enlace in enlaces.all():
            href = enlace.get_attribute("href")

            if not href:
                continue

            link = urllib.parse.urljoin(URL, href)
            partes = urllib.parse.urlsplit(link)

            if partes.hostname not in (
                "nino.ar", "www.nino.ar"
            ):
                continue

            if partes.path.rstrip("/") == "/productos":
                continue

            link = (
                "https://nino.ar"
                + partes.path.rstrip("/")
                + "/"
            )

            nombre = (
                enlace.get_attribute("title")
                or enlace.get_attribute("aria-label")
                or enlace.inner_text()
            ).strip()

            if not nombre:
                continue

            nombre = nombre.splitlines()[0].strip()

            if nombre.lower() in ("ver producto", "comprar"):
                continue

            tarjeta = enlace.locator(
                "xpath=ancestor::*[contains(@class,'js-item-product')][1]"
            )

            precio = "Consultar en la web"

            if tarjeta.count():
                texto = tarjeta.inner_text()

                precios = re.findall(
                    r"\$\s*[\d.,]+", texto
                )

                precios = [
                    x for x in precios
                    if x.replace(" ", "") != "$0,00"
                ]

                if precios:
                    precio = precios[0]

            encontrados[link] = {
                "nombre": nombre,
                "precio": precio
            }

         if not encontrados:
            if numero == 1:
                raise SystemExit("Catalogo sin productos")

            print(f"Pagina {numero} sin productos.")
            print("Fin del catalogo disponible.")
            break

        adicionales = set(encontrados) - set(productos)

        if numero > 1 and not adicionales:
            raise SystemExit(
                f"Pagina {numero} repetida"
            )

        productos.update(encontrados)

        print(
            f"Pagina {numero}: "
            f"{len(encontrados)} productos"
        )

        numero += 1
        page.wait_for_timeout(1000)

    browser.close()

if not productos:
    raise SystemExit("No se encontraron productos")

print("Total de productos:", len(productos))

conocidos = set()

if ARCHIVO.exists():
    conocidos = set(json.loads(
        ARCHIVO.read_text(encoding="utf-8")
    ))

nuevos = set(productos) - conocidos

for link in sorted(nuevos):
    producto = productos[link]

    avisar(
        "📷 PRODUCTO DETECTADO EN NINO\n\n"
        f"{producto['nombre']}\n"
        f"💰 {producto['precio']}\n\n"
        f"🔗 {link}"
    )

    conocidos.add(link)

print("Productos nuevos:", len(nuevos))

ARCHIVO.write_text(
    json.dumps(sorted(conocidos), indent=2),
    encoding="utf-8"
)
