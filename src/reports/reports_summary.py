"""
reports_summary.py
------------------
Generador de resumenes ejecutivos para reportes de satisfaccion.

Funcionalidades:
- Calculo de insights (diferencias, impacto, criticidad)
- Clasificacion de categorias (positivas/negativas)
- Generacion de diagnostico, impacto y temas
- Recomendaciones accionables (condicionales)
- Historias de Usuario automaticas (condicionales)

Autor: Practica Profesional PROTECCION
"""

from dataclasses import dataclass
from typing import List, Optional, Dict
from src.reports.templates.summary_templates import (
    DIAGNOSIS_TEMPLATE,
    IMPACT_TEMPLATE,
    TOPICS_TEMPLATE,
    RECOMMENDATIONS_TEMPLATE,
    USER_STORY_TEMPLATE,
    POSITIVE_CATEGORIES,
    NEGATIVE_CATEGORIES,
    POSITIVE_KEYWORDS,
    NEGATIVE_KEYWORDS,
    MIN_COMMENTS_FOR_HU,
    MIN_NEGATIVE_PERCENTAGE,
    CRITICAL_SCORE_THRESHOLD,
    ACCEPTANCE_CRITERIA_MAP,
    get_dimension_label
)


# ═══════════════════════════════════════════════════════════════════════════════
# DATACLASSES
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class CategoryInfo:
    """Informacion de una categoria clasificada."""
    nombre: str
    peso: float
    comentarios: int
    es_positiva: bool
    criticidad: float
    calificacion_promedio: float = 0.0


@dataclass
class SummaryInsights:
    """Metricas calculadas para el resumen."""
    # Comparaciones
    diferencia_vs_total: float
    tendencia: str  # "por encima" | "por debajo" | "igual"
    
    # Impacto
    mejora_necesaria_1pct: float
    impacto_mejora_5pct: float
    
    # Categorias clasificadas
    categorias_positivas: List[CategoryInfo]
    categorias_negativas: List[CategoryInfo]
    categorias_neutras: List[CategoryInfo]
    
    # Criticidad
    tiene_problema_critico: bool
    categoria_mas_critica: Optional[CategoryInfo]
    criticidad_score: float
    
    # Contexto
    total_comentarios: int
    pct_positivos: float
    pct_negativos: float
    pct_neutros: float


@dataclass
class SummaryText:
    """Secciones de texto del resumen ejecutivo."""
    diagnostico: str
    impacto: str
    temas: str
    recomendaciones: Optional[str] = None
    historia_usuario: Optional[str] = None
    
    def has_recommendations(self) -> bool:
        """Verifica si tiene recomendaciones."""
        return self.recomendaciones is not None
    
    def has_user_story(self) -> bool:
        """Verifica si tiene historia de usuario."""
        return self.historia_usuario is not None
    
    @property
    def full_text(self) -> str:
        """Retorna todo el texto concatenado."""
        sections = [
            self.diagnostico,
            self.impacto,
            self.temas
        ]
        
        if self.recomendaciones:
            sections.append(self.recomendaciones)
        
        if self.historia_usuario:
            sections.append(self.historia_usuario)
        
        return "\n\n".join(sections)


# ═══════════════════════════════════════════════════════════════════════════════
# GENERADOR DE RESUMENES
# ═══════════════════════════════════════════════════════════════════════════════

