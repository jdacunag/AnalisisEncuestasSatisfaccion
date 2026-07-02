"""
reports_generator.py
--------------------
Generador de reportes ejecutivos para analisis de encuestas PROTECCION.

CRITICO: Este modulo usa EXACTAMENTE la misma logica que categorization.py
para calcular categorias, garantizando consistencia entre ambas paginas.

Funcionalidades:
- Calculo de NPS (Net Promoter Score)
- Metricas por segmento, negocio, canal
- Top categorias de comentarios (usando cluster_label del clustering jerarquico)
- Ejemplos de comentarios por categoria

Autor: Practica Profesional PROTECCION
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime


@dataclass
class ReportMetrics:
    """Metricas principales del reporte."""
    total_encuestas: int
    encuestas_con_comentarios: int
    satisfaccion_promedio: float
    nps_segmento: float
    nps_global: float
    periodo: str
    satisfaccion_promedio_total: float = 0.0
    peso_satisfaccion_total: float = 0.0
    satisfaccion_portal: float = 0.0
    satisfaccion_app: float = 0.0
    calificacion_promedio: float = 0.0  # Promedio escala 1-5 (distinto de satisfaccion_promedio que es en %)


@dataclass
class CategoryStats:
    """Estadisticas de una categoria."""
    nombre: str
    peso_segmento: float
    peso_global: float
    nps_segmento: float
    nps_global: float
    total_comentarios: int
    ejemplos: List[str]
    calificacion_promedio: float = 0.0
    cluster_padre: str = ""


class ReportGenerator:
    """
    Genera reportes ejecutivos consolidados de encuestas.

    IMPORTANTE: Usa cluster_label (del clustering jerarquico) para mantener
    consistencia exacta con la pagina de Categorizacion.

    Calcula:
    - NPS (Net Promoter Score) por segmento y global
    - Distribucion de categorias (desde cluster_label)
    - Peso % de cada categoria
    - Ejemplos de comentarios representativos
    """

    def __init__(self):
        pass


    def generate_report(
        self,
        df_all: pd.DataFrame,
        df_clustered: pd.DataFrame = None,
        negocio: Optional[str] = None,
        segmento: Optional[str] = None,
        filtro_tipo: Optional[str] = None,
        filtro_valor: Optional[str] = None
    ) -> Dict:
        """
        Genera un reporte completo con metricas y categorias.

        Args:
            df_all: DataFrame completo con TODAS las encuestas (para metricas)
            df_clustered: DataFrame SOLO con comentarios (para categorias, mismo que Categorizacion)
            negocio: Nombre del negocio (opcional, para titulo)
            segmento: Nombre del segmento (opcional, para titulo)
            filtro_tipo: "modulo", "segmentocliente", "canal" o None
            filtro_valor: Valor especifico del filtro

        Returns:
            Dict con estructura del reporte
        """
        if df_clustered is None:
            df_clustered = df_all

        if filtro_tipo and filtro_valor:
            df_segmento = df_all[df_all[filtro_tipo] == filtro_valor].copy()
            df_segmento_clustered = df_clustered[df_clustered[filtro_tipo] == filtro_valor].copy()
        else:
            df_segmento = df_all.copy()
            df_segmento_clustered = df_clustered.copy()

        metrics = self._calculate_metrics(df_segmento, df_all)

        # Sin limite cuando hay filtro activo (muestra todas las categorias
        # igual que categorization.py). Solo top 10 en el reporte general.
        limit = 10 if not (filtro_tipo and filtro_valor) else 9999
        top_categories = self._get_top_categories(df_segmento_clustered, df_clustered, limit=limit)

        titulo = self._build_title(negocio, segmento, filtro_tipo, filtro_valor)

        # ═══════════════════════════════════════════════════════════════════════
        # Generar resumen ejecutivo si hay filtro aplicado
        # ═══════════════════════════════════════════════════════════════════════
        summary = None
        if filtro_tipo and filtro_valor:
            try:
                from src.reports.reports_summary import ReportsSummaryGenerator

                summary_generator = ReportsSummaryGenerator()
                summary = summary_generator.generate_summary(
                    metrics=metrics,
                    categories=top_categories,
                    filtro_tipo=filtro_tipo,
                    filtro_valor=filtro_valor,
                    total_global=len(df_all)
                )
            except Exception as e:
                print(f"No se pudo generar el resumen: {e}")
                summary = None

        return {
            "titulo": titulo,
            "filtro_info": self._build_filter_info(filtro_tipo, filtro_valor),
            "metrics": metrics,
            "categories": top_categories,
            "summary": summary,
            "fecha_generacion": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }


    def _calculate_metrics(
        self,
        df_segmento: pd.DataFrame,
        df_global: pd.DataFrame
    ) -> ReportMetrics:
        """Calcula las metricas principales del reporte."""
        total_encuestas = len(df_segmento)

        has_comment = (
            df_segmento['comentario'].notna()
            & (df_segmento['comentario'].str.strip() != "")
        )
        encuestas_con_comentarios = int(has_comment.sum())

        if 'respuesta_num' in df_segmento.columns:
            satisfaccion = ((df_segmento['respuesta_num'] - 1) * 25).mean()
            calificacion_promedio = round(df_segmento['respuesta_num'].mean(), 2)
        else:
            satisfaccion = 0.0
            calificacion_promedio = 0.0

        # ═══════════════════════════════════════════════════════════════════════
        # Satisfaccion Total y Peso en Satisfaccion Total
        # ═══════════════════════════════════════════════════════════════════════
        if 'respuesta_num' in df_global.columns:
            satisfaccion_promedio_total = ((df_global['respuesta_num'] - 1) * 25).mean()
        else:
            satisfaccion_promedio_total = 0.0

        total_global = len(df_global)
        peso_satisfaccion_total = (total_encuestas / total_global) * 100 if total_global > 0 else 0.0

        # ═══════════════════════════════════════════════════════════════════════
        # Satisfaccion por canal (PORTAL y APP)
        # ═══════════════════════════════════════════════════════════════════════
        satisfaccion_portal = 0.0
        satisfaccion_app = 0.0

        if 'canal' in df_segmento.columns and 'respuesta_num' in df_segmento.columns:
            df_portal = df_segmento[df_segmento['canal'] == 'PORTAL']
            if len(df_portal) > 0:
                satisfaccion_portal = ((df_portal['respuesta_num'] - 1) * 25).mean()

            df_app = df_segmento[df_segmento['canal'] == 'APP']
            if len(df_app) > 0:
                satisfaccion_app = ((df_app['respuesta_num'] - 1) * 25).mean()

        nps_segmento = self._calculate_nps(df_segmento)
        nps_global = self._calculate_nps(df_global)

        periodo = self._get_period(df_segmento)

        return ReportMetrics(
            total_encuestas=total_encuestas,
            encuestas_con_comentarios=encuestas_con_comentarios,
            satisfaccion_promedio=satisfaccion,
            nps_segmento=nps_segmento,
            nps_global=nps_global,
            periodo=periodo,
            satisfaccion_promedio_total=satisfaccion_promedio_total,
            peso_satisfaccion_total=peso_satisfaccion_total,
            satisfaccion_portal=satisfaccion_portal,
            satisfaccion_app=satisfaccion_app,
            calificacion_promedio=calificacion_promedio
        )


    def _calculate_nps(self, df: pd.DataFrame) -> float:
        """
        Calcula el Net Promoter Score (NPS).

        NPS = % Promotores - % Detractores
        - Promotores: respuesta 4-5 (satisfecho/muy satisfecho)
        - Pasivos: respuesta 3 (neutro)
        - Detractores: respuesta 1-2 (insatisfecho/muy insatisfecho)

        Escala: -100 a +100
        """
        if 'respuesta_num' not in df.columns or len(df) == 0:
            return 0.0

        total = len(df)
        promotores = len(df[df['respuesta_num'].isin([4, 5])])
        detractores = len(df[df['respuesta_num'].isin([1, 2])])

        nps = ((promotores - detractores) / total) * 100
        return round(nps, 1)


    def _get_period(self, df: pd.DataFrame) -> str:
        """Obtiene el periodo de tiempo del reporte en formato DD/MM/YYYY - DD/MM/YYYY."""
        if 'fecha' not in df.columns or len(df) == 0:
            return "01/04/2026 - 30/04/2026"

        try:
            fechas = pd.to_datetime(df['fecha'], errors='coerce').dropna()
            if len(fechas) == 0:
                return "01/04/2026 - 30/04/2026"

            fecha_min = fechas.min()
            fecha_max = fechas.max()

            return f"{fecha_min.strftime('%d/%m/%Y')} - {fecha_max.strftime('%d/%m/%Y')}"
        except Exception as e:
            return "01/04/2026 - 30/04/2026"


    def _get_top_categories(
        self,
        df_segmento: pd.DataFrame,
        df_global: pd.DataFrame,
        limit: int = 10
    ) -> List[CategoryStats]:
        """
        Obtiene las top N categorias ordenadas por peso en el segmento.

        CRITICO: Esta funcion usa EXACTAMENTE la misma logica que
        categorization.py para garantizar consistencia total.

        IMPORTANTE: df_segmento y df_global YA VIENEN FILTRADOS (solo comentarios
        con cluster_label), igual que en Categorizacion.

        Args:
            df_segmento: DataFrame filtrado del segmento (SOLO comentarios)
            df_global: DataFrame global (SOLO comentarios) para calcular % global
            limit: Numero maximo de categorias a retornar
        """
        if 'cluster_label' not in df_segmento.columns:
            return []

        if len(df_segmento) == 0:
            return []

        # ═══════════════════════════════════════════════════════════════════════
        # CONTEO DE CATEGORIAS: IDENTICO a categorization.py
        # ═══════════════════════════════════════════════════════════════════════
        # categorization.py linea 327-332:
        #   cluster_counts = df_grupo['cluster_label'].value_counts()
        #   total = len(df_grupo)
        #   peso_pct = (count / total) * 100

        category_counts_seg = df_segmento['cluster_label'].value_counts()
        total_seg = len(df_segmento)

        category_counts_glob = df_global['cluster_label'].value_counts()
        total_glob = len(df_global)

        categories = []

        for categoria, count_seg in category_counts_seg.head(limit).items():
            # Calculo de peso identico a categorization.py
            peso_seg = (count_seg / total_seg) * 100

            count_glob = category_counts_glob.get(categoria, 0)
            peso_glob = (count_glob / total_glob) * 100 if total_glob > 0 else 0

            df_cat_seg = df_segmento[df_segmento['cluster_label'] == categoria]
            df_cat_glob = df_global[df_global['cluster_label'] == categoria]

            nps_seg = self._calculate_nps(df_cat_seg)
            nps_glob = self._calculate_nps(df_cat_glob)

            ejemplos = self._get_comment_examples(df_cat_seg, max_ejemplos=3)

            # Calificacion promedio de la categoria (escala 1-5)
            if 'respuesta_num' in df_cat_seg.columns and len(df_cat_seg) > 0:
                calificacion_promedio = round(df_cat_seg['respuesta_num'].mean(), 2)
            else:
                calificacion_promedio = 0.0

            # Cluster padre (tomar el mas frecuente en los comentarios de esta categoria)
            cluster_padre = ""
            if 'cluster_padre' in df_cat_seg.columns and len(df_cat_seg) > 0:
                moda = df_cat_seg['cluster_padre'].dropna().mode()
                cluster_padre = str(moda.iloc[0]) if len(moda) > 0 else ""

            categories.append(CategoryStats(
                nombre=categoria,
                peso_segmento=round(peso_seg, 2),
                peso_global=round(peso_glob, 2),
                nps_segmento=nps_seg,
                nps_global=nps_glob,
                total_comentarios=count_seg,
                ejemplos=ejemplos,
                calificacion_promedio=calificacion_promedio,
                cluster_padre=cluster_padre
            ))

        return categories


    def _get_comment_examples(
        self,
        df_categoria: pd.DataFrame,
        max_ejemplos: int = 3
    ) -> List[str]:
        """
        Obtiene ejemplos representativos de comentarios de una categoria.

        Ordena por longitud descendente para tomar los comentarios mas
        descriptivos y representativos, independientemente de la calificacion.
        Ordenar por calificacion (baja primero) era incorrecto porque en
        categorias positivas tomaba los comentarios mal categorizados.
        """
        if len(df_categoria) == 0:
            return []

        df_sorted = df_categoria.copy()
        df_sorted['_len'] = df_sorted['comentario'].fillna('').str.len()
        df_sorted = df_sorted.sort_values('_len', ascending=False)

        ejemplos = df_sorted['comentario'].head(max_ejemplos).tolist()

        ejemplos_limpios = []
        for comentario in ejemplos:
            if pd.notna(comentario) and str(comentario).strip():
                texto = str(comentario).strip()
                if len(texto) > 200:
                    texto = texto[:197] + "..."
                ejemplos_limpios.append(texto)

        return ejemplos_limpios[:max_ejemplos]


    def _build_title(
        self,
        negocio: Optional[str],
        segmento: Optional[str],
        filtro_tipo: Optional[str],
        filtro_valor: Optional[str]
    ) -> str:
        """Construye el titulo del reporte (solo el nombre del filtro o 'General')."""
        if filtro_tipo and filtro_valor:
            return filtro_valor

        return "General"


    def _build_filter_info(
        self,
        filtro_tipo: Optional[str],
        filtro_valor: Optional[str]
    ) -> str:
        """Construye la informacion del filtro aplicado."""
        if not filtro_tipo or not filtro_valor:
            return "Todos los modulos"

        tipo_map = {
            "modulo": "Modulo",
            "segmentocliente": "Segmento",
            "canal": "Canal"
        }

        tipo_label = tipo_map.get(filtro_tipo, filtro_tipo)
        return f"{tipo_label}: {filtro_valor}"


# ═══════════════════════════════════════════════════════════════════════════════
# FUNCIONES DE ACCESO RAPIDO
# ═══════════════════════════════════════════════════════════════════════════════

def generate_general_report(df: pd.DataFrame) -> Dict:
    """
    Genera un reporte general sin filtros.

    Args:
        df: DataFrame completo con todas las encuestas

    Returns:
        Dict con estructura del reporte
    """
    generator = ReportGenerator()
    return generator.generate_report(df)


def generate_filtered_report(
    df: pd.DataFrame,
    filtro_tipo: str,
    filtro_valor: str
) -> Dict:
    """
    Genera un reporte filtrado por modulo, segmento o canal.

    Args:
        df: DataFrame completo
        filtro_tipo: "modulo", "segmentocliente", o "canal"
        filtro_valor: Valor especifico del filtro

    Returns:
        Dict con estructura del reporte
    """
    generator = ReportGenerator()
    return generator.generate_report(
        df,
        filtro_tipo=filtro_tipo,
        filtro_valor=filtro_valor
    )