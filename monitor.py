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

    respuesta = page.goto(
        URL,
        wait_until="domcontentloaded",
        timeout=60000
    )

    if respuesta is None or respuesta.status >= 400:
        raise SystemExit("Error al acceder a Nino")

    page.locator(
        'a[href*="/productos/"]'
    ).first.wait_for(
        state="attached",
        timeout=30000
    )

    page.wait_for_timeout(3000)

    for intento in range(30):
        boton = page.locator(
            ".js-load-more-btn:visible"
        ).first

        if not boton.count():
            break

        cantidad = page.locator(
            'a[href*="/productos/"]'
        ).count()

        try:
            boton.scroll_into_view_if_needed(timeout=5000)
            boton.click(timeout=5000)

            page.wait_for_function(
                """n => document.querySelectorAll(
                    'a[href*="/productos/"]'
                ).length > n""",
                arg=cantidad,
                timeout=15000
            )

            page.wait_for_timeout(1500)

        except Exception:
            print("Advertencia: carga adicional incompleta")
            break

    enlaces = page.locator('a[href*="/productos/"]')

    for enlace in enlaces.all():
        href = enlace.get_attribute("href")

        if not href:
            continue

        link = urllib.parse.urljoin(URL, href)
        partes = urllib.parse.urlsplit(link)

        if partes.hostname not in ("nino.ar", "www.nino.ar"):
            continue

        if partes.path.rstrip("/") == "/productos":
            continue

        link = "https://nino.ar" + partes.path.rstrip("/") + "/"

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
            precios = re.findall(r"\$\s*[\d.,]+", texto)

            precios = [
                x for x in precios
                if x.replace(" ", "") != "$0,00"
            ]

            if precios:
                precio = precios[0]

        productos[link] = {
            "nombre": nombre,
            "precio": precio
        }

    browser.close()

if not productos:
    raise SystemExit("No se encontraron productos")

print("Productos encontrados:", len(productos))

if not ARCHIVO.exists():
    conocidos = set(productos)

    avisar(
        "Monitor Nino activado.\n"
        f"Productos registrados: {len(productos)}"
    )

else:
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

ARCHIVO.write_text(
    json.dumps(sorted(conocidos), indent=2),
    encoding="utf-8"
)
