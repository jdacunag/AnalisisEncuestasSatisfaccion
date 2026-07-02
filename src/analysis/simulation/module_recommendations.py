"""
module_recommendations.py
--------------------------
Genera el contenido de "¿Cómo lo hacemos?" para un módulo: identifica,
a partir de las categorías de comentarios (cluster_label / cluster_padre)
ya calculadas por el pipeline de clustering, cuál es el principal punto
de dolor del módulo y, si existe, una oportunidad de mejora secundaria
de menor severidad. Todo por reglas y plantillas — sin IA.

Criterios (acordados):
    1. Se excluyen las categorías genéricas que no apuntan a una acción
       de mejora concreta (EXCLUDED_CATEGORIES).
    2. De las restantes, se separan en dos niveles de severidad según
       su calificación promedio (escala 1-5):
         - ROJO   (urgente):           calificación < 3
         - AMARILLO (a vigilar):       3 <= calificación < 4
       Las de calificación >= 4 no se consideran un punto de dolor.
    3. Dentro de cada nivel, se elige la categoría con mayor "score":
         score = n_comentarios * (5 - calificacion_promedio)
       (más comentarios Y peor calificación = mayor prioridad)
    4. Se genera un texto de acción usando una plantilla específica
       según el cluster_padre de la categoría elegida.

Si no hay ninguna categoría elegible en ningún nivel, se indica
explícitamente que no hay puntos de dolor significativos.
"""

from dataclasses import dataclass, field
from typing import List, Optional


# ── Categorías excluidas del análisis (no apuntan a una mejora concreta) ────
EXCLUDED_CATEGORIES = {
    "Experiencia general positiva o agradecimiento",
    "Comentario breve sin contenido analizable",
    "Insatisfacción sin detalle específico",
    "Otros comentarios",
}

UMBRAL_ROJO = 3.0      # calificación < este valor => nivel rojo (urgente)
UMBRAL_AMARILLO = 4.0  # calificación < este valor (y >= UMBRAL_ROJO) => amarillo


# ── Plantillas de acción por cluster_padre ──────────────────────────────────
# Texto de la acción recomendada, sin mencionar la categoría ni los números
# (eso se agrega aparte) — son sugerencias concretas y específicas al tipo
# de problema, reutilizables para cualquier módulo que tenga ese cluster_padre.
ACTION_TEMPLATES = {
    "🔧 Problemas Técnicos": (
        "Revisar la estabilidad técnica del flujo (errores intermitentes, "
        "reinicios o bloqueos durante el proceso) y reforzar las pruebas "
        "de carga en los momentos de mayor uso."
    ),
    "🔐 Autenticación e Identidad": (
        "Optimizar el proceso de validación de identidad (biometría, OTP, "
        "claves) reduciendo los reintentos necesarios y mejorando los "
        "mensajes de error cuando la validación falla."
    ),
    "📋 Proceso y Trámite": (
        "Simplificar los pasos del trámite, reducir el número de "
        "interacciones requeridas y clarificar los requisitos desde el "
        "inicio para evitar reprocesos."
    ),
    "🏦 Cuenta Bancaria": (
        "Ampliar la cobertura de entidades bancarias soportadas y revisar "
        "la validación de datos de cuenta para evitar rechazos evitables."
    ),
    "🎧 Atención y Servicio": (
        "Fortalecer los canales de contacto con asesores (tiempos de "
        "respuesta, disponibilidad) y asegurar seguimiento a los casos "
        "que quedan pendientes de resolución."
    ),
    "ℹ️ Información y Claridad": (
        "Mejorar la claridad de la información mostrada (textos, ayudas "
        "contextuales) para que el usuario entienda qué se le pide y por qué."
    ),
    "📈 Financiero y Rendimientos": (
        "Revisar la presentación de cifras y rendimientos para que sean "
        "más fáciles de interpretar, y anticipar las dudas más frecuentes "
        "sobre variaciones en los montos."
    ),
    "💸 Retenciones y Cobros": (
        "Comunicar de forma más clara y anticipada los conceptos de "
        "retenciones o cobros aplicados, evitando sorpresas al usuario."
    ),
}

DEFAULT_ACTION_TEMPLATE = (
    "Revisar en detalle los comentarios de esta categoría para identificar "
    "acciones concretas de mejora."
)


@dataclass
class CategoryPainPoint:
    """Datos crudos de una categoría candidata a punto de dolor."""
    categoria: str
    cluster_padre: str
    n_comentarios: int
    calificacion_promedio: float
    score: float


