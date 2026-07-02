import logging
from io import BytesIO
from datetime import date, datetime
from dataclasses import dataclass, field
from typing import Optional
 
import numpy as np
import pandas as pd
 
logger = logging.getLogger("report_generator")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
 
# ─── Paleta corporativa ───────────────────────────────────────────────────────
COLOR_PRIMARY   = (0,   48,  87)   # #003057
COLOR_SECONDARY = (0,  102, 179)   # #0066B3
COLOR_ACCENT    = (0,  163, 224)   # #00A3E0
COLOR_SUCCESS   = (27, 122,  54)   # #1B7A36
COLOR_WARNING   = (224, 138,  0)   # #E08A00
COLOR_DANGER    = (192,  57,  43)  # #C0392B
COLOR_NEUTRAL   = (107, 122, 141)  # #6B7A8D
COLOR_LIGHT     = (244, 246, 251)  # #F4F6FB
COLOR_WHITE     = (255, 255, 255)
 
 
# ═══════════════════════════════════════════════════════════════════════════════
# Estructuras de datos del reporte
# ═══════════════════════════════════════════════════════════════════════════════
@dataclass
class Alert:
    nivel: str        # 'alto' | 'medio' | 'info'
    categoria: str    # 'satisfaccion' | 'transaccion' | 'canal' | 'cluster'
    mensaje: str
    dato: str = ""    # Dato numérico de respaldo
 
 
@dataclass
class UserStory:
    """Historia de Usuario derivada automáticamente de los clusters."""
    hu_id: str
    cluster_id: int
    titulo: str
    como: str         # Como [rol]
    quiero: str       # Quiero [acción]
    para: str         # Para [beneficio]
    prioridad: str    # 'Alta' | 'Media' | 'Baja'
    criterios: list = field(default_factory=list)
 
 
@dataclass
class Recommendation:
    transaccion: str
    problema: str
    accion: str
    impacto_estimado: str
    prioridad: str
 
 
@dataclass
class ReportData:
    """
    Contenedor con todos los datos estructurados del reporte.
    Se construye una sola vez y se reutiliza para PDF, Excel y dashboard.
    """
    # Metadatos
    fecha_generacion: str = ""
    periodo: str = ""
    filtros_aplicados: dict = field(default_factory=dict)
 
    # KPIs
    total_comentarios: int = 0
    cal_promedio: float = 0.0
    pct_positivos: float = 0.0
    pct_negativos: float = 0.0
    pct_neutros: float = 0.0
    n_clusters: int = 0
    silhouette: float = 0.0
 
    # Tablas
    cluster_summary: Optional[pd.DataFrame] = None
    canal_summary: Optional[pd.DataFrame] = None
    segmento_summary: Optional[pd.DataFrame] = None
    transaccion_summary: Optional[pd.DataFrame] = None
    satisfaccion_dist: Optional[pd.DataFrame] = None
 
    # Análisis
    alertas: list = field(default_factory=list)
    conclusiones: list = field(default_factory=list)
    recomendaciones: list = field(default_factory=list)
    historias_usuario: list = field(default_factory=list)
 
    # Keywords por cluster
    keywords: dict = field(default_factory=dict)
 
 
