"""
summary_templates.py
--------------------
Plantillas de texto y configuraciones para resúmenes ejecutivos.

Contiene:
- Plantillas de texto para cada sección del resumen
- Listas de categorías positivas/negativas
- Keywords para clasificación de sentimiento
- Umbrales de criticidad y decisión
- Criterios de aceptación por tipo de problema
- Mapeos de dimensiones y labels

Autor: Práctica Profesional PROTECCIÓN
"""

# ═══════════════════════════════════════════════════════════════════════════════
# PLANTILLAS DE TEXTO
# ═══════════════════════════════════════════════════════════════════════════════

DIAGNOSIS_TEMPLATE = """- **Satisfacción Actual:** {satisfaccion:.2f}%
- **Diferencia vs Promedio Total:** {diferencia:+.2f}% ({tendencia})
- **Peso en Satisfacción Total:** {peso:.2f}%
- **Total de Comentarios Analizados:** {total_comentarios}
- **Distribución:** {pct_positivos:.1f}% positivos, {pct_negativos:.1f}% negativos, {pct_neutros:.1f}% neutros"""


IMPACT_TEMPLATE = """- Para aumentar 1% la satisfacción total, este {dimension} debe mejorar {mejora_necesaria:.1f}%
- Una mejora de 5% en este {dimension} aumentaría {impacto_5pct:.2f}% la satisfacción total
- Este {dimension} representa {total_encuestas:,} de {total_global:,} encuestas totales ({peso:.2f}%)
- **Oportunidad:** Con su volumen de uso, pequeñas mejoras tienen impacto visible"""


TOPICS_TEMPLATE = """{contenido}"""


RECOMMENDATIONS_TEMPLATE = """{contenido}"""


USER_STORY_TEMPLATE = """Como {usuario_tipo},
Quiero {necesidad},
Para {beneficio}.

CRITERIOS DE ACEPTACIÓN:
{criterios}

IMPACTO ESPERADO:
{impacto_esperado}"""


# ═══════════════════════════════════════════════════════════════════════════════
# CLASIFICACIÓN DE CATEGORÍAS
# ═══════════════════════════════════════════════════════════════════════════════

# Categorías conocidas como positivas (lista exacta de nombres)
POSITIVE_CATEGORIES = [
    "Agradecimiento por buen servicio",
    "Proceso rápido, fácil y ágil",
    "Experiencia positiva general",
    "Satisfacción con la atención recibida",
    "Facilidad de uso del portal",
    "Claridad de la información",
    "Resolución efectiva del problema",
    "Agilidad en la respuesta",
    "Buena comunicación",
    "Servicio eficiente"
]

# Categorías conocidas como negativas (lista exacta de nombres)
NEGATIVE_CATEGORIES = [
    "Demoras en aprobación o procesamiento",
    "Errores en el sistema o plataforma",
    "Información confusa o incompleta",
    "Dificultad en el proceso",
    "Problemas de acceso o ingreso",
    "Falta de claridad en requisitos",
    "Respuestas lentas o sin respuesta",
    "Problemas con documentos o carga de archivos",
    "Limitaciones del sistema",
    "Insatisfacción con tiempos de espera",
    "Confusión sobre pasos a seguir",
    "Errores técnicos recurrentes",
    "Falta de retroalimentación del sistema",
    "Dificultad para encontrar información",
    "Problemas con la interfaz"
]

# Keywords para clasificación cuando no hay match exacto
POSITIVE_KEYWORDS = [
    "agradecimiento",
    "gracias",
    "satisfecho",
    "satisfacción",
    "excelente",
    "muy bueno",
    "bueno",
    "rápido",
    "ágil",
    "fácil",
    "simple",
    "claro",
    "clara",
    "eficiente",
    "efectivo",
    "positivo",
    "positiva",
    "felicitaciones",
    "bien",
    "contento",
    "amable",
    "atención",
    "servicio"
]

NEGATIVE_KEYWORDS = [
    "demora",
    "demoras",
    "lento",
    "tardanza",
    "espera",
    "error",
    "errores",
    "falla",
    "fallas",
    "problema",
    "problemas",
    "confuso",
    "confusa",
    "difícil",
    "complicado",
    "malo",
    "mala",
    "negativo",
    "negativa",
    "insatisfecho",
    "insatisfacción",
    "frustración",
    "frustrado",
    "rechazado",
    "rechazo",
    "no funciona",
    "no sirve",
    "incompleto",
    "incompleta",
    "falta",
    "faltan"
]


# ═══════════════════════════════════════════════════════════════════════════════
# UMBRALES Y CONFIGURACIONES
# ═══════════════════════════════════════════════════════════════════════════════

