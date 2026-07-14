# Proyecto de Práctica 2026-1
## Canales Digitales - Juan Diego Acuña Giraldo

# Insight de Experiencia al Cliente
## Análisis Automatizado de Encuestas de Satisfacción — PROTECCIÓN

---

## ¿Qué es este proyecto?

El **Insight de Experiencia al Cliente** es una herramienta de análisis automático de encuestas de satisfacción del Portal de Afiliados de PROTECCIÓN AFP. Reemplaza el proceso manual de categorización de comentarios por un pipeline de NLP que agrupa, categoriza y analiza los comentarios de los afiliados, generando reportes ejecutivos con recomendaciones accionables.

---

## Características principales

- **Análisis automático** de comentarios de encuestas mediante clustering jerárquico por módulo
- **Categorización inteligente** con una Knowledge Base de 34 categorías en 10 clusters padre
- **Simulación de satisfacción** con algoritmo de metas realistas por volumen y satisfacción actual
- **Reportes ejecutivos** exportables a PDF con diagnóstico, análisis de impacto y plan de acción
- **Todo el procesamiento es local** — sin dependencia de APIs externas para clasificación
- **Consulta Splunk integrada** para facilitar la extracción de datos desde la fuente

---

## Estructura del proyecto

```
ProyectoPractica/
│
├── app/
│   ├── main.py                        # Router principal de la app
│   ├── assets/
│   │   ├── logo.png                   # Logo para favicon
│   │   └── logoPDF.jpeg               # Logo para encabezado del PDF
│   └── pages/
│       ├── home.py                    # Página de Inicio
│       ├── categorization.py          # Página de Categorización
│       ├── simulation.py              # Página de Simulación
│       ├── reports_page.py            # Página de Reportes
│       └── components/
│           └── sidebar.py             # Barra lateral de navegación
│
├── src/
│   ├── ingesta/
│   │   └── csv_loader.py              # Carga y limpieza del CSV de encuestas
│   ├── analysis/
│   │   ├── clustering.py              # Pipeline de clustering jerárquico
│   │   ├── transformer.py             # Vectorización TF-IDF / SBERT
│   │   ├── knowledge_base.py          # Base de conocimiento de 34 categorías
│   │   ├── semantic_matcher.py        # Validación semántica (requiere SBERT)
│   │   └── simulation/
│   │       ├── optimal_simulation.py  # Algoritmo de simulación óptima
│   │       └── module_recommendations.py  # Recomendaciones por módulo
│   ├── pipeline.py                    # Orquestador del pipeline completo
│   └── reports/
│       ├── reports_generator.py       # Generador de datos del reporte
│       ├── reports_summary.py         # Generador de resumen ejecutivo
│       ├── reports_formats.py         # Exportación a PDF (ReportLab)
│       └── templates/
│           └── summary_templates.py   # Plantillas y configuración del resumen
│
├── data/
│   └── raw/                           # Carpeta para CSVs de encuestas locales
│
├── requirements.txt                   # Dependencias del proyecto
├── IniciarApp.bat                     # Ejecutable para Windows
└── README.md                          # Este archivo
```

---

## Requisitos

- **Python 3.9+**
- **Windows** (el ejecutable `.bat` es para Windows; en Mac/Linux usar `streamlit run` directamente)
- Conexión a internet para la primera instalación de dependencias

### Dependencias principales

| Librería | Uso |
|---|---|
| `streamlit` | Framework de la interfaz web |
| `pandas` / `numpy` | Procesamiento de datos |
| `scikit-learn` | TF-IDF, SVD, KMeans |
| `reportlab` | Generación de PDFs |
| `sentence-transformers` | Vectorización semántica SBERT (opcional) |

---

## Instalación y ejecución

### Opción 1 — Ejecutable (recomendado para Windows)

1. Asegúrate de tener Python instalado y la carpeta `venv/` en la raíz del proyecto
2. Haz doble clic en **`IniciarApp.bat`**
3. La primera vez instala las dependencias automáticamente desde `requirements.txt`
4. La app se abre en el navegador en `http://localhost:8501`

