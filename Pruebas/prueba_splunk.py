import splunklib.client as client
import splunklib.results as results
import requests

# Configuración
HOST = "proteccioncol.splunkcloud.com"
PORT = 8089
TOKEN = "TU_TOKEN_AQUÍ" # Generado en Settings -> Tokens en Splunk

# Conexión
service = client.connect(
    host=HOST,
    port=PORT,
    token=TOKEN,
    autologin=True
)

# La consulta extraída del tablero (ajustada con los filtros de tu URL)
# Nota: He mapeado los parámetros que pusiste en la URL al SPL
search_query = """
index="idx_gestionarmicxn1" source="eventos_encuestas_portal_afiliados" modulo="*"  NOT (modulo="PRONTO WEB" OR modulo="PRONTO WHATSAPP" OR "TRANSACCION CERTIFACIL" OR "TRANSACCION SEGUIMIENTO RETIRO DE CESANTIAS" OR "REALIZA SOLICITUD DE TRACKING AFILIADOS") 
|rex field=segmentocliente "(?<segmentocliente>[^-]+)"
|rex field=canal "(?<canal>[^_]+)"
|eval canal = case( modulo ="APP/TRANSVERSAL", "APP",canal="Portal","PORTAL",canal="App","APP", isnotnull(canal),canal,isnull(canal), "PORTAL")
|search segmentocliente = "*"  AND canal = "*" 

|eval satisfaccion=(respuesta-1)*25
|stats avg(satisfaccion) as SatisfaccionPromedio
|eval SatisfaccionPromedio=round(SatisfaccionPromedio, 2)
"""

# Ejecutar búsqueda
job = service.jobs.export(search_query, output_mode="json")
reader = results.JSONResultsReader(job)

datos_extraidos = []
for result in reader:
    if isinstance(result, dict):
        datos_extraidos.append(result)

# Ahora tienes los datos en una lista para enviarlos a Power Automate
print(f"Se extrajeron {len(datos_extraidos)} registros.")