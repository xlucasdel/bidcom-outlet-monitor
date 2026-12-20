import os
import json
import re
import urllib.request
import urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://nino.ar/equipos-usados/"
ARCHIVO = Path("productos_nino.json")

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

    for numero in range(1, 31):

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

        if respuesta is None:
            raise SystemExit("Sin respuesta de Nino")

        if respuesta.status == 404 and numero > 1:
            print("Fin de la paginacion")
            break

        if respuesta.status >= 400:
            raise SystemExit(
                f"Error HTTP {respuesta.status}"
            )

        page.wait_for_timeout(2500)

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

            if nombre.lower() in (
                "ver producto", "comprar"
            ):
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
                raise SystemExit(
                    "No se encontraron productos"
                )

            print(f"Pagina {numero} sin productos")
            print("Fin del catalogo")
            break

        adicionales = set(encontrados) - set(productos)

        if numero > 1 and not adicionales:
            print("Pagina repetida. Fin del catalogo.")
            break

        productos.update(encontrados)

        print(
            f"Pagina {numero}: "
            f"{len(encontrados)} productos"
        )

    else:
        raise SystemExit("Limite de paginas alcanzado")

    browser.close()


if not productos:
    raise SystemExit("Catalogo vacio")


print("Total de productos:", len(productos))


if ARCHIVO.exists():

    conocidos = set(json.loads(
        ARCHIVO.read_text(encoding="utf-8")
    ))

    nuevos = set(productos) - conocidos

    for link in sorted(nuevos):

        producto = productos[link]

        avisar(
            "📷 NUEVO PRODUCTO EN NINO\n\n"
            f"{producto['nombre']}\n"
            f"💰 {producto['precio']}\n\n"
            f"🔗 {link}"
        )

        conocidos.add(link)

    print("Productos nuevos:", len(nuevos))

else:

    conocidos = set(productos)

    avisar(
        "✅ Monitor Nino activado.\n"
        f"Productos registrados: {len(productos)}"
    )


ARCHIVO.write_text(
    json.dumps(sorted(conocidos), indent=2),
    encoding="utf-8"
)