# ═══════════════════════════════════════════════════════════════════════════════
# Generador principal
# ═══════════════════════════════════════════════════════════════════════════════
class ReportGenerator:
    """
    Genera reportes completos del análisis de encuestas de PROTECCIÓN.
 
    Uso básico desde dashboard.py:
        from src.reporting.report_generator import ReportGenerator
 
        generator = ReportGenerator()
        report = generator.build(df=cluster_result.df, cluster_result=cr)
 
        pdf_bytes   = generator.to_pdf(report)
        excel_bytes = generator.to_excel(report)
 
    Uso con filtros aplicados:
        report = generator.build(
            df=df_filtrado,
            cluster_result=cr,
            filtros={"canal": "APP", "segmento": "RENTAS MASIVAS"}
        )
    """
 
    def __init__(self):
        pass
 
    # ── Construcción del reporte ───────────────────────────────────────────────
    def build(
        self,
        df: pd.DataFrame,
        cluster_result=None,
        filtros: dict = None,
    ) -> ReportData:
        """
        Construye el ReportData con todos los análisis.
 
        Args:
            df             : DataFrame procesado de csv_loader + clustering
            cluster_result : ClusterResult de clustering.py (opcional)
            filtros        : Dict con los filtros activos del dashboard
 
        Returns:
            ReportData listo para pasar a to_pdf() o to_excel()
        """
        report = ReportData()
 
        if df is None or len(df) == 0:
            logger.warning("DataFrame vacío, reporte no generado.")
            return report
 
        logger.info(f"Construyendo reporte con {len(df):,} comentarios...")
 
        # Metadatos
        report.fecha_generacion = datetime.now().strftime("%d/%m/%Y %H:%M")
        report.filtros_aplicados = filtros or {}
        report.periodo = self._detect_period(df)
 
        # KPIs
        report.total_comentarios = len(df)
        if "respuesta_num" in df.columns:
            report.cal_promedio  = float(df["respuesta_num"].mean())
            report.pct_positivos = float((df["respuesta_num"] >= 4).sum() / len(df) * 100)
            report.pct_negativos = float((df["respuesta_num"] <= 2).sum() / len(df) * 100)
            report.pct_neutros   = float((df["respuesta_num"] == 3).sum() / len(df) * 100)
 
        if cluster_result:
            report.n_clusters      = cluster_result.n_clusters
            report.silhouette      = cluster_result.silhouette
            report.cluster_summary = cluster_result.cluster_summary
            report.keywords        = cluster_result.keywords or {}
 
        # Tablas comparativas
        report.canal_summary       = self._build_canal_summary(df)
        report.segmento_summary    = self._build_segmento_summary(df)
        report.transaccion_summary = self._build_transaccion_summary(df)
        report.satisfaccion_dist   = self._build_satisfaccion_dist(df)
 
        # Análisis cualitativos
        report.alertas             = self._generate_alerts(df, report)
        report.conclusiones        = self._generate_conclusions(df, report)
        report.recomendaciones     = self._generate_recommendations(df, report)
        report.historias_usuario   = self._generate_user_stories(df, report)
 
        logger.info(
            f"Reporte construido: {len(report.alertas)} alertas, "
            f"{len(report.conclusiones)} conclusiones, "
            f"{len(report.historias_usuario)} HUs"
        )
        return report
 
    # ── Tablas de análisis ────────────────────────────────────────────────────
    def _detect_period(self, df: pd.DataFrame) -> str:
        if "fecha" not in df.columns:
            return "Período no disponible"
        try:
            fechas = pd.to_datetime(df["fecha"], errors="coerce").dropna()
            if len(fechas) == 0:
                return "Período no disponible"
            return f"{fechas.min().strftime('%d/%m/%Y')} — {fechas.max().strftime('%d/%m/%Y')}"
        except Exception:
            return "Período no disponible"
 
    def _build_canal_summary(self, df: pd.DataFrame) -> Optional[pd.DataFrame]:
        """Comparativo de satisfacción por canal (APP vs PORTAL)."""
        if "canal" not in df.columns or "respuesta_num" not in df.columns:
            return None
        summary = df.groupby("canal").agg(
            total=("comentario", "count"),
            cal_promedio=("respuesta_num", "mean"),
            positivos=("respuesta_num", lambda x: (x >= 4).sum()),
            negativos=("respuesta_num", lambda x: (x <= 2).sum()),
            neutros=("respuesta_num", lambda x: (x == 3).sum()),
        ).reset_index()
        summary["pct_positivos"] = (summary["positivos"] / summary["total"] * 100).round(1)
        summary["pct_negativos"] = (summary["negativos"] / summary["total"] * 100).round(1)
        summary["cal_promedio"]  = summary["cal_promedio"].round(3)
        return summary.sort_values("total", ascending=False)
 
    def _build_segmento_summary(self, df: pd.DataFrame) -> Optional[pd.DataFrame]:
        """Comparativo por segmento de cliente."""
        if "segmentocliente" not in df.columns or "respuesta_num" not in df.columns:
            return None
        df_s = df.copy()
        df_s["segmentocliente"] = df_s["segmentocliente"].str.strip()
        summary = df_s.groupby("segmentocliente").agg(
            total=("comentario", "count"),
            cal_promedio=("respuesta_num", "mean"),
            positivos=("respuesta_num", lambda x: (x >= 4).sum()),
            negativos=("respuesta_num", lambda x: (x <= 2).sum()),
        ).reset_index()
        summary["pct_positivos"] = (summary["positivos"] / summary["total"] * 100).round(1)
        summary["pct_negativos"] = (summary["negativos"] / summary["total"] * 100).round(1)
        summary["cal_promedio"]  = summary["cal_promedio"].round(3)
        return summary.sort_values("cal_promedio", ascending=True)
 
    def _build_transaccion_summary(self, df: pd.DataFrame) -> Optional[pd.DataFrame]:
        """Resumen detallado por transacción/módulo."""
        if "modulo" not in df.columns or "respuesta_num" not in df.columns:
            return None
        summary = df.groupby("modulo").agg(
            total=("comentario", "count"),
            cal_promedio=("respuesta_num", "mean"),
            negativos=("respuesta_num", lambda x: (x <= 2).sum()),
            positivos=("respuesta_num", lambda x: (x >= 4).sum()),
        ).reset_index()
        summary["pct_negativos"] = (summary["negativos"] / summary["total"] * 100).round(1)
        summary["pct_positivos"] = (summary["positivos"] / summary["total"] * 100).round(1)
        summary["cal_promedio"]  = summary["cal_promedio"].round(3)
        summary["prioridad"] = summary["pct_negativos"].apply(
            lambda x: "🔴 Alta" if x > 40 else ("🟡 Media" if x > 20 else "🟢 Baja")
        )
        return summary.sort_values("pct_negativos", ascending=False)
 
    def _build_satisfaccion_dist(self, df: pd.DataFrame) -> Optional[pd.DataFrame]:
        if "satisfaccion" not in df.columns:
            return None
        dist = df["satisfaccion"].value_counts().reset_index()
        dist.columns = ["satisfaccion", "total"]
        dist["pct"] = (dist["total"] / dist["total"].sum() * 100).round(1)
        order = ["Muy insatisfecho", "Insatisfecho", "Neutro", "Satisfecho", "Muy satisfecho"]
        dist["satisfaccion"] = pd.Categorical(dist["satisfaccion"], categories=order, ordered=True)
        return dist.sort_values("satisfaccion")
 
    # ── Alertas ───────────────────────────────────────────────────────────────
    def _generate_alerts(self, df: pd.DataFrame, report: ReportData) -> list:
        alerts = []
        total = report.total_comentarios
 
        # Alerta satisfacción global
        if report.pct_negativos > 40:
            alerts.append(Alert(
                nivel="alto", categoria="satisfaccion",
                mensaje=f"El {report.pct_negativos:.1f}% de los comentarios son negativos (1-2). Nivel crítico.",
                dato=f"{int(total * report.pct_negativos / 100):,} comentarios",
            ))
        elif report.pct_negativos > 20:
            alerts.append(Alert(
                nivel="medio", categoria="satisfaccion",
                mensaje=f"El {report.pct_negativos:.1f}% de los comentarios son negativos. Requiere atención.",
                dato=f"{int(total * report.pct_negativos / 100):,} comentarios",
            ))
 
        # Alerta calificación promedio
        if report.cal_promedio < 3.0:
            alerts.append(Alert(
                nivel="alto", categoria="satisfaccion",
                mensaje=f"Calificación promedio crítica: {report.cal_promedio:.2f}/5.0.",
                dato=f"Objetivo mínimo: 3.5",
            ))
        elif report.cal_promedio < 3.8:
            alerts.append(Alert(
                nivel="medio", categoria="satisfaccion",
                mensaje=f"Calificación promedio por debajo del objetivo: {report.cal_promedio:.2f}/5.0.",
                dato=f"Objetivo: ≥ 3.8",
            ))
 
        # Alertas por transacción
        if report.transaccion_summary is not None:
            criticas = report.transaccion_summary[
                report.transaccion_summary["pct_negativos"] > 50
            ]
            for _, row in criticas.iterrows():
                alerts.append(Alert(
                    nivel="alto", categoria="transaccion",
                    mensaje=f"'{row['modulo']}' tiene {row['pct_negativos']:.0f}% de comentarios negativos.",
                    dato=f"{int(row['negativos']):,} de {int(row['total']):,} comentarios",
                ))
 
        # Alertas por canal
        if report.canal_summary is not None:
            for _, row in report.canal_summary.iterrows():
                if row["pct_negativos"] > 35:
                    alerts.append(Alert(
                        nivel="medio", categoria="canal",
                        mensaje=f"Canal {row['canal']}: {row['pct_negativos']:.1f}% de negativos.",
                        dato=f"Calificación promedio: {row['cal_promedio']:.2f}",
                    ))
 
        # Alerta calidad clustering
        if report.silhouette > 0 and report.silhouette < 0.15:
            alerts.append(Alert(
                nivel="info", categoria="cluster",
                mensaje=f"Silhouette Score bajo ({report.silhouette:.3f}). Los clusters podrían mejorarse ajustando el número de grupos o el método.",
                dato="Considera probar con k diferente",
            ))
 
        return alerts
 
    # ── Conclusiones ──────────────────────────────────────────────────────────
    def _generate_conclusions(self, df: pd.DataFrame, report: ReportData) -> list:
        conclusions = []
        total = report.total_comentarios
 
        # Conclusión general
        conclusions.append(
            f"Durante el período {report.periodo} se analizaron {total:,} comentarios de afiliados, "
            f"con una calificación promedio de {report.cal_promedio:.2f}/5.0. El {report.pct_positivos:.1f}% "
            f"de las interacciones fueron positivas y el {report.pct_negativos:.1f}% negativas."
        )
 
        # Conclusión por canal
        if report.canal_summary is not None and len(report.canal_summary) > 0:
            mejor = report.canal_summary.loc[report.canal_summary["cal_promedio"].idxmax()]
            peor  = report.canal_summary.loc[report.canal_summary["cal_promedio"].idxmin()]
            if mejor["canal"] != peor["canal"]:
                conclusions.append(
                    f"Por canal, {mejor['canal']} lidera con una calificación promedio de "
                    f"{mejor['cal_promedio']:.2f}, mientras que {peor['canal']} presenta la mayor "
                    f"oportunidad de mejora con {peor['cal_promedio']:.2f} y un {peor['pct_negativos']:.1f}% "
                    f"de comentarios negativos."
                )
 
        # Conclusión por segmento
        if report.segmento_summary is not None and len(report.segmento_summary) > 0:
            seg_worst = report.segmento_summary.iloc[0]
            seg_best  = report.segmento_summary.iloc[-1]
            conclusions.append(
                f"A nivel de segmento, '{seg_worst['segmentocliente'].strip()}' registra la menor "
                f"satisfacción ({seg_worst['cal_promedio']:.2f}/5.0), mientras que "
                f"'{seg_best['segmentocliente'].strip()}' muestra la mejor experiencia "
                f"({seg_best['cal_promedio']:.2f}/5.0)."
            )
 
        # Conclusión por transacción
        if report.transaccion_summary is not None and len(report.transaccion_summary) > 0:
            top = report.transaccion_summary.iloc[0]
            conclusions.append(
                f"La transacción '{top['modulo']}' concentra el mayor porcentaje de "
                f"insatisfacción ({top['pct_negativos']:.1f}%), con {int(top['negativos']):,} "
                f"comentarios negativos de un total de {int(top['total']):,} registros en esa categoría."
            )
 
        # Conclusión clustering
        if report.n_clusters > 0:
            conclusions.append(
                f"El análisis de clustering identificó {report.n_clusters} grupos temáticos "
                f"diferenciados (Silhouette Score: {report.silhouette:.3f}), lo que permite "
                f"categorizar los inconvenientes y asignarlos a los equipos responsables "
                f"de forma estructurada."
            )
 
        # Conclusión preventiva
        if report.pct_negativos > 15:
            n_neg = int(total * report.pct_negativos / 100)
            conclusions.append(
                f"Se recomienda priorizar la revisión de los {n_neg:,} comentarios negativos "
                f"identificados, en especial aquellos asociados a transacciones con calificación "
                f"promedio inferior a 3.0, para implementar acciones correctivas antes del "
                f"siguiente período de medición."
            )
 
        return conclusions
 
    # ── Recomendaciones ───────────────────────────────────────────────────────
    def _generate_recommendations(self, df: pd.DataFrame, report: ReportData) -> list:
        recs = []
        if report.transaccion_summary is None:
            return recs
 
        for _, row in report.transaccion_summary.head(5).iterrows():
            pct_neg = row["pct_negativos"]
            cal     = row["cal_promedio"]
            trans   = row["modulo"]
 
            if pct_neg > 50:
                prioridad = "Alta"
                accion = (
                    f"Revisar urgentemente el flujo de '{trans}'. Realizar pruebas de usabilidad, "
                    f"identificar puntos de fricción técnicos y establecer un plan de mejora "
                    f"con métricas de seguimiento semanal."
                )
                impacto = f"Reducir negativos del {pct_neg:.0f}% al <20% en 60 días"
            elif pct_neg > 25:
                prioridad = "Media"
                accion = (
                    f"Analizar los comentarios negativos de '{trans}' para identificar patrones "
                    f"recurrentes. Proponer mejoras de UX y comunicación al equipo de producto."
                )
                impacto = f"Mejorar calificación promedio de {cal:.2f} a ≥3.8"
            else:
                prioridad = "Baja"
                accion = (
                    f"Mantener monitoreo periódico de '{trans}'. Documentar buenas prácticas "
                    f"para replicar en otras transacciones."
                )
                impacto = "Sostener nivel de satisfacción actual"
 
            recs.append(Recommendation(
                transaccion=trans,
                problema=f"Calificación {cal:.2f}/5.0 con {pct_neg:.1f}% negativos",
                accion=accion,
                impacto_estimado=impacto,
                prioridad=prioridad,
            ))
 
        return recs
 
    # ── Historias de Usuario ──────────────────────────────────────────────────
    def _generate_user_stories(self, df: pd.DataFrame, report: ReportData) -> list:
        """
        Genera Historias de Usuario (HU) automáticamente basadas en los
        clusters con mayor concentración de comentarios negativos.
        """
        hus = []
        if report.cluster_summary is None or len(report.cluster_summary) == 0:
            return hus
 
        # Solo clusters con porcentaje de negativos significativo
        cs = report.cluster_summary.copy()
        if "pct_negativos" not in cs.columns:
            return hus
 
        cs_neg = cs[cs["pct_negativos"] > 15].sort_values("pct_negativos", ascending=False)
 
        for i, (_, row) in enumerate(cs_neg.head(5).iterrows()):
            cluster_id = int(row.get("cluster", i))
            label      = str(row.get("cluster_label", f"Cluster {cluster_id}"))
            pct_neg    = float(row.get("pct_negativos", 0))
            cal        = float(row.get("calificacion_promedio", 0))
            total_c    = int(row.get("total_comentarios", 0))
 
            # Keywords del cluster como contexto
            kws = report.keywords.get(cluster_id, [])
            kw_str = ", ".join(kws[:3]) if kws else "el proceso"
 
            # Determinar prioridad
            prioridad = "Alta" if pct_neg > 40 else ("Media" if pct_neg > 25 else "Baja")
 
            hu = UserStory(
                hu_id=f"HU-{str(i + 1).zfill(3)}",
                cluster_id=cluster_id,
                titulo=f"Mejora de experiencia en {label[:40]}",
                como="afiliado de PROTECCIÓN",
                quiero=f"que el proceso de {kw_str} sea más claro, rápido y sin errores",
                para=(
                    f"completar mis trámites sin inconvenientes y tener una experiencia "
                    f"satisfactoria con el canal digital"
                ),
                prioridad=prioridad,
                criterios=[
                    f"La calificación promedio del cluster debe mejorar de {cal:.2f} a ≥ 4.0",
                    f"El porcentaje de comentarios negativos debe bajar del {pct_neg:.1f}% al <15%",
                    f"El equipo responsable debe revisar los {total_c:,} comentarios del cluster",
                    "Se debe implementar una mejora medible antes del próximo período",
                ],
            )
            hus.append(hu)
 
        return hus
 
    # ═══════════════════════════════════════════════════════════════════════════
    # Exportación a PDF
    # ═══════════════════════════════════════════════════════════════════════════
    def to_pdf(self, report: ReportData) -> bytes:
        """
        Genera el reporte en formato PDF con reportlab.
 
        Returns:
            bytes del PDF listo para st.download_button()
        """
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import cm
            from reportlab.lib import colors
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, Table,
                TableStyle, PageBreak, HRFlowable,
            )
            from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
 
        except ImportError:
            logger.error("reportlab no está instalado. Ejecuta: pip install reportlab")
            return b""
 
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=2 * cm,
            leftMargin=2 * cm,
            topMargin=2.5 * cm,
            bottomMargin=2 * cm,
            title="Reporte Análisis de Encuestas — PROTECCIÓN",
            author="Canal Digital PROTECCIÓN",
        )
 
        # Colores reportlab
        rl_primary   = colors.Color(*[c / 255 for c in COLOR_PRIMARY])
        rl_secondary = colors.Color(*[c / 255 for c in COLOR_SECONDARY])
        rl_success   = colors.Color(*[c / 255 for c in COLOR_SUCCESS])
        rl_warning   = colors.Color(*[c / 255 for c in COLOR_WARNING])
        rl_danger    = colors.Color(*[c / 255 for c in COLOR_DANGER])
        rl_light     = colors.Color(*[c / 255 for c in COLOR_LIGHT])
        rl_neutral   = colors.Color(*[c / 255 for c in COLOR_NEUTRAL])
 
        # Estilos
        styles = getSampleStyleSheet()
        style_title = ParagraphStyle(
            "CustomTitle",
            parent=styles["Title"],
            fontSize=22,
            textColor=rl_primary,
            spaceAfter=6,
            fontName="Helvetica-Bold",
        )
        style_h1 = ParagraphStyle(
            "H1", parent=styles["Heading1"],
            fontSize=14, textColor=rl_primary,
            fontName="Helvetica-Bold", spaceAfter=6, spaceBefore=14,
        )
        style_h2 = ParagraphStyle(
            "H2", parent=styles["Heading2"],
            fontSize=11, textColor=rl_secondary,
            fontName="Helvetica-Bold", spaceAfter=4, spaceBefore=10,
        )
        style_body = ParagraphStyle(
            "Body", parent=styles["Normal"],
            fontSize=9, leading=14,
            textColor=colors.HexColor("#333333"),
            spaceAfter=5, alignment=TA_JUSTIFY,
        )
        style_caption = ParagraphStyle(
            "Caption", parent=styles["Normal"],
            fontSize=8, textColor=rl_neutral, italic=True,
        )
        style_bullet = ParagraphStyle(
            "Bullet", parent=style_body,
            leftIndent=16, bulletIndent=6,
        )
        style_center = ParagraphStyle(
            "Center", parent=style_body, alignment=TA_CENTER,
        )
 
        story = []
 
        # ── Portada ───────────────────────────────────────────────────────────
        story.append(Spacer(1, 1.5 * cm))
        story.append(Paragraph("🛡️ PROTECCIÓN", style_center))
        story.append(Spacer(1, 0.3 * cm))
        story.append(Paragraph(
            "Reporte de Análisis de Encuestas de Satisfacción",
            style_title,
        ))
        story.append(HRFlowable(width="100%", thickness=2, color=rl_secondary))
        story.append(Spacer(1, 0.3 * cm))
        story.append(Paragraph(f"Período: {report.periodo}", style_body))
        story.append(Paragraph(f"Generado el: {report.fecha_generacion}", style_body))
        story.append(Paragraph("Canal Digital — Equipo de Canales Digitales", style_caption))
 
        if report.filtros_aplicados:
            filtros_str = " | ".join(f"{k}: {v}" for k, v in report.filtros_aplicados.items())
            story.append(Paragraph(f"Filtros activos: {filtros_str}", style_caption))
 
        story.append(Spacer(1, 0.8 * cm))
 
        # ── 1. KPIs ───────────────────────────────────────────────────────────
        story.append(Paragraph("1. Resumen Ejecutivo", style_h1))
        story.append(HRFlowable(width="100%", thickness=1, color=rl_light))
 
        kpi_data = [
            ["Métrica", "Valor", "Referencia"],
            ["Total comentarios analizados", f"{report.total_comentarios:,}", "—"],
            ["Calificación promedio", f"{report.cal_promedio:.3f} / 5.0",
             "Objetivo: ≥ 3.8"],
            ["Comentarios positivos (4-5)", f"{report.pct_positivos:.1f}%",
             "Objetivo: ≥ 70%"],
            ["Comentarios negativos (1-2)", f"{report.pct_negativos:.1f}%",
             "Objetivo: ≤ 15%"],
            ["Comentarios neutros (3)", f"{report.pct_neutros:.1f}%", "—"],
            ["Clusters identificados", str(report.n_clusters), "—"],
            ["Silhouette Score", f"{report.silhouette:.4f}" if report.silhouette else "—",
             "> 0.35 bueno"],
        ]
        t = Table(kpi_data, colWidths=[7 * cm, 4 * cm, 5 * cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, 0),  rl_primary),
            ("TEXTCOLOR",    (0, 0), (-1, 0),  colors.white),
            ("FONTNAME",     (0, 0), (-1, 0),  "Helvetica-Bold"),
            ("FONTSIZE",     (0, 0), (-1, 0),  9),
            ("ALIGN",        (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
            ("FONTSIZE",     (0, 1), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, rl_light]),
            ("GRID",         (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
            ("TOPPADDING",   (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 5),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.5 * cm))
 
        # ── 2. Alertas ────────────────────────────────────────────────────────
        if report.alertas:
            story.append(Paragraph("2. Alertas Detectadas", style_h1))
            story.append(HRFlowable(width="100%", thickness=1, color=rl_light))
 
            for alert in report.alertas:
                icon  = "🔴" if alert.nivel == "alto" else ("🟡" if alert.nivel == "medio" else "ℹ️")
                color = rl_danger if alert.nivel == "alto" else (rl_warning if alert.nivel == "medio" else rl_neutral)
                story.append(Paragraph(
                    f"<b>{icon} [{alert.categoria.upper()}]</b> {alert.mensaje} <i>({alert.dato})</i>",
                    style_bullet,
                ))
            story.append(Spacer(1, 0.4 * cm))
 
        # ── 3. Comparativo por canal ──────────────────────────────────────────
        if report.canal_summary is not None:
            story.append(Paragraph("3. Comparativo por Canal", style_h1))
            story.append(HRFlowable(width="100%", thickness=1, color=rl_light))
            canal_table = self._df_to_rl_table(
                report.canal_summary[[
                    "canal", "total", "cal_promedio", "pct_positivos", "pct_negativos"
                ]].rename(columns={
                    "canal": "Canal", "total": "Total",
                    "cal_promedio": "Calif. prom.", "pct_positivos": "% Positivos",
                    "pct_negativos": "% Negativos",
                }),
                rl_primary, rl_light,
            )
            story.append(canal_table)
            story.append(Spacer(1, 0.4 * cm))
 
        # ── 4. Comparativo por segmento ───────────────────────────────────────
        if report.segmento_summary is not None:
            story.append(Paragraph("4. Comparativo por Segmento", style_h1))
            story.append(HRFlowable(width="100%", thickness=1, color=rl_light))
            seg_table = self._df_to_rl_table(
                report.segmento_summary[[
                    "segmentocliente", "total", "cal_promedio", "pct_positivos", "pct_negativos"
                ]].rename(columns={
                    "segmentocliente": "Segmento", "total": "Total",
                    "cal_promedio": "Calif. prom.", "pct_positivos": "% Positivos",
                    "pct_negativos": "% Negativos",
                }),
                rl_primary, rl_light,
            )
            story.append(seg_table)
            story.append(Spacer(1, 0.4 * cm))
 
        # ── 5. Clusters ───────────────────────────────────────────────────────
        if report.cluster_summary is not None:
            story.append(PageBreak())
            story.append(Paragraph("5. Categorización por Cluster", style_h1))
            story.append(HRFlowable(width="100%", thickness=1, color=rl_light))
 
            cols_cluster = [c for c in [
                "cluster", "cluster_label", "total_comentarios",
                "calificacion_promedio", "pct_negativos"
            ] if c in report.cluster_summary.columns]
            cluster_table = self._df_to_rl_table(
                report.cluster_summary[cols_cluster].rename(columns={
                    "cluster": "ID", "cluster_label": "Etiqueta",
                    "total_comentarios": "Total", "calificacion_promedio": "Calif. prom.",
                    "pct_negativos": "% Negativos",
                }),
                rl_primary, rl_light,
            )
            story.append(cluster_table)
 
            # Keywords
            if report.keywords:
                story.append(Spacer(1, 0.3 * cm))
                story.append(Paragraph("Palabras clave por cluster:", style_h2))
                for cid, words in report.keywords.items():
                    if words:
                        story.append(Paragraph(
                            f"• <b>Cluster {cid}:</b> {', '.join(words)}",
                            style_bullet,
                        ))
            story.append(Spacer(1, 0.4 * cm))
 
        # ── 6. Recomendaciones ────────────────────────────────────────────────
        if report.recomendaciones:
            story.append(PageBreak())
            story.append(Paragraph("6. Recomendaciones por Transacción", style_h1))
            story.append(HRFlowable(width="100%", thickness=1, color=rl_light))
 
            for rec in report.recomendaciones:
                color_p = rl_danger if rec.prioridad == "Alta" else (
                    rl_warning if rec.prioridad == "Media" else rl_success
                )
                story.append(Paragraph(
                    f"<b>{rec.transaccion}</b> — Prioridad: <b>{rec.prioridad}</b>",
                    style_h2,
                ))
                story.append(Paragraph(f"<b>Problema:</b> {rec.problema}", style_body))
                story.append(Paragraph(f"<b>Acción:</b> {rec.accion}", style_body))
                story.append(Paragraph(
                    f"<b>Impacto estimado:</b> {rec.impacto_estimado}", style_body
                ))
                story.append(Spacer(1, 0.3 * cm))
 
        # ── 7. Historias de Usuario ───────────────────────────────────────────
        if report.historias_usuario:
            story.append(PageBreak())
            story.append(Paragraph("7. Posibles Historias de Usuario (HU)", style_h1))
            story.append(HRFlowable(width="100%", thickness=1, color=rl_light))
            story.append(Paragraph(
                "Las siguientes Historias de Usuario fueron derivadas automáticamente "
                "de los clusters con mayor concentración de comentarios negativos.",
                style_body,
            ))
            story.append(Spacer(1, 0.3 * cm))
 
            for hu in report.historias_usuario:
                story.append(Paragraph(
                    f"<b>{hu.hu_id}</b> — {hu.titulo} [Prioridad: {hu.prioridad}]",
                    style_h2,
                ))
                story.append(Paragraph(
                    f"<b>Como</b> {hu.como}, <b>quiero</b> {hu.quiero}, "
                    f"<b>para</b> {hu.para}.",
                    style_body,
                ))
                story.append(Paragraph("<b>Criterios de aceptación:</b>", style_body))
                for criterio in hu.criterios:
                    story.append(Paragraph(f"• {criterio}", style_bullet))
                story.append(Spacer(1, 0.3 * cm))
 
        # ── 8. Conclusiones ───────────────────────────────────────────────────
        story.append(PageBreak())
        story.append(Paragraph("8. Conclusiones", style_h1))
        story.append(HRFlowable(width="100%", thickness=1, color=rl_light))
        for i, c in enumerate(report.conclusiones, 1):
            story.append(Paragraph(f"<b>{i}.</b> {c}", style_body))
            story.append(Spacer(1, 0.2 * cm))
 
        # ── Pie de página ─────────────────────────────────────────────────────
        story.append(Spacer(1, 1 * cm))
        story.append(HRFlowable(width="100%", thickness=1, color=rl_light))
        story.append(Paragraph(
            f"Documento generado automáticamente el {report.fecha_generacion} "
            f"— Canal Digital PROTECCIÓN — Uso interno",
            style_caption,
        ))
 
        doc.build(story)
        return buffer.getvalue()
 
    def _df_to_rl_table(self, df: pd.DataFrame, color_header, color_alt):
        """Convierte un DataFrame a una tabla de ReportLab."""
        from reportlab.platypus import Table, TableStyle
        from reportlab.lib import colors
 
        data = [list(df.columns)] + [
            [str(v) for v in row] for _, row in df.iterrows()
        ]
        col_width = 16 / len(df.columns)
        from reportlab.lib.units import cm
        t = Table(data, colWidths=[col_width * cm] * len(df.columns))
        t.setStyle(TableStyle([
            ("BACKGROUND",     (0, 0), (-1, 0),  color_header),
            ("TEXTCOLOR",      (0, 0), (-1, 0),  colors.white),
            ("FONTNAME",       (0, 0), (-1, 0),  "Helvetica-Bold"),
            ("FONTSIZE",       (0, 0), (-1, -1), 8),
            ("ALIGN",          (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",         (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, color_alt]),
            ("GRID",           (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
            ("TOPPADDING",     (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING",  (0, 0), (-1, -1), 4),
        ]))
        return t
 
    # ═══════════════════════════════════════════════════════════════════════════
    # Exportación a Excel
    # ═══════════════════════════════════════════════════════════════════════════
    def to_excel(self, report: ReportData, df_full: pd.DataFrame = None) -> bytes:
        """
        Genera el reporte en formato Excel con múltiples hojas.
 
        Hojas:
            1. Resumen       → KPIs y metadatos
            2. Alertas       → Tabla de alertas
            3. Clusters      → Resumen por cluster con keywords
            4. Canales       → Comparativo APP vs PORTAL
            5. Segmentos     → Comparativo por segmento
            6. Transacciones → Ranking por transacción
            7. HU            → Historias de Usuario
            8. Recomendaciones
            9. Conclusiones
           10. Comentarios   → Dataset completo clusterizado (opcional)
        """
        try:
            import openpyxl
            from openpyxl.styles import (
                Font, PatternFill, Alignment, Border, Side, numbers
            )
            from openpyxl.utils import get_column_letter
        except ImportError:
            logger.error("openpyxl no está instalado. Ejecuta: pip install openpyxl")
            return b""
 
        buffer = BytesIO()
 
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
 
            # ── Hoja 1: Resumen ───────────────────────────────────────────────
            resumen = pd.DataFrame({
                "Métrica": [
                    "Período", "Fecha generación",
                    "Total comentarios", "Calificación promedio",
                    "% Positivos (4-5)", "% Negativos (1-2)", "% Neutros (3)",
                    "Clusters identificados", "Silhouette Score",
                ],
                "Valor": [
                    report.periodo, report.fecha_generacion,
                    report.total_comentarios,
                    round(report.cal_promedio, 3),
                    f"{report.pct_positivos:.1f}%",
                    f"{report.pct_negativos:.1f}%",
                    f"{report.pct_neutros:.1f}%",
                    report.n_clusters,
                    round(report.silhouette, 4) if report.silhouette else "—",
                ],
                "Referencia": [
                    "—", "—", "—", "Objetivo: ≥ 3.8",
                    "Objetivo: ≥ 70%", "Objetivo: ≤ 15%", "—", "—",
                    "> 0.35 bueno",
                ],
            })
            resumen.to_excel(writer, sheet_name="1_Resumen", index=False)
 
            # ── Hoja 2: Alertas ───────────────────────────────────────────────
            if report.alertas:
                alertas_df = pd.DataFrame([{
                    "Nivel": a.nivel.upper(),
                    "Categoría": a.categoria,
                    "Mensaje": a.mensaje,
                    "Dato de respaldo": a.dato,
                } for a in report.alertas])
                alertas_df.to_excel(writer, sheet_name="2_Alertas", index=False)
 
            # ── Hoja 3: Clusters ──────────────────────────────────────────────
            if report.cluster_summary is not None:
                cs = report.cluster_summary.copy()
                # Agregar keywords como columna
                cs["keywords"] = cs["cluster"].map(
                    lambda cid: ", ".join(report.keywords.get(int(cid), []))
                    if report.keywords else ""
                )
                cs.to_excel(writer, sheet_name="3_Clusters", index=False)
 
            # ── Hoja 4: Canales ───────────────────────────────────────────────
            if report.canal_summary is not None:
                report.canal_summary.to_excel(writer, sheet_name="4_Canales", index=False)
 
            # ── Hoja 5: Segmentos ─────────────────────────────────────────────
            if report.segmento_summary is not None:
                report.segmento_summary.to_excel(writer, sheet_name="5_Segmentos", index=False)
 
            # ── Hoja 6: Transacciones ─────────────────────────────────────────
            if report.transaccion_summary is not None:
                report.transaccion_summary.to_excel(
                    writer, sheet_name="6_Transacciones", index=False
                )
 
            # ── Hoja 7: HU ────────────────────────────────────────────────────
            if report.historias_usuario:
                hu_df = pd.DataFrame([{
                    "ID":        hu.hu_id,
                    "Cluster":   hu.cluster_id,
                    "Título":    hu.titulo,
                    "Como":      hu.como,
                    "Quiero":    hu.quiero,
                    "Para":      hu.para,
                    "Prioridad": hu.prioridad,
                    "Criterios": " | ".join(hu.criterios),
                } for hu in report.historias_usuario])
                hu_df.to_excel(writer, sheet_name="7_HistoriasUsuario", index=False)
 
            # ── Hoja 8: Recomendaciones ───────────────────────────────────────
            if report.recomendaciones:
                rec_df = pd.DataFrame([{
                    "Transacción":        r.transaccion,
                    "Problema":           r.problema,
                    "Acción recomendada": r.accion,
                    "Impacto estimado":   r.impacto_estimado,
                    "Prioridad":          r.prioridad,
                } for r in report.recomendaciones])
                rec_df.to_excel(writer, sheet_name="8_Recomendaciones", index=False)
 
            # ── Hoja 9: Conclusiones ──────────────────────────────────────────
            conc_df = pd.DataFrame({
                "N°": range(1, len(report.conclusiones) + 1),
                "Conclusión": report.conclusiones,
            })
            conc_df.to_excel(writer, sheet_name="9_Conclusiones", index=False)
 
            # ── Hoja 10: Comentarios completos (opcional) ─────────────────────
            if df_full is not None and len(df_full) > 0:
                cols = [c for c in [
                    "fecha", "canal", "modulo", "segmentocliente",
                    "respuesta_num", "satisfaccion", "cluster",
                    "cluster_label", "comentario",
                ] if c in df_full.columns]
                df_full[cols].to_excel(
                    writer, sheet_name="10_Comentarios", index=False
                )
 
            # ── Formato: ancho de columnas automático ─────────────────────────
            for sheet in writer.sheets.values():
                for col in sheet.columns:
                    max_len = max(
                        (len(str(cell.value)) for cell in col if cell.value), default=10
                    )
                    sheet.column_dimensions[
                        get_column_letter(col[0].column)
                    ].width = min(max_len + 4, 60)
 
        return buffer.getvalue()
 
 
# ─── Función de acceso rápido ─────────────────────────────────────────────────
def generate_report(
    df: pd.DataFrame,
    cluster_result=None,
    filtros: dict = None,
) -> ReportData:
    """
    Genera el ReportData con una sola línea desde dashboard.py.
 
    Ejemplo:
        from src.reporting.report_generator import generate_report
 
        report = generate_report(df=result.df, cluster_result=cr)
        pdf_bytes   = ReportGenerator().to_pdf(report)
        excel_bytes = ReportGenerator().to_excel(report, df_full=result.df)
    """
    return ReportGenerator().build(df=df, cluster_result=cluster_result, filtros=filtros)
 
 
# ─── Prueba desde terminal ────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    sys.path.append(".")
 
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "data/raw/Encuestas_Satisfaccion_Abril.csv"
 
    try:
        from src.pipeline import run_pipeline
        from src.analysis.clustering import CommentClusterer, ClusterConfig
 
        pipe = run_pipeline(csv_path, method="tfidf_svd", verbose=False)
        cr = CommentClusterer(ClusterConfig(auto_k=True)).fit(pipe.vectors, pipe.df)
 
        gen    = ReportGenerator()
        report = gen.build(df=cr.df, cluster_result=cr)
 
        print(f"\n✅ Reporte construido:")
        print(f"   Período     : {report.periodo}")
        print(f"   Comentarios : {report.total_comentarios:,}")
        print(f"   Alertas     : {len(report.alertas)}")
        print(f"   Conclusiones: {len(report.conclusiones)}")
        print(f"   HUs         : {len(report.historias_usuario)}")
        print(f"   Recomen.    : {len(report.recomendaciones)}")
 
        # Generar PDF
        pdf = gen.to_pdf(report)
        with open("data/outputs/reporte_test.pdf", "wb") as f:
            f.write(pdf)
        print(f"\n📄 PDF generado: data/outputs/reporte_test.pdf ({len(pdf) / 1024:.1f} KB)")
 
        # Generar Excel
        xlsx = gen.to_excel(report, df_full=cr.df)
        with open("data/outputs/reporte_test.xlsx", "wb") as f:
            f.write(xlsx)
        print(f"📊 Excel generado: data/outputs/reporte_test.xlsx ({len(xlsx) / 1024:.1f} KB)")
 
    except ImportError as e:
        print(f"⚠️  Módulos del proyecto no encontrados: {e}")
        print("Ejecuta desde la raíz del proyecto con el entorno virtual activo.")