### Opción 2 — Terminal

```bash
# 1. Activar entorno virtual
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac / Linux

# 2. Instalar dependencias (solo la primera vez)
pip install -r requirements.txt

# 3. Ejecutar la app
python -m streamlit run app/main.py
```

---

## Cómo usar la aplicación

### 1. Inicio
- Carga un archivo CSV exportado desde Splunk usando la consulta incluida en la app
- Inicia el análisis — el sistema procesa los comentarios automáticamente
- Visualiza métricas generales, tabla de encuestas y satisfacción por día

### 2. Categorización
- Explora las categorías identificadas para cada módulo/transacción
- Filtra por Transacción, Canal o Segmento
- Consulta el Resumen por Dimensión y la sección de cruces "¿Qué afecta más?"
- Revisa los comentarios por categoría con información de módulo y segmento

### 3. Simulación
- Ajusta manualmente los niveles de satisfacción por módulo
- Usa la **Simulación Óptima** para obtener metas realistas automáticamente
- Revisa el plan de acción "¿Cómo lo hacemos?" por módulo
- Meta de referencia: **91% de satisfacción general**

### 4. Reportes
- Genera reportes generales o filtrados por Transacción, Canal o Segmento
- Visualiza el Resumen del Análisis con Diagnóstico, Análisis de Impacto, Temas y Recomendaciones
- Descarga el reporte completo en **PDF** con logo corporativo

---

## Fuente de datos

Los datos provienen de encuestas de satisfacción del Portal de Afiliados, extraídas desde **Splunk**. La app incluye la consulta lista para copiar y ejecutar directamente en Splunk.

El CSV exportado debe contener las columnas:
`modulo`, `pregunta`, `respuesta`, `tipoidcliente`, `numeroidcliente`, `nombrecliente`, `segmentocliente`, `comentario`, `canal`, `fecha`, `medio`, `certificado`, `respuesta_num`

---

## Pipeline técnico

```
CSV (Splunk)
    │
    ▼
Carga y limpieza (csv_loader.py)
    │  - Filtro de no informativos
    │  - Normalización de columnas
    ▼
Vectorización (transformer.py)
    │  - TF-IDF + SVD (método principal)
    │  - SBERT multilingual (cuando hay acceso a internet)
    ▼
Clustering jerárquico (clustering.py)
    │  - KMeans por módulo (dimensión)
    │  - Auto-K con Silhouette Score
    │  - Anchor initialization por Knowledge Base
    ▼
Validación léxica individual (knowledge_base.py)
    │  - Score absoluto ≥ 6.0 → reasignar
    │  - Margen relativo ≥ 3.0 → reasignar
    │  - Reclasificación por calificación ≤ 3.7
    ▼
Resultados (cluster_label, cluster_padre)
    │
    ├──▶ Categorización (UI)
    ├──▶ Simulación (UI)
    └──▶ Reportes (PDF)
```

---

## Convenciones de visualización

| Métrica | Formato |
|---|---|
| Satisfacción promedio | `89.57/100` |
| Calificación promedio | `4.68/5` |
| Peso en Satisfacción Total | `24.33%` |
| Peso de categoría | `39.14%` |

---

## Notas técnicas

- **SBERT bloqueado por SSL corporativo**: el modelo semántico `paraphrase-multilingual-MiniLM-L12-v2` requiere descarga desde HuggingFace. Si hay restricción de red, el sistema cae automáticamente al modo léxico (Cambio 2-B)
- **Threading en Streamlit**: las llamadas a `progress.progress()` desde hilos secundarios no tienen efecto visual en Streamlit (falta de ScriptRunContext); el código de animación está presente pero puede no reflejarse visualmente
- **Encoding**: los archivos con caracteres especiales (tildes) deben crearse con UTF-8 explícito — el heredoc de bash puede causar corrupción `\xa1`

---

## Autor

**Práctica Profesional 2026**
Canales Digitales · PROTECCIÓN 