class ReportsSummaryGenerator:
    """
    Genera resumenes ejecutivos automaticos para reportes de satisfaccion.
    
    Flujo:
    1. Calcula insights (diferencias, impacto, criticidad)
    2. Clasifica categorias (positivas/negativas/neutras)
    3. Construye secciones de texto usando plantillas
    4. Genera recomendaciones si hay problemas significativos
    5. Genera Historia de Usuario si hay problema critico
    
    Uso:
        generator = ReportsSummaryGenerator()
        summary = generator.generate_summary(
            metrics=report_metrics,
            categories=top_categories,
            filtro_tipo="modulo",
            filtro_valor="Adjuntar Incapacidades",
            total_global=19854
        )
        
        print(summary.full_text)
    """
    
    def __init__(self):
        pass
    
    
    def generate_summary(
        self,
        metrics,
        categories: List,
        filtro_tipo: str,
        filtro_valor: str,
        total_global: int
    ) -> SummaryText:
        """
        Genera el resumen ejecutivo completo.
        
        Args:
            metrics: ReportMetrics con las metricas principales
            categories: List[CategoryStats] con las categorias top
            filtro_tipo: "modulo", "segmentocliente", o "canal"
            filtro_valor: Valor especifico del filtro
            total_global: Total de encuestas en el dataset completo
            
        Returns:
            SummaryText con todas las secciones generadas
        """
        # 1. Calcular insights
        insights = self._calculate_insights(metrics, categories, total_global)
        
        # 2. Construir secciones obligatorias
        diagnostico = self._build_diagnosis(metrics, insights, filtro_tipo, filtro_valor)
        impacto = self._build_impact(metrics, insights, filtro_tipo, filtro_valor, total_global)
        temas = self._build_topics(insights)
        
        # 3. Construir recomendaciones (condicional)
        recomendaciones = None
        if self._should_generate_recommendations(insights):
            recomendaciones = self._build_recommendations(insights, filtro_tipo)
        
        # 4. Construir Historia de Usuario (condicional)
        historia_usuario = None
        if self._should_generate_user_story(insights):
            historia_usuario = self._build_user_story(
                insights, 
                filtro_tipo, 
                filtro_valor,
                metrics
            )
        
        return SummaryText(
            diagnostico=diagnostico,
            impacto=impacto,
            temas=temas,
            recomendaciones=recomendaciones,
            historia_usuario=historia_usuario
        )
    
    
    # ═══════════════════════════════════════════════════════════════════════════
    # CALCULO DE INSIGHTS
    # ═══════════════════════════════════════════════════════════════════════════
    
    def _calculate_insights(
        self,
        metrics,
        categories: List,
        total_global: int
    ) -> SummaryInsights:
        """Calcula todas las metricas e insights necesarios para el resumen."""
        
        # Diferencia vs promedio total
        diferencia = metrics.satisfaccion_promedio - metrics.satisfaccion_promedio_total
        
        if abs(diferencia) < 0.5:
            tendencia = "en linea con el promedio"
        elif diferencia > 0:
            tendencia = "por encima del promedio"
        else:
            tendencia = "por debajo del promedio"
        
        # Impacto
        peso_decimal = metrics.peso_satisfaccion_total / 100
        mejora_necesaria_1pct = (1 / peso_decimal) if peso_decimal > 0 else 0
        impacto_mejora_5pct = 5 * peso_decimal
        
        # Clasificar categorias
        categorias_positivas = []
        categorias_negativas = []
        categorias_neutras = []
        
        for cat in categories:
            es_positiva = self._classify_category_sentiment(cat.nombre)
            criticidad = self._calculate_criticality_score(
                cat.peso_segmento,
                cat.total_comentarios,
                metrics.encuestas_con_comentarios,
                es_positiva
            )
            
            cat_info = CategoryInfo(
                nombre=cat.nombre,
                peso=cat.peso_segmento,
                comentarios=cat.total_comentarios,
                es_positiva=es_positiva,
                criticidad=criticidad,
                calificacion_promedio=getattr(cat, 'calificacion_promedio', 0.0)
            )

            # Reclasificar neutras según calificacion promedio:
            # - cal <= 3.7 → negativa (problema aunque keywords no lo detecten)
            # - cal >  3.7 → positiva (valoración buena aunque keywords sean neutras)
            # Esto complementa el sistema de keywords con señal numérica real.
            cal = cat_info.calificacion_promedio
            if es_positiva is None and cal > 0:
                if cal <= 3.7:
                    cat_info.es_positiva = False
                    es_positiva = False
                else:
                    cat_info.es_positiva = True
                    es_positiva = True

            if es_positiva is True:
                categorias_positivas.append(cat_info)
            elif es_positiva is False:
                categorias_negativas.append(cat_info)
            else:
                categorias_neutras.append(cat_info)
        
        # Ordenar por peso
        categorias_positivas.sort(key=lambda x: x.peso, reverse=True)
        categorias_negativas.sort(key=lambda x: x.peso, reverse=True)
        categorias_neutras.sort(key=lambda x: x.peso, reverse=True)
        
        # Identificar problema critico
        categoria_mas_critica = None
        criticidad_maxima = 0
        
        if categorias_negativas:
            categoria_mas_critica = max(categorias_negativas, key=lambda x: x.criticidad)
            criticidad_maxima = categoria_mas_critica.criticidad
        
        tiene_problema_critico = criticidad_maxima >= CRITICAL_SCORE_THRESHOLD
        
        # Porcentajes
        total_comentarios = metrics.encuestas_con_comentarios
        pct_positivos = sum(c.comentarios for c in categorias_positivas) / total_comentarios * 100 if total_comentarios > 0 else 0
        pct_negativos = sum(c.comentarios for c in categorias_negativas) / total_comentarios * 100 if total_comentarios > 0 else 0
        pct_neutros = sum(c.comentarios for c in categorias_neutras) / total_comentarios * 100 if total_comentarios > 0 else 0
        
        return SummaryInsights(
            diferencia_vs_total=diferencia,
            tendencia=tendencia,
            mejora_necesaria_1pct=mejora_necesaria_1pct,
            impacto_mejora_5pct=impacto_mejora_5pct,
            categorias_positivas=categorias_positivas,
            categorias_negativas=categorias_negativas,
            categorias_neutras=categorias_neutras,
            tiene_problema_critico=tiene_problema_critico,
            categoria_mas_critica=categoria_mas_critica,
            criticidad_score=criticidad_maxima,
            total_comentarios=total_comentarios,
            pct_positivos=pct_positivos,
            pct_negativos=pct_negativos,
            pct_neutros=pct_neutros
        )
    
    
    def _classify_category_sentiment(self, category_name: str) -> Optional[bool]:
        """
        Clasifica una categoria como positiva, negativa o neutra.
        
        Returns:
            True = Positiva
            False = Negativa
            None = Neutra
        """
        category_lower = category_name.lower()
        
        # Verificar listas exactas primero
        if category_name in POSITIVE_CATEGORIES:
            return True
        
        if category_name in NEGATIVE_CATEGORIES:
            return False
        
        # Verificar keywords
        positive_score = sum(1 for kw in POSITIVE_KEYWORDS if kw in category_lower)
        negative_score = sum(1 for kw in NEGATIVE_KEYWORDS if kw in category_lower)
        
        if positive_score > negative_score:
            return True
        elif negative_score > positive_score:
            return False
        else:
            return None  # Neutra
    
    
    def _calculate_criticality_score(
        self,
        peso: float,
        comentarios: int,
        total_comentarios: int,
        es_positiva: Optional[bool]
    ) -> float:
        """
        Calcula un score de criticidad (0-100).
        
        Formula:
        - Frecuencia (peso) x Severidad
        - Severidad: negativas = 1.5x, neutras = 1.0x, positivas = 0.5x
        """
        # Score base = peso (ya esta en porcentaje)
        base_score = peso
        
        # Multiplicador de severidad
        if es_positiva is True:
            severity_multiplier = 0.5  # Positivas son menos "criticas"
        elif es_positiva is False:
            severity_multiplier = 1.5  # Negativas son mas criticas
        else:
            severity_multiplier = 1.0  # Neutras
        
        criticidad = base_score * severity_multiplier
        
        return min(criticidad, 100.0)  # Cap at 100
    
    
    # ═══════════════════════════════════════════════════════════════════════════
    # CONSTRUCCION DE SECCIONES
    # ═══════════════════════════════════════════════════════════════════════════
    
    def _build_diagnosis(
        self,
        metrics,
        insights: SummaryInsights,
        filtro_tipo: str,
        filtro_valor: str
    ) -> str:
        """Construye la seccion de diagnostico con HTML para el indicador de diferencia."""

        dimension_label = get_dimension_label(filtro_tipo)
        diferencia = insights.diferencia_vs_total

        # Indicador visual de diferencia: verde con ▲ si es mayor, rojo con ▼ si es menor
        if diferencia > 0:
            diff_html = (
                f"<span style='color:#16A34A;font-weight:bold;'>"
                f"▲ +{diferencia:.2f} ({insights.tendencia})"
                f"</span>"
            )
        elif diferencia < 0:
            diff_html = (
                f"<span style='color:#DC2626;font-weight:bold;'>"
                f"▼ {diferencia:.2f} ({insights.tendencia})"
                f"</span>"
            )
        else:
            diff_html = (
                f"<span style='color:#666;font-weight:bold;'>"
                f"{diferencia:.2f} ({insights.tendencia})"
                f"</span>"
            )

        return (
            f"<ul style='margin:0;padding-left:1.2rem;line-height:2;'>"
            f"<li><strong>Satisfacción Actual:</strong> {metrics.satisfaccion_promedio:.2f}/100</li>"
            f"<li><strong>Calificación Promedio:</strong> {metrics.calificacion_promedio:.2f} / 5</li>"
            f"<li><strong>Diferencia vs Promedio Total:</strong> {diff_html}</li>"
            f"<li><strong>Peso en Satisfacción Total:</strong> {metrics.peso_satisfaccion_total:.2f}%</li>"
            f"<li><strong>Total de Comentarios Analizados:</strong> {insights.total_comentarios}</li>"
            f"<li><strong>Distribución:</strong> {insights.pct_positivos:.1f}% positivos, "
            f"{insights.pct_negativos:.1f}% negativos, {insights.pct_neutros:.1f}% neutros</li>"
            f"</ul>"
        )
    
    
    def _build_impact(
        self,
        metrics,
        insights: SummaryInsights,
        filtro_tipo: str,
        filtro_valor: str,
        total_global: int
    ) -> str:
        """
        Construye la seccion de analisis de impacto con una mejora realista
        basada en el rango de satisfaccion actual y el peso del modulo sobre
        el total de encuestas.

        Techos base por rango:
          < 65%      -> techo 80%
          65% - 70%  -> techo 85%
          70% - 80%  -> techo 88%
          80% - 90%  -> techo 90%
          >= 90%     -> techo 92%

        Ajuste por peso: modulos con poco peso en el total reciben un techo
        ligeramente mas conservador dentro del mismo rango, ya que aunque
        la mejora absoluta sea menor, sigue siendo realista y alcanzable.
        """
        dimension_label = get_dimension_label(filtro_tipo)
        sat_actual = metrics.satisfaccion_promedio
        peso = metrics.peso_satisfaccion_total  # % del modulo sobre el total

        # ── Techo base por rango de satisfaccion ─────────────────────────────
        if sat_actual < 65.0:
            techo_base = 80.0
            techo_min  = 75.0
        elif sat_actual < 70.0:
            techo_base = 85.0
            techo_min  = 81.0
        elif sat_actual < 80.0:
            techo_base = 88.0
            techo_min  = 84.0
        elif sat_actual < 90.0:
            techo_base = 90.0
            techo_min  = 88.0
        else:
            techo_base = 92.0
            techo_min  = 91.0

        # ── Ajuste por peso (% del modulo sobre el total) ─────────────────────
        # Umbrales de peso para considerar "grande", "mediano" o "pequeño"
        PESO_GRANDE  = 15.0   # >= 15% del total de encuestas
        PESO_MEDIANO =  5.0   # entre 5% y 15%
        # < 5% = pequeño

        # Los modulos grandes con mucho volumen apuntan directamente al techo
        # del rango SUPERIOR al de su satisfaccion actual, ya que su impacto
        # en la satisfaccion total es tan significativo que la recomendacion
        # debe ser mas ambiciosa.
        if peso >= PESO_GRANDE:
            if sat_actual < 65.0:
                techo_base = 82.0; techo_min = 80.0
            elif sat_actual < 70.0:
                techo_base = 88.0; techo_min = 85.0
            elif sat_actual < 80.0:
                techo_base = 90.0; techo_min = 88.0
            elif sat_actual < 90.0:
                techo_base = 92.0; techo_min = 91.0
            else:
                techo_base = 93.0; techo_min = 92.0
            factor = 1.0
        elif peso >= PESO_MEDIANO:
            factor = 0.75
        else:
            factor = 0.40

        techo_ajustado = techo_min + factor * (techo_base - techo_min)
        techo_ajustado = round(min(techo_ajustado, techo_base), 1)
        # Si el techo ajustado queda por debajo de la satisfaccion actual
        # (puede ocurrir con modulos pequeños cerca del limite superior del rango),
        # usar la satisfaccion actual + 1% como objetivo minimo realista
        if techo_ajustado <= sat_actual:
            techo_ajustado = round(sat_actual + 1.0, 1)

        # Mejora necesaria para alcanzar el techo ajustado
        mejora_necesaria = max(round(techo_ajustado - sat_actual, 1), 0.0)

        # Impacto en satisfaccion total si se logra esa mejora
        peso_decimal = peso / 100.0
        impacto_total = round(mejora_necesaria * peso_decimal, 2)

        # ── Construir texto ───────────────────────────────────────────────────
        if mejora_necesaria <= 0:
            linea_mejora = (
                f"Este {dimension_label} ya supera el objetivo de referencia "
                f"({sat_actual:.1f}/100). Se recomienda mantener el nivel actual."
            )
        else:
            linea_mejora = (
                f"Una mejora de <b>{mejora_necesaria:.1f}</b> en este {dimension_label} "
                f"llevaría la satisfacción de <b>{sat_actual:.1f}/100</b> a "
                f"<b>{techo_ajustado:.1f}/100</b>, impactando "
                f"<b>+{impacto_total:.2f}</b> la satisfacción total."
            )

        linea_volumen = (
            f"Este {dimension_label} representa <b>{metrics.total_encuestas:,}</b> de "
            f"<b>{total_global:,}</b> encuestas totales (<b>{peso:.2f}%</b>)."
        )

        if mejora_necesaria > 0 and peso < PESO_MEDIANO:
            linea_oportunidad = (
                "Aunque su volumen es reducido, una mejora focalizada "
                "en los problemas más frecuentes puede elevar la experiencia "
                "de sus usuarios de forma significativa."
            )
        elif mejora_necesaria > 0:
            linea_oportunidad = (
                "Con su volumen de uso, pequeñas mejoras tienen impacto "
                "visible en la satisfacción total."
            )
        else:
            linea_oportunidad = (
                "Continuar monitoreando para sostener este nivel de satisfacción."
            )

        return (
            f"<ul style='margin:0;padding-left:1.2rem;line-height:2;'>"
            f"<li>{linea_mejora}</li>"
            f"<li>{linea_volumen}</li>"
            f"<li><b>Oportunidad:</b> {linea_oportunidad}</li>"
            f"</ul>"
        )
    
    
    def _build_topics(self, insights: SummaryInsights) -> str:
        """Construye la seccion de temas mas comentados con mensajes
        personalizados por cluster_padre, igual que en Simulacion."""

        # Plantillas de accion por cluster_padre (mismas que module_recommendations.py)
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

        DEFAULT_ACTION = (
            "Revisar en detalle los comentarios de esta categoría para identificar "
            "acciones concretas de mejora."
        )

        # Frases cortas descriptivas del problema por cluster_padre
        PROBLEM_DESCRIPTIONS = {
            "🔧 Problemas Técnicos": (
                "Los usuarios reportan fallas o comportamientos inesperados en el sistema."
            ),
            "🔐 Autenticación e Identidad": (
                "Los usuarios encuentran dificultades al validar su identidad para ingresar o completar el proceso."
            ),
            "📋 Proceso y Trámite": (
                "El proceso o trámite resulta confuso, con demasiados pasos o requisitos poco claros."
            ),
            "🏦 Cuenta Bancaria": (
                "Los usuarios tienen problemas al registrar o usar su cuenta bancaria en la plataforma."
            ),
            "🎧 Atención y Servicio": (
                "Los usuarios no reciben respuesta oportuna o sienten que sus casos no son atendidos."
            ),
            "ℹ️ Información y Claridad": (
                "La información presentada genera confusión o no responde las dudas del usuario."
            ),
            "📈 Financiero y Rendimientos": (
                "Los usuarios tienen dudas o inconformidades con los valores, saldos o rendimientos mostrados."
            ),
            "💸 Retenciones y Cobros": (
                "Los usuarios se sorprenden con descuentos o cobros que no esperaban o no comprenden."
            ),
        }

        DEFAULT_DESCRIPTION = (
            "Los usuarios expresan inconformidad con este aspecto del servicio."
        )

        sections = []

        # Aspectos positivos
        if insights.categorias_positivas:
            positivos_html = "<b>ASPECTOS POSITIVOS:</b><br/>"
            for i, cat in enumerate(insights.categorias_positivas[:3], 1):
                positivos_html += (
                    f"{i}. <b>{cat.nombre}</b> "
                    f"Peso: ({cat.peso:.2f}%, {cat.comentarios} comentarios)<br/>"
                    f"&nbsp;&nbsp;&nbsp;→ Los usuarios valoran este aspecto del servicio.<br/>"
                )
            sections.append(positivos_html.rstrip("<br/>"))

        # Aspectos a mejorar con mensajes personalizados
        if insights.categorias_negativas:
            negativos_html = "<b>ASPECTOS A MEJORAR:</b><br/>"
            for i, cat in enumerate(insights.categorias_negativas, 1):
                critico_flag = " <b>[CRÍTICO]</b>" if cat.criticidad >= CRITICAL_SCORE_THRESHOLD else ""
                descripcion = PROBLEM_DESCRIPTIONS.get(cat.nombre, None)
                if not descripcion:
                    # Buscar por cluster_padre si no matchea exacto por nombre
                    descripcion = PROBLEM_DESCRIPTIONS.get(
                        getattr(cat, 'cluster_padre', ''), DEFAULT_DESCRIPTION
                    )
                accion = ACTION_TEMPLATES.get(cat.nombre, None)
                if not accion:
                    accion = ACTION_TEMPLATES.get(
                        getattr(cat, 'cluster_padre', ''), DEFAULT_ACTION
                    )
                negativos_html += (
                    f"{i}. <b>{cat.nombre}</b> "
                    f"Peso: ({cat.peso:.2f}%, {cat.comentarios} comentarios){critico_flag}<br/>"
                    f"&nbsp;&nbsp;&nbsp;→ {descripcion}<br/>"
                    f"&nbsp;&nbsp;&nbsp;<i>Acción sugerida:</i> {accion}<br/>"
                )
            sections.append(negativos_html.rstrip("<br/>"))

        # Otros comentarios (solo si no hay negativos)
        if not insights.categorias_negativas and insights.categorias_neutras:
            neutros_html = "<b>OTROS COMENTARIOS:</b><br/>"
            for i, cat in enumerate(insights.categorias_neutras[:3], 1):
                neutros_html += (
                    f"{i}. <b>{cat.nombre}</b> "
                    f"Peso: ({cat.peso:.2f}%, {cat.comentarios} comentarios)<br/>"
                )
            sections.append(neutros_html.rstrip("<br/>"))

        contenido = "<br/><br/>".join(sections) if sections else "No hay comentarios suficientes para analizar."

        return contenido
    
    
    def _build_recommendations(
        self,
        insights: SummaryInsights,
        filtro_tipo: str
    ) -> str:
        """
        Construye la seccion de recomendaciones con prioridad basada en
        la calificacion promedio de cada categoria negativa:
          - Cal < 3.5  -> PRIORIDAD ALTA  (rojo)
          - Cal >= 3.5 -> PRIORIDAD MEDIA (amarillo, incluye cal > 4.0 negativas)
        Positivas -> MANTENER Y FORTALECER (verde)
        """
        dimension_label = get_dimension_label(filtro_tipo)

        CAL_ALTA   = 3.5   # por debajo -> prioridad alta
        COLOR_ALTO  = "#DC2626"   # rojo
        COLOR_MEDIO = "#D97706"   # amarillo/ambar
        COLOR_VERDE = "#16A34A"   # verde

        alta   = [c for c in insights.categorias_negativas if c.calificacion_promedio < CAL_ALTA]
        media  = [c for c in insights.categorias_negativas if c.calificacion_promedio >= CAL_ALTA]

        # Ordenar cada grupo por peso descendente
        alta.sort(key=lambda x: x.peso, reverse=True)
        media.sort(key=lambda x: x.peso, reverse=True)

        bloques = []

        if alta:
            html = (
                f"<b style='color:{COLOR_ALTO};'>PRIORIDAD ALTA:</b><br/>"
            )
            for cat in alta:
                html += (
                    f"→ <b>Resolver urgentemente:</b> {cat.nombre} "
                    f"(Peso: {cat.peso:.2f}%, {cat.comentarios} comentarios, "
                    f"cal. {cat.calificacion_promedio:.2f}/5)<br/>"
                    f"&nbsp;&nbsp;&nbsp;Está generando alta insatisfacción "
                    f"en el {dimension_label} y requiere atención inmediata.<br/>"
                )
            bloques.append(html.rstrip("<br/>"))

        if media:
            html = (
                f"<b style='color:{COLOR_MEDIO};'>PRIORIDAD MEDIA:</b><br/>"
            )
            for cat in media:
                html += (
                    f"→ <b>Atender:</b> {cat.nombre} "
                    f"(Peso:{cat.peso:.2f}%, {cat.comentarios} comentarios, "
                    f"cal. {cat.calificacion_promedio:.2f}/5)<br/>"
                )
            bloques.append(html.rstrip("<br/>"))

        if insights.categorias_positivas:
            html = (
                f"<b style='color:{COLOR_VERDE};'>MANTENER Y FORTALECER:</b><br/>"
            )
            for cat in insights.categorias_positivas[:2]:
                html += (
                    f"→ {cat.nombre} (Peso: {cat.peso:.2f}%, {cat.comentarios} comentarios)<br/>"
                    f"&nbsp;&nbsp;&nbsp;Es un diferenciador clave del servicio. "
                    f"Sostener la experiencia positiva en este aspecto.<br/>"
                )
            bloques.append(html.rstrip("<br/>"))

        if not bloques:
            bloques.append(
                "Continuar monitoreando la satisfacción de este "
                f"{dimension_label} para identificar oportunidades de mejora."
            )

        return "<br/><br/>".join(bloques)
    
    
    def _build_user_story(
        self,
        insights: SummaryInsights,
        filtro_tipo: str,
        filtro_valor: str,
        metrics
    ) -> str:
        """
        Construye una Historia de Usuario automatica basada en la categoria
        mas grave entre las clasificadas como negativas (keywords) Y con
        calificacion promedio <= 3.7 — la de mayor peso entre las que cumplen
        ambas condiciones.
        """
        CAL_UMBRAL = 3.7

        # Seleccionar la categoria "mala" de mayor peso
        candidatas = [
            c for c in insights.categorias_negativas
            if c.es_positiva is False and c.calificacion_promedio <= CAL_UMBRAL
        ]
        if not candidatas:
            # Fallback: tomar la negativa de mayor criticidad si no hay candidatas
            if not insights.categorias_negativas:
                return ""
            cat = max(insights.categorias_negativas, key=lambda x: x.criticidad)
        else:
            cat = max(candidatas, key=lambda x: x.peso)

        dimension_label = get_dimension_label(filtro_tipo)

        # Determinar tipo de problema para criterios de aceptacion
        cat_lower = cat.nombre.lower()

        if any(kw in cat_lower for kw in ["demora", "lento", "tardanza", "espera"]):
            problema_tipo = "demoras"
            necesidad = "recibir notificaciones automaticas del estado de mi solicitud"
            beneficio = "reducir la incertidumbre y evitar consultas innecesarias"
        elif any(kw in cat_lower for kw in ["error", "falla", "problema tecnico"]):
            problema_tipo = "errores"
            necesidad = "recibir mensajes de error claros y soluciones sugeridas"
            beneficio = "resolver problemas rapidamente sin contactar soporte"
        elif any(kw in cat_lower for kw in ["confuso", "complejo", "dificil", "no entiendo"]):
            problema_tipo = "confusion"
            necesidad = "tener instrucciones claras y ejemplos en cada paso del proceso"
            beneficio = "completar el proceso sin errores ni frustraciones"
        elif any(kw in cat_lower for kw in ["cuenta", "bancaria", "banco", "pse"]):
            problema_tipo = "documentos"
            necesidad = "registrar y usar mis datos bancarios sin inconvenientes"
            beneficio = "completar mis transacciones financieras de forma segura y rapida"
        elif any(kw in cat_lower for kw in ["atencion", "servicio", "contacto", "asesora"]):
            problema_tipo = "acceso"
            necesidad = "recibir atencion oportuna cuando tengo dudas o problemas"
            beneficio = "sentir que mis casos son atendidos y resueltos a tiempo"
        else:
            problema_tipo = "default"
            necesidad = f"resolver el problema de: {cat.nombre.lower()}"
            beneficio = "mejorar mi experiencia en el uso del servicio"

        # Obtener criterios de aceptacion
        criterios = ACCEPTANCE_CRITERIA_MAP.get(problema_tipo, ACCEPTANCE_CRITERIA_MAP["default"])
        criterios_text = "\n".join(criterios)

        # Calcular impacto esperado
        reduccion_pct = cat.peso
        mejora_modulo = min(cat.peso * 0.7, 5.0)
        mejora_total = mejora_modulo * (metrics.peso_satisfaccion_total / 100)

        impacto_text = f"- Reduccion estimada del {reduccion_pct:.1f}/100 de comentarios sobre \"{cat.nombre}\"\n"
        impacto_text += f"- Mejora estimada de +{mejora_modulo:.1f}/100 en satisfaccion del {dimension_label}\n"
        impacto_text += f"- Impacto en satisfaccion total: +{mejora_total:.2f}/100"

        # Rol del usuario
        if filtro_tipo == "modulo":
            usuario_tipo = f"afiliado que usa el {dimension_label} de {filtro_valor}"
        elif filtro_tipo == "segmentocliente":
            usuario_tipo = f"afiliado del segmento {filtro_valor}"
        else:
            usuario_tipo = f"afiliado que accede por {filtro_valor}"

        return USER_STORY_TEMPLATE.format(
            usuario_tipo=usuario_tipo,
            necesidad=necesidad,
            beneficio=beneficio,
            criterios=criterios_text,
            impacto_esperado=impacto_text
        )
    
    
    # ═══════════════════════════════════════════════════════════════════════════
    # LOGICA DE DECISION
    # ═══════════════════════════════════════════════════════════════════════════
    
    def _should_generate_recommendations(self, insights: SummaryInsights) -> bool:
        """Genera recomendaciones siempre que haya al menos una categoria clasificada."""
        return (
            len(insights.categorias_positivas) > 0 or
            len(insights.categorias_negativas) > 0 or
            len(insights.categorias_neutras) > 0
        )


    def _should_generate_user_story(self, insights: SummaryInsights) -> bool:
        """
        Genera Historia de Usuario si existe al menos una categoria que cumpla
        ambas condiciones a la vez:
          1. Clasificada como negativa por el sistema de keywords (es_positiva == False)
          2. Calificacion promedio <= 3.7 sobre 5

        Asi se evita que una categoria con nombre negativo pero buena calificacion
        (categorias mal asignadas) dispare una HU innecesaria.
        """
        if not insights.categorias_negativas:
            return False

        CAL_UMBRAL = 3.7

        for cat in insights.categorias_negativas:
            cal = getattr(cat, 'calificacion_promedio', None)
            if cal is None:
                continue
            if cat.es_positiva is False and cal <= CAL_UMBRAL:
                return True

        return False


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCION DE ACCESO RAPIDO
# ═══════════════════════════════════════════════════════════════════════════════

def generate_summary(
    metrics,
    categories: List,
    filtro_tipo: str,
    filtro_valor: str,
    total_global: int
) -> SummaryText:
    """
    Funcion rapida para generar un resumen ejecutivo.
    
    Args:
        metrics: ReportMetrics con las metricas principales
        categories: List[CategoryStats] con las categorias top
        filtro_tipo: "modulo", "segmentocliente", o "canal"
        filtro_valor: Valor especifico del filtro
        total_global: Total de encuestas en el dataset completo
        
    Returns:
        SummaryText con todas las secciones generadas
    """
    generator = ReportsSummaryGenerator()
    return generator.generate_summary(
        metrics=metrics,
        categories=categories,
        filtro_tipo=filtro_tipo,
        filtro_valor=filtro_valor,
        total_global=total_global
    )