# Umbral mínimo de comentarios para generar Historia de Usuario
MIN_COMMENTS_FOR_HU = 5

# Porcentaje mínimo de comentarios negativos para generar HU
MIN_NEGATIVE_PERCENTAGE = 20.0

# Score mínimo para considerar un problema como crítico
CRITICAL_SCORE_THRESHOLD = 30.0

# Peso mínimo de una categoría para ser considerada significativa
MIN_CATEGORY_WEIGHT = 15.0


# ═══════════════════════════════════════════════════════════════════════════════
# CRITERIOS DE ACEPTACIÓN POR TIPO DE PROBLEMA
# ═══════════════════════════════════════════════════════════════════════════════

ACCEPTANCE_CRITERIA_MAP = {
    "demoras": [
        "- Notificación automática al recibir la solicitud (confirmación inmediata)",
        "- Visibilidad del estado en tiempo real dentro del portal",
        "- Tiempo estimado de procesamiento visible en cada etapa",
        "- Alerta automática cuando cambie el estado a 'En revisión' o 'Aprobado/Rechazado'",
        "- Historial de cambios de estado disponible para consulta"
    ],
    
    "errores": [
        "- Mensaje de error claro, específico y con lenguaje comprensible",
        "- Sugerencias de solución incluidas en el mensaje de error",
        "- Registro automático del error para soporte técnico",
        "- Opción de reintentar la operación sin perder datos ingresados",
        "- Canal alternativo de contacto visible cuando hay errores técnicos"
    ],
    
    "confusion": [
        "- Tooltips explicativos en cada campo del formulario",
        "- Ejemplos de llenado correcto visibles junto a los campos",
        "- Validación en tiempo real con mensajes claros de error",
        "- Guía paso a paso visible durante todo el proceso",
        "- Preguntas frecuentes (FAQ) contextual en cada pantalla"
    ],
    
    "acceso": [
        "- Proceso de recuperación de contraseña simplificado",
        "- Mensajes de error de autenticación específicos (usuario vs contraseña)",
        "- Opción de 'Recordar este dispositivo' para usuarios frecuentes",
        "- Múltiples métodos de autenticación (correo, SMS, preguntas de seguridad)",
        "- Soporte en línea disponible durante el proceso de ingreso"
    ],
    
    "documentos": [
        "- Indicación clara de formatos aceptados (PDF, JPG, PNG, tamaño máximo)",
        "- Previsualización del documento antes de enviar",
        "- Barra de progreso durante la carga de archivos",
        "- Validación automática de calidad/legibilidad del documento",
        "- Opción de reemplazar documentos antes de enviar definitivamente"
    ],
    
    "informacion": [
        "- Buscador interno mejorado con autocompletado",
        "- Sección de ayuda reorganizada por temas más buscados",
        "- Videos tutoriales cortos (< 2 min) para procesos clave",
        "- Glosario de términos técnicos con ejemplos",
        "- Chat de ayuda contextual en cada sección"
    ],
    
    "default": [
        "- Solución que aborde directamente el problema identificado",
        "- Pruebas de usabilidad con usuarios reales antes del despliegue",
        "- Métricas de éxito definidas y monitoreadas",
        "- Retroalimentación continua de usuarios habilitada",
        "- Plan de rollback en caso de que la solución no funcione como se espera"
    ]
}


# ═══════════════════════════════════════════════════════════════════════════════
# MAPEOS DE DIMENSIONES Y LABELS
# ═══════════════════════════════════════════════════════════════════════════════

DIMENSION_LABELS = {
    "modulo": "módulo",
    "segmentocliente": "segmento de cliente",
    "canal": "canal de atención"
}


def get_dimension_label(filtro_tipo: str) -> str:
    """
    Retorna el label legible para una dimensión.
    
    Args:
        filtro_tipo: "modulo", "segmentocliente", o "canal"
        
    Returns:
        Label legible (ej: "módulo", "segmento de cliente")
    """
    return DIMENSION_LABELS.get(filtro_tipo, filtro_tipo)


# ═══════════════════════════════════════════════════════════════════════════════
# HELPERS PARA CONSTRUCCIÓN DE TEXTO
# ═══════════════════════════════════════════════════════════════════════════════

def format_percentage(value: float, decimals: int = 1) -> str:
    """Formatea un valor como porcentaje con signo."""
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.{decimals}f}%"


def format_number(value: int) -> str:
    """Formatea un número con separadores de miles."""
    return f"{value:,}"


def get_tendencia_emoji(diferencia: float) -> str:
    """Retorna un emoji según la tendencia."""
    if diferencia > 1.0:
        return "📈"
    elif diferencia < -1.0:
        return "📉"
    else:
        return "➡️"