@dataclass
class ModuleRecommendation:
    """
    Resultado de get_module_recommendation() para un módulo específico.

    nivel_principal: 'rojo' | 'amarillo' | 'ninguno'
    """
    modulo: str
    nivel_principal: str
    punto_principal: Optional[CategoryPainPoint] = None
    punto_secundario: Optional[CategoryPainPoint] = None  # nota amarilla adicional

    @property
    def texto_principal(self) -> str:
        if self.punto_principal is None:
            return (
                "No se identificaron puntos de dolor significativos en los "
                "comentarios de este módulo."
            )

        p = self.punto_principal
        accion = ACTION_TEMPLATES.get(p.cluster_padre, DEFAULT_ACTION_TEMPLATE)
        etiqueta = "el principal punto de dolor identificado" if self.nivel_principal == "rojo" \
            else "una oportunidad de mejora identificada"

        return (
            f"Para mejorar la satisfacción en **{self.modulo}**, {etiqueta} es "
            f"**{p.categoria}** ({p.n_comentarios} comentarios, "
            f"calificación {p.calificacion_promedio:.1f}/5). "
            f"Se recomienda priorizar acciones sobre: {accion}"
        )

    @property
    def texto_secundario(self) -> Optional[str]:
        if self.punto_secundario is None:
            return None

        p = self.punto_secundario
        accion = ACTION_TEMPLATES.get(p.cluster_padre, DEFAULT_ACTION_TEMPLATE)

        return (
            f"Adicionalmente, **{p.categoria}** muestra oportunidad de mejora "
            f"({p.n_comentarios} comentarios, calificación {p.calificacion_promedio:.1f}/5) "
            f"— aunque no es crítico, vale la pena revisar: {accion}"
        )


def get_module_recommendation(
    df_modulo,
    modulo_nombre: str,
    label_column: str = "cluster_label",
    parent_column: str = "cluster_padre",
    rating_column: str = "respuesta_num",
) -> ModuleRecommendation:
    """
    Calcula la recomendación "¿Cómo lo hacemos?" para un módulo específico.

    Args:
        df_modulo: DataFrame ya filtrado a un solo módulo (con columnas de
            clustering ya calculadas: cluster_label, cluster_padre, etc.)
        modulo_nombre: nombre del módulo, para el texto final
        label_column: columna con la categoría (default 'cluster_label')
        parent_column: columna con el cluster padre (default 'cluster_padre')
        rating_column: columna con el rating 1-5 (default 'respuesta_num')

    Returns:
        ModuleRecommendation con el texto principal y, si aplica, secundario.
    """
    if label_column not in df_modulo.columns or rating_column not in df_modulo.columns:
        return ModuleRecommendation(modulo=modulo_nombre, nivel_principal="ninguno")

    candidatos_rojo: List[CategoryPainPoint] = []
    candidatos_amarillo: List[CategoryPainPoint] = []

    categorias = df_modulo[label_column].dropna().unique()

    for categoria in categorias:
        if categoria in EXCLUDED_CATEGORIES:
            continue

        df_cat = df_modulo[df_modulo[label_column] == categoria]
        n = len(df_cat)
        if n == 0:
            continue

        valores = df_cat[rating_column].dropna()
        if len(valores) == 0:
            continue

        calificacion = valores.mean()

        if calificacion >= UMBRAL_AMARILLO:
            continue  # No es un punto de dolor

        cluster_padre = (
            df_cat[parent_column].mode().iloc[0]
            if parent_column in df_cat.columns and not df_cat[parent_column].mode().empty
            else ""
        )

        score = n * (5 - calificacion)

        punto = CategoryPainPoint(
            categoria=categoria,
            cluster_padre=cluster_padre,
            n_comentarios=n,
            calificacion_promedio=calificacion,
            score=score,
        )

        if calificacion < UMBRAL_ROJO:
            candidatos_rojo.append(punto)
        else:
            candidatos_amarillo.append(punto)

    mejor_rojo = max(candidatos_rojo, key=lambda p: p.score) if candidatos_rojo else None
    mejor_amarillo = max(candidatos_amarillo, key=lambda p: p.score) if candidatos_amarillo else None

    if mejor_rojo is not None:
        return ModuleRecommendation(
            modulo=modulo_nombre,
            nivel_principal="rojo",
            punto_principal=mejor_rojo,
            punto_secundario=mejor_amarillo,  # nota adicional si existe
        )

    if mejor_amarillo is not None:
        return ModuleRecommendation(
            modulo=modulo_nombre,
            nivel_principal="amarillo",
            punto_principal=mejor_amarillo,
            punto_secundario=None,
        )

    return ModuleRecommendation(modulo=modulo_nombre, nivel_principal="ninguno")