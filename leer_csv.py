import pandas as pd

# Leer el archivo CSV
df = pd.read_csv(r"c:\Proyecto Practica\Encuestas\Encuestas_Satisfaccion_Abril.csv")

# 1. Conteo Total (Pandas ignora el encabezado automáticamente)
total_encuestas = len(df)

# 2. Conteo Específico
# Nota: Asegúrate de que 'Nombre de la Encuesta' sea el nombre exacto de tu columna
columna_objetivo = 'modulo' 
valor_buscado = "RETIROS PENSIONES VOLUNTARIAS"

cantidad_especifica = len(df[df[columna_objetivo] == valor_buscado])

# --- Imprimir Resultados ---
print(f"Total de encuestas (registros): {total_encuestas}")
print(f"Total de '{valor_buscado}': {cantidad_especifica}")