def get_criticidad_emoji(score: float) -> str:
    """Retorna un emoji según el score de criticidad."""
    if score >= CRITICAL_SCORE_THRESHOLD:
        return "🚨"
    elif score >= 20.0:
        return "⚠️"
    else:
        return "ℹ️"


# ═══════════════════════════════════════════════════════════════════════════════
# VALIDACIÓN DE CONFIGURACIONES
# ═══════════════════════════════════════════════════════════════════════════════

def validate_config():
    """
    Valida que las configuraciones sean consistentes.
    Lanza excepciones si hay problemas.
    """
    # Validar que los umbrales sean razonables
    assert 0 < MIN_COMMENTS_FOR_HU <= 20, "MIN_COMMENTS_FOR_HU debe estar entre 1 y 20"
    assert 0 < MIN_NEGATIVE_PERCENTAGE <= 100, "MIN_NEGATIVE_PERCENTAGE debe estar entre 0 y 100"
    assert 0 < CRITICAL_SCORE_THRESHOLD <= 100, "CRITICAL_SCORE_THRESHOLD debe estar entre 0 y 100"
    
    # Validar que haya categorías definidas
    assert len(POSITIVE_CATEGORIES) > 0, "Debe haber al menos 1 categoría positiva definida"
    assert len(NEGATIVE_CATEGORIES) > 0, "Debe haber al menos 1 categoría negativa definida"
    
    # Validar que haya keywords
    assert len(POSITIVE_KEYWORDS) > 0, "Debe haber al menos 1 keyword positiva"
    assert len(NEGATIVE_KEYWORDS) > 0, "Debe haber al menos 1 keyword negativa"
    
    # Validar que no haya duplicados entre positivas y negativas
    categorias_duplicadas = set(POSITIVE_CATEGORIES) & set(NEGATIVE_CATEGORIES)
    assert len(categorias_duplicadas) == 0, f"Categorías duplicadas: {categorias_duplicadas}"
    
    # Validar que existan criterios de aceptación para default
    assert "default" in ACCEPTANCE_CRITERIA_MAP, "Debe existir criterio 'default'"
    assert len(ACCEPTANCE_CRITERIA_MAP["default"]) > 0, "Criterio 'default' no puede estar vacío"


# ═══════════════════════════════════════════════════════════════════════════════
# EXPORTACIÓN DE CONFIGURACIÓN COMPLETA
# ═══════════════════════════════════════════════════════════════════════════════

def get_summary_config() -> dict:
    """
    Retorna un diccionario con toda la configuración.
    Útil para debugging o exportar configuración.
    """
    return {
        "umbrales": {
            "min_comments_for_hu": MIN_COMMENTS_FOR_HU,
            "min_negative_percentage": MIN_NEGATIVE_PERCENTAGE,
            "critical_score_threshold": CRITICAL_SCORE_THRESHOLD,
            "min_category_weight": MIN_CATEGORY_WEIGHT
        },
        "categorias": {
            "positivas": len(POSITIVE_CATEGORIES),
            "negativas": len(NEGATIVE_CATEGORIES)
        },
        "keywords": {
            "positivas": len(POSITIVE_KEYWORDS),
            "negativas": len(NEGATIVE_KEYWORDS)
        },
        "criterios_aceptacion": list(ACCEPTANCE_CRITERIA_MAP.keys())
    }


# ═══════════════════════════════════════════════════════════════════════════════
# EJECUCIÓN DE VALIDACIÓN AL IMPORTAR
# ═══════════════════════════════════════════════════════════════════════════════

# Validar configuración al importar el módulo
try:
    validate_config()
except AssertionError as e:
    print(f"⚠️ ERROR EN CONFIGURACIÓN DE RESÚMENES: {e}")
    raise


# ═══════════════════════════════════════════════════════════════════════════════
# EJEMPLO DE USO
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("═" * 70)
    print("CONFIGURACIÓN DE RESÚMENES - PROTECCIÓN AFP")
    print("═" * 70)
    
    config = get_summary_config()
    
    print("\n📊 UMBRALES:")
    for key, value in config["umbrales"].items():
        print(f"  • {key}: {value}")
    
    print("\n📋 CATEGORÍAS:")
    for key, value in config["categorias"].items():
        print(f"  • {key}: {value}")
    
    print("\n🔑 KEYWORDS:")
    for key, value in config["keywords"].items():
        print(f"  • {key}: {value}")
    
    print("\n✓ CRITERIOS DE ACEPTACIÓN DISPONIBLES:")
    for tipo in config["criterios_aceptacion"]:
        num_criterios = len(ACCEPTANCE_CRITERIA_MAP[tipo])
        print(f"  • {tipo}: {num_criterios} criterios")
    
    print("\n✅ Configuración validada correctamente")
    print("═" * 70)