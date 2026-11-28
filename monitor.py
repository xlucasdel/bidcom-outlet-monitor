import urllib.request
import urllib.error

url = "https://bidcom.com.ar/outlet"

try:
    request = urllib.request.Request(url)

    with urllib.request.urlopen(request, timeout=30) as response:
        html = response.read().decode("utf-8", errors="replace")
        print("Estado HTTP:", response.status)
        print("Contenido recibido:", len(html))
        print(html[:2000])

except urllib.error.HTTPError as error:
    print("Error HTTP:", error.code)
    raise
