"""
report_page.py
--------------
Pagina de reportes ejecutivos en Streamlit.

Muestra:
- Reporte general al cargar
- Filtros por Modulo, Segmento o Canal
- Tabla de categorias con metricas
- Ejemplos de comentarios por categoria

Autor: Practica Profesional PROTECCION
"""

import streamlit as st
import pandas as pd
import sys
from datetime import datetime
sys.path.insert(0, ".")


def render():
    """Renderiza la pagina de reportes ejecutivos."""
    
    # CSS especifico para la pagina de reportes - sobrescribir estilos globales
    st.markdown("""
    <style>
    /* REPORTES: Boton Generar reporte - amarillo con texto azul */
    [data-testid="stHorizontalBlock"] .stButton > button[kind="primary"] {
        background: #E6FC19 !important;
        background-image: none !important;
        color: #0066B3 !important;
        border: none !important;
        font-weight: bold !important;
    }
    [data-testid="stHorizontalBlock"] .stButton > button[kind="primary"]:hover {
        background: #d4ea16 !important;
        background-image: none !important;
        color: #0066B3 !important;
    }
    
    /* Boton de descarga PDF */
    [data-testid="stDownloadButton"] > button {
        background: #0066B3 !important;
        background-image: none !important;
        color: #FFFFFF !important;
        border: none !important;
        font-weight: bold !important;
        font-size: 1rem !important;
    }
    [data-testid="stDownloadButton"] > button p {
        font-weight: bold !important;
        font-size: 1rem !important;
        color: #FFFFFF !important;
    }
    [data-testid="stDownloadButton"] > button:hover {
        background: #4F8AB8 !important;
        background-image: none !important;
        color: #FFFFFF !important;
    }
    
    [data-testid="stHorizontalBlock"] .stButton > button[kind="primary"]:active {
        background: #c2d814 !important;
        background-image: none !important;
        color: #0066B3 !important;
    }
    
    /* Header fijo Reportes */
    .sticky-header-rep {
        position: fixed;
        top: 0;
        left: 300px;
        right: 0;
        z-index: 999;
        background: white;
        padding: 1.2rem 2rem;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        border-bottom: 1px solid #E5E7EB;
    }
    .sticky-header-rep h1 {
        color: black;
        font-weight: 700;
        font-size: 2.5rem;
        margin: 0;
        padding: 0;
    }
    .header-spacer-rep {
        height: 90px;
    }
    
    /* Footer fijo con boton de descarga */
    .sticky-footer-rep {
        position: fixed;
        bottom: 0;
        left: 288px;
        right: 0;
        z-index: 999;
        background: white;
        padding: 1rem 2rem;
        box-shadow: 0 -2px 8px rgba(0,0,0,0.1);
        border-top: 1px solid #E5E7EB;
        display: flex;
        justify-content: center;
        align-items: center;
    }
    .footer-spacer-rep {
        height: 80px;
    }
    </style>
    
    <div class="sticky-header-rep">
        <h1>Reportes Ejecutivos de las Encuestas de Satisfacción</h1>
    </div>
    <div class="header-spacer-rep"></div>
    """, unsafe_allow_html=True)
    
    # Verificar que hay analisis completo
    if not st.session_state.processing_done:
        st.warning("Primero debes cargar y analizar un archivo CSV en la pagina de Inicio.")
        return
    
    # Cargar CSV completo (con y sin comentarios) para metricas correctas
    from src.ingesta.csv_loader import SurveyCSVLoader, LoaderConfig
    
    config_full = LoaderConfig(only_with_comments=False)
    loader = SurveyCSVLoader(config=config_full)
    
    source = st.session_state.get("file_source")
    if source == "streamlit":
        result_full = loader.load_from_streamlit(st.session_state["uploaded_file"])
    else:
        result_full = loader.load(st.session_state["local_file_path"])
    
    if not result_full.success:
        st.error("Error al cargar el CSV completo para metricas.")
        return
    
    df_all = result_full.df
    
    # Obtener DataFrame con clusters (mismo que Categorizacion)
    df_clustered = st.session_state.cluster_result.df.copy()
    
    # Hacer merge para tener AMBOS DataFrames disponibles
    df_with_clusters = df_clustered[['comentario', 'cluster_label']].drop_duplicates(subset=['comentario']).copy()
    df_all = df_all.merge(
        df_with_clusters,
        on='comentario',
        how='left'
    )
    
    # -- Filtros superiores --------------------------------------------------
    _show_filters(df_all)
    
    st.markdown("---")
    
    # -- Generar y mostrar reporte ---------------------------------------------
    _generate_and_display_report(df_all, df_clustered)


def _show_filters(df: pd.DataFrame):
    """Muestra los controles de filtro para generar reportes."""
    
    col1, col2, col3 = st.columns([1, 1, 1])
    
    with col1:
        filter_type = st.selectbox(
            "Filtrar por",
            ["General (todos)", "Transacción", "Segmento", "Canal"],
            key="report_filter_type"
        )
    
    with col2:
        if filter_type == "Transacción":
            column_name = "modulo"
        elif filter_type == "Segmento":
            column_name = "segmentocliente"
        elif filter_type == "Canal":
            column_name = "canal"
        else:
            column_name = None
        
        if column_name and column_name in df.columns:
            unique_values = sorted(df[column_name].dropna().unique().tolist())
            filter_value = st.selectbox(
                "Valor",
                unique_values,
                key="report_filter_value"
            )
        else:
            filter_value = None
            st.selectbox(
                "Valor",
                ["Todos"],
                disabled=True,
                key="report_filter_value_disabled"
            )
    
    with col3:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Generar reporte", type="primary", use_container_width=True, key="btn_generar_reporte"):
            st.session_state.report_generated = True
            st.rerun()


def _generate_and_display_report(df_all: pd.DataFrame, df_clustered: pd.DataFrame):
    """
    Genera y muestra el reporte basado en los filtros seleccionados.
    """
    import importlib
    import src.reports.reports_generator
    importlib.reload(src.reports.reports_generator)
    from src.reports.reports_generator import ReportGenerator
    
    filter_type = st.session_state.get("report_filter_type", "General (todos)")
    filter_value = st.session_state.get("report_filter_value", None)
    
    if filter_type == "Transacción":
        filtro_tipo = "modulo"
    elif filter_type == "Segmento":
        filtro_tipo = "segmentocliente"
    elif filter_type == "Canal":
        filtro_tipo = "canal"
    else:
        filtro_tipo = None
        filter_value = None
    
    generator = ReportGenerator()
    report_data = generator.generate_report(
        df_all=df_all,
        df_clustered=df_clustered,
        filtro_tipo=filtro_tipo,
        filtro_valor=filter_value
    )

    # Inyectar contexto adicional para que el PDF pueda generar
    # todas las secciones correctamente sin depender de Streamlit
    report_data['df_all']      = df_all
    report_data['filtro_tipo'] = filtro_tipo
    report_data['filtro_valor']= filter_value

    # Flags de toggles — determinan qué tablas opcionales incluir en el PDF
    sfx = f"{filtro_tipo}_{filter_value}".replace(' ', '_').replace('/', '_') if filtro_tipo and filter_value else ""
    report_data['pdf_flags'] = {
        'show_tabla_dias':        st.session_state.get(f"report_show_tabla_dias_{sfx}" if sfx else "report_show_tabla_dias", False),
        'show_tabla_transaccion': st.session_state.get(f"report_show_tabla_{sfx}_modulo" if sfx else "report_show_tabla_transaccion", False),
        'show_tabla_segmento':    st.session_state.get(f"report_show_tabla_{sfx}_segmentocliente" if sfx else "report_show_tabla_segmento", False),
    }

    _display_report(report_data, filtro_tipo, filter_value)


def _display_report(report_data: dict, filtro_tipo: str, filter_value: str):
    """Muestra el reporte formateado."""
    
    secciones = ["Datos Generales", "Categorización de Encuestas con Comentarios"]
    
    if report_data.get('summary'):
        secciones.append("Resumen del Análisis")
        secciones.append("Conclusiones")
    
    secciones.append("Ejemplos de comentarios con categoria")
    
    texto_secciones = ", ".join(secciones)
    
    filtro_info_html = report_data['filtro_info']
    if ':' in filtro_info_html:
        partes = filtro_info_html.split(':', 1)
        label = partes[0].strip()
        valor = partes[1].strip()
        filtro_info_html = f'<span style="color: black; font-weight: bold">{label}:</span> <span style="color: #333;">{valor}</span>'
    else:
        filtro_info_html = f'<span style="color: black; font-weight: bold">{filtro_info_html}</span>'
    
    st.markdown(f"""
    <style>
    @keyframes slideInFromLeft {{
        0% {{
            opacity: 0;
            transform: translateX(-100px);
        }}
        100% {{
            opacity: 1;
            transform: translateX(0);
        }}
    }}
    .report-header-animated {{
        animation: slideInFromLeft 0.8s ease-out;
    }}
    </style>
    
    <div class="report-header-animated" style="background: #EBF5FB; 
                padding: 1.5rem 2rem; 
                border-radius: 8px; 
                margin-bottom: 2rem;
                border: 1px solid #AED6F1;
                text-align: left;">
        <h2 style="color: #0066B3; margin: 0 0 0.3rem 0; font-size: 2rem; font-weight: bold">
            Reporte Ejecutivo {report_data['titulo']}: {report_data['metrics'].periodo}
        </h2>
        <p style="margin: 0 0 0.8rem 0; font-size: 0.9rem;">
            {filtro_info_html}
        </p>
        <p style="font-size: 0.95rem; color: #555; line-height: 1.6; margin: 0;">
            Reporte realizado a partir del analisis de las encuestas de satisfaccion del Portal de Afiliados. 
            En este reporte se podran ver las secciones de {texto_secciones}.
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("## Datos Generales de las Encuestas")
    
    metrics = report_data['metrics']
    
    es_filtrado = filtro_tipo is not None and filter_value is not None
    
    if es_filtrado:
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.85rem; color: #666; margin-bottom: 0.5rem;">Total Encuestas</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.total_encuestas:,}</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.85rem; color: #666; margin-bottom: 0.5rem;">Con Comentarios</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.encuestas_con_comentarios:,}</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.85rem; color: #666; margin-bottom: 0.5rem;">Satisfacción Promedio</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.satisfaccion_promedio:.2f}/100</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.75rem; color: #666; margin-bottom: 0.5rem;">Satisfacción Promedio Total</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.satisfaccion_promedio_total:.2f}/100</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col5:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.85rem; color: #666; margin-bottom: 0.5rem;">Peso en Satisfacción Total</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.peso_satisfaccion_total:.2f}%</p>
            </div>
            """, unsafe_allow_html=True)
    else:
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.85rem; color: #666; margin-bottom: 0.5rem;">Total Encuestas</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.total_encuestas:,}</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.85rem; color: #666; margin-bottom: 0.5rem;">Con Comentarios</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.encuestas_con_comentarios:,}</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.85rem; color: #666; margin-bottom: 0.5rem;">Satisfacción Promedio</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.satisfaccion_promedio:.2f}/100</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.85rem; color: #666; margin-bottom: 0.5rem;">Satisfacción PORTAL</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.satisfaccion_portal:.2f}/100</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col5:
            st.markdown(f"""
            <div style="text-align: center; background: white; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                <p style="font-size: 0.85rem; color: #666; margin-bottom: 0.5rem;">Satisfacción APP</p>
                <p style="font-size: 1.8rem; font-weight: bold; color: #0066B3; margin: 0;">{metrics.satisfaccion_app:.2f}/100</p>
            </div>
            """, unsafe_allow_html=True)
    
    st.markdown("""
        <style>
        @keyframes slideInFromLeft {
            0% {
                opacity: 0;
                transform: translateX(-100px);
            }
            100% {
                opacity: 1;
                transform: translateX(0);
            }
        }
        
        .info-box-animated-analysis {
            animation: slideInFromLeft 0.8s ease-out;
        }
        </style>
        
        <div class="info-box-animated-analysis" style="background: #FFFEF0; 
                    border-radius: 8px; 
                    padding: 1rem 1.5rem; 
                    margin-top: 1rem;
                    border: 1px solid #F4E6A8;
                    box-shadow: none;">
            <p style="color: #0066B3; margin: 0; font-size: 0.95rem; line-height: 1.6;">
                <strong>Datos generales:</strong> Aqui se muestran los datos obtenidos de las encuestas de satisfaccion cargadas. Podras encontrar el numero total de encuestas, el numero de comentarios, la satisfaccion promedio y la satisfaccion promedio del PORTAL y la APP.
            </p>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("<br>", unsafe_allow_html=True)

    # Cuadros adicionales de estadísticas
    if not es_filtrado:
        _show_general_stats(report_data.get('df_all'))
    else:
        _show_filtered_stats(report_data.get('df_all'), filtro_tipo, filter_value)

    if report_data.get('summary'):
        _display_summary(report_data['summary'], filtro_tipo, filter_value)
        st.markdown("---")
    
    if len(report_data['categories']) > 0:
        st.markdown("## Categorización de Encuestas con Comentarios")

        if not es_filtrado:
            # ── REPORTE GENERAL: cuadro visual top 10 + ejemplos + botón tabla ─
            _show_categories_general(report_data['categories'])
        else:
            # ── REPORTE FILTRADO: tabla directa (comportamiento actual) ─────────
            table_data = []
            for cat in report_data['categories']:
                table_data.append({
                    "Categorización": cat.nombre,
                    "Peso en la Satisfacción Promedio Total": f"{cat.peso_segmento:.2f}%",
                    "Número de Comentarios": cat.total_comentarios
                })

            df_table = pd.DataFrame(table_data)
            st.dataframe(df_table, use_container_width=True, hide_index=True)

            st.markdown("---")
            st.markdown("## Ejemplos de Comentarios con Categoría")
            _show_comment_examples_box(report_data['categories'])

    else:
        st.info("No se encontraron categorias con comentarios en este filtro.")
    
    # Espaciado para que el footer no tape contenido
    st.markdown('<div class="footer-spacer-rep"></div>', unsafe_allow_html=True)
    
    st.markdown(f"""
    <div style="text-align: center; 
                color: #999; 
                font-size: 0.85rem; 
                margin-top: 2rem;
                padding-top: 1rem;
                border-top: 1px solid #E5E7EB;">
        Reporte generado el {report_data['fecha_generacion']} | PROTECCION AFP
    </div>
    """, unsafe_allow_html=True)
    
    # -- FOOTER FIJO CON BOTON DE DESCARGA -------------------------------------
    st.markdown("""
    <style>
    [data-testid="stDownloadButton"]:last-of-type > button,
    .footer-download [data-testid="stDownloadButton"] > button {
        position: fixed !important;
        bottom: 1rem !important;
        left: 50% !important;
        transform: translateX(-15%) !important;
        width: 25% !important;
        z-index: 1000 !important;
        box-shadow: 0 -2px 12px rgba(0,0,0,0.15) !important;
    }
    </style>
    """, unsafe_allow_html=True)

    try:
        from src.reports.reports_formats import export_report_to_pdf, check_pdf_export_available
        
        if check_pdf_export_available():
            try:
                pdf_bytes = export_report_to_pdf(report_data)
                titulo_safe = report_data['titulo'].replace(' ', '_').replace('/', '_')
                fecha_safe = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"reporte_{titulo_safe}_{fecha_safe}.pdf"
                
                col1, col2, col3 = st.columns([1, 1, 1])
                with col2:
                    st.download_button(
                        "Descargar reporte (PDF)",
                        pdf_bytes,
                        filename,
                        "application/pdf",
                        use_container_width=True,
                        key="footer_download_btn"
                    )
            except Exception as e:
                st.error(f"Error al generar PDF: {e}")
        else:
            col1, col2, col3 = st.columns([1, 1, 1])
            with col2:
                st.button("Descargar reporte (PDF)", use_container_width=True, disabled=True, key="footer_download_btn_disabled")
    except ImportError:
        col1, col2, col3 = st.columns([1, 1, 1])
        with col2:
            st.button("Descargar reporte (PDF)", use_container_width=True, disabled=True, key="footer_download_btn_import_error")


def _show_categories_general(categories):
    """
    Muestra en el reporte general:
      1. Cuadro visual top 10 categorias con mas comentarios
         (nombre, comentarios, peso, calificacion promedio)
      2. Ejemplos de comentarios de esas top 10
      3. Boton toggle para generar la tabla completa con TODAS las categorias
    """
    # ── Estilos CSS ──────────────────────────────────────────────────────────
    st.markdown("""
    <style>
    .cat-box {
        background: #FFFFFF;
        border: 0.5px solid #E5E7EB;
        border-radius: 8px;
        padding: 1rem 1.25rem;
        margin-bottom: 1rem;
    }
    .cat-title {
        font-size: 0.85rem;
        font-weight: bold;
        color: #0066B3;
        margin-bottom: 0.75rem;
        padding-bottom: 0.4rem;
        border-bottom: 1px solid #E5E7EB;
    }
    .cat-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 7px 0;
        border-bottom: 0.5px solid #F3F4F6;
    }
    .cat-row:last-child { border-bottom: none; }
    .cat-name {
        font-size: 0.83rem;
        color: #333;
        flex: 1;
        padding-right: 12px;
    }
    .cat-chips {
        display: flex;
        gap: 6px;
        align-items: center;
        flex-shrink: 0;
    }
    .cat-chip {
        font-size: 0.78rem;
        color: #0066B3;
        background: #FFFEF0;
        border: 0.5px solid #F4E6A8;
        border-radius: 10px;
        padding: 2px 9px;
        white-space: nowrap;
    }
    .cat-chip-n {
        font-size: 0.78rem;
        font-weight: bold;
        color: #0066B3;
        white-space: nowrap;
    }
    </style>
    """, unsafe_allow_html=True)

    # Tomar top 10 por comentarios (ya vienen ordenados por peso desde _get_top_categories)
    top10 = categories[:10]

    # ── Cuadro visual top 10 ─────────────────────────────────────────────────
    filas = ""
    for cat in top10:
        calif = f"{cat.calificacion_promedio:.2f}/5" if cat.calificacion_promedio > 0 else "N/A"
        filas += (
            "<div class='cat-row'>"
            f"<span class='cat-name'>{cat.nombre}</span>"
            "<div class='cat-chips'>"
            f"<span class='cat-chip-n'>{cat.total_comentarios:,} comentarios</span>"
            f"<span class='cat-chip'>Peso {cat.peso_segmento:.2f}%</span>"
            f"<span class='cat-chip'>Cal. {calif}</span>"
            "</div></div>"
        )

    st.markdown(
        "<div class='cat-box'>"
        "<div class='cat-title'>Top 10 categorías con más comentarios</div>"
        + filas +
        "</div>",
        unsafe_allow_html=True
    )

    # ── Ejemplos de comentarios de las top 10 ────────────────────────────────
    st.markdown("## Ejemplos de Comentarios con Categoría")
    _show_comment_examples_box(top10)


def _show_comment_examples_box(categories):
    """
    Muestra el cuadro amarillo informativo y los bloques de ejemplos
    de comentarios para las categorías recibidas (reutilizable).
    """
    st.markdown("""
    <style>
    @keyframes slideInFromLeft {
        0%   { opacity: 0; transform: translateX(-100px); }
        100% { opacity: 1; transform: translateX(0); }
    }
    .info-box-animated-analysis { animation: slideInFromLeft 0.8s ease-out; }
    .op3-header {
        display: flex; align-items: center; justify-content: space-between;
        padding: 12px 16px; background: #FFFFFF;
        border-radius: 8px 8px 0 0; border: 0.5px solid #E5E7EB; margin-top: 10px;
    }
    .op3-name  { font-size: 0.95rem; font-weight: bold; color: #0066B3; }
    .op3-count { font-size: 0.8rem; color: #0066B3; background: #FFFEF0;
                 padding: 2px 10px; border-radius: 12px; white-space: nowrap; }
    .op3-quotes {
        padding: 4px 16px 8px; border: 0.5px solid #E5E7EB;
        border-top: none; border-radius: 0 0 8px 8px;
        margin-bottom: 4px; background: #FFFFFF;
    }
    .op3-q {
        font-size: 0.85rem; color: #333; line-height: 1.6;
        padding: 8px 0; border-bottom: 0.5px solid #E5E7EB; font-style: italic;
    }
    .op3-q:last-child { border-bottom: none; padding-bottom: 0; }
    </style>

    <div class="info-box-animated-analysis" style="background: #FFFEF0;
                border-radius: 8px; padding: 1rem 1.5rem; margin-top: 1rem;
                border: 1px solid #F4E6A8; box-shadow: none;">
        <p style="color: #0066B3; margin: 0; font-size: 0.95rem; line-height: 1.6;">
            <strong>Tres comentarios por categoría:</strong> Esta sección muestra
            máximo 3 comentarios de cada categoría.
        </p>
    </div>
    """, unsafe_allow_html=True)

    svg_icon = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" '
        'viewBox="0 0 24 24" fill="none" stroke="#378ADD" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path stroke="none" d="M0 0h24v24H0z" fill="none"/>'
        '<path d="M4 21v-13a3 3 0 0 1 3 -3h10a3 3 0 0 1 3 3v6a3 3 0 0 1 -3 3h-9l-4 4"/>'
        '<line x1="12" y1="11" x2="12" y2="11.01"/>'
        '<line x1="8"  y1="11" x2="8"  y2="11.01"/>'
        '<line x1="16" y1="11" x2="16" y2="11.01"/>'
        '</svg>'
    )

    for cat in categories[:10]:
        if not cat.ejemplos:
            continue
        nombre_cap = cat.nombre.title()
        n = len(cat.ejemplos)
        label = "comentario" if n == 1 else "comentarios"
        quotes_html = "".join(
            f'<div class="op3-q">"{e}"</div>' for e in cat.ejemplos
        )
        st.markdown(
            f'<div class="op3-header">'
            f'<span class="op3-name" style="display:flex;align-items:center;gap:8px;">'
            f'{svg_icon}{nombre_cap}</span>'
            f'<span class="op3-count">{n} {label}</span>'
            f'</div>'
            f'<div class="op3-quotes">{quotes_html}</div>',
            unsafe_allow_html=True
        )


def _show_general_stats(df_all):
    """
    Muestra 3 cuadros adicionales de estadisticas en el reporte general:
      1. Encuestas por canal (PORTAL vs APP)
      2. Dias con mayor/menor satisfacción (oculto si hay un solo dia)
      3. Transaccion y Segmento con mayor/menor satisfacción
    """
    import pandas as pd

    if df_all is None or len(df_all) == 0:
        return

    # ── Estilos compartidos ───────────────────────────────────────────────────
    st.markdown("""
    <style>
    .gstat-box {
        background: #FFFFFF;
        border: 0.5px solid #E5E7EB;
        border-radius: 8px;
        padding: 1rem 1.25rem;
        margin-bottom: 1rem;
    }
    .gstat-title {
        font-size: 0.85rem;
        font-weight: bold;
        color: #0066B3;
        margin-bottom: 0.75rem;
        padding-bottom: 0.4rem;
        border-bottom: 1px solid #E5E7EB;
    }
    .gstat-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 6px 0;
        border-bottom: 0.5px solid #F3F4F6;
    }
    .gstat-row:last-child { border-bottom: none; }
    .gstat-label { font-size: 0.83rem; color: #555; }
    .gstat-badge {
        font-size: 0.8rem;
        font-weight: 500;
        color: #0066B3;
        background: #FFFEF0;
        border: 0.5px solid #F4E6A8;
        border-radius: 10px;
        padding: 2px 10px;
        white-space: nowrap;
    }
    .gstat-val { font-size: 0.88rem; font-weight: bold; color: #0066B3; }
    .gstat-sub { font-size: 0.75rem; color: #888; margin-left: 6px; }
    .gstat-up   { color: #16A34A; }
    .gstat-down { color: #DC2626; }
    </style>
    """, unsafe_allow_html=True)

    sat = lambda df: ((df['respuesta_num'] - 1) * 25).mean() if 'respuesta_num' in df.columns and len(df) > 0 else 0.0

    # ── Cuadro 1: PORTAL vs APP ───────────────────────────────────────────────
    if 'canal' in df_all.columns:
        df_portal = df_all[df_all['canal'] == 'PORTAL']
        df_app    = df_all[df_all['canal'] == 'APP']

        n_portal  = len(df_portal)
        n_app     = len(df_app)
        sat_p     = sat(df_portal)
        sat_a     = sat(df_app)
        total     = len(df_all)
        pct_p     = n_portal / total * 100 if total > 0 else 0
        pct_a     = n_app    / total * 100 if total > 0 else 0

        st.markdown(
            "<div class='gstat-box'>"
            "<div class='gstat-title'>Distribución por Canal</div>"

            "<div class='gstat-row'>"
            "<span class='gstat-label'><strong>Encuestas PORTAL</strong></span>"
            "<div style='display:flex;align-items:center;gap:8px;'>"
            f"<span class='gstat-val'>{n_portal:,} encuestas</span>"
            f"<span class='gstat-sub'>({pct_p:.1f}%)</span>"
            f"<span class='gstat-badge'>Satisf. {sat_p:.2f}/100</span>"
            "</div></div>"

            "<div class='gstat-row'>"
            "<span class='gstat-label'><strong>Encuestas APP</strong></span>"
            "<div style='display:flex;align-items:center;gap:8px;'>"
            f"<span class='gstat-val'>{n_app:,} encuestas</span>"
            f"<span class='gstat-sub'>({pct_a:.1f}%)</span>"
            f"<span class='gstat-badge'>Satisf. {sat_a:.2f}/100</span>"
            "</div></div>"
            "</div>",
            unsafe_allow_html=True
        )

    # ── Cuadro 2: Dias con mayor/menor satisfacción ───────────────────────────
    if 'fecha' in df_all.columns and 'respuesta_num' in df_all.columns:
        df_f = df_all.copy()
        df_f['_fecha_d'] = pd.to_datetime(df_f['fecha'], errors='coerce').dt.date
        fechas_unicas = df_f['_fecha_d'].dropna().nunique()

        if fechas_unicas > 1:
            # Calcular satisfaccion por dia (total, portal, app)
            def mejor_peor(df_sub, etiqueta):
                """Retorna (mejor_dia, mejor_sat, peor_dia, peor_sat) para un subconjunto."""
                agg = (
                    df_sub.groupby('_fecha_d')['respuesta_num']
                    .apply(lambda x: ((x - 1) * 25).mean())
                    .reset_index()
                )
                agg.columns = ['fecha', 'sat']
                agg = agg.dropna()
                if len(agg) == 0:
                    return None, None, None, None
                idx_max = agg['sat'].idxmax()
                idx_min = agg['sat'].idxmin()
                return (
                    agg.loc[idx_max, 'fecha'].strftime('%d/%m/%Y'),
                    agg.loc[idx_max, 'sat'],
                    agg.loc[idx_min, 'fecha'].strftime('%d/%m/%Y'),
                    agg.loc[idx_min, 'sat'],
                )

            m_tot, s_mt, p_tot, s_pt = mejor_peor(df_f, 'Total')

            filas_dias = ""

            # Total
            if m_tot:
                filas_dias += (
                    "<div class='gstat-row'>"
                    "<span class='gstat-label'><strong>Total</strong> &nbsp;&nbsp;"
                    f"<span class='gstat-up'>▲ {m_tot} ({s_mt:.2f}/100)</span>"
                    f"&nbsp;&nbsp;<span class='gstat-down'>▼ {p_tot} ({s_pt:.2f}/100)</span>"
                    "</span></div>"
                )

            # PORTAL
            if 'canal' in df_f.columns:
                df_fp = df_f[df_f['canal'] == 'PORTAL']
                df_fa = df_f[df_f['canal'] == 'APP']
                m_p, s_mp, p_p, s_pp = mejor_peor(df_fp, 'PORTAL')
                m_a, s_ma, p_a, s_pa = mejor_peor(df_fa, 'APP')

                if m_p:
                    filas_dias += (
                        "<div class='gstat-row'>"
                        "<span class='gstat-label'><strong>PORTAL</strong> &nbsp;&nbsp;"
                        f"<span class='gstat-up'>▲ {m_p} ({s_mp:.2f}/100)</span>"
                        f"&nbsp;&nbsp;<span class='gstat-down'>▼ {p_p} ({s_pp:.2f}/100)</span>"
                        "</span></div>"
                    )
                if m_a:
                    filas_dias += (
                        "<div class='gstat-row'>"
                        "<span class='gstat-label'><strong>APP</strong> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
                        f"<span class='gstat-up'>▲ {m_a} ({s_ma:.2f}/100)</span>"
                        f"&nbsp;&nbsp;<span class='gstat-down'>▼ {p_a} ({s_pa:.2f}/100)</span>"
                        "</span></div>"
                    )

            if filas_dias:
                st.markdown(
                    "<div class='gstat-box'>"
                    "<div class='gstat-title'>Días con Mayor y Menor Satisfacción "
                    "<span style='font-weight:normal;color:#888;font-size:0.78rem;'>"
                    "(▲ mayor &nbsp; ▼ menor)</span></div>"
                    + filas_dias +
                    "</div>",
                    unsafe_allow_html=True
                )

                # ── Botón toggle: Tabla de Satisfacción Total x Día ──────────
                key_dias = "report_show_tabla_dias"
                if key_dias not in st.session_state:
                    st.session_state[key_dias] = False

                label_dias = (
                    "Ocultar Tabla de Satisfacción Total x Dia"
                    if st.session_state[key_dias]
                    else "Añadir Tabla de Satisfacción Total x Dia"
                )
                if st.button(
                    label_dias,
                    key="btn_tabla_dias",
                    use_container_width=True,
                ):
                    st.session_state[key_dias] = not st.session_state[key_dias]
                    st.rerun()

                if st.session_state[key_dias]:
                    # Construir tabla igual que en home.py/_show_daily_satisfaction_table
                    daily_data = []
                    for fecha in sorted(df_f['_fecha_d'].dropna().unique()):
                        df_dia = df_f[df_f['_fecha_d'] == fecha]
                        df_p_dia = df_dia[df_dia['canal'] == 'PORTAL'] if 'canal' in df_dia.columns else df_dia.iloc[0:0]
                        df_a_dia = df_dia[df_dia['canal'] == 'APP']    if 'canal' in df_dia.columns else df_dia.iloc[0:0]
                        s_p = ((df_p_dia['respuesta_num'] - 1) * 25).mean() if len(df_p_dia) > 0 else 0.0
                        s_a = ((df_a_dia['respuesta_num'] - 1) * 25).mean() if len(df_a_dia) > 0 else 0.0
                        s_t = ((df_dia['respuesta_num'] - 1) * 25).mean()
                        daily_data.append({
                            'Fecha': fecha,
                            'Satisfacción PORTAL': f"{s_p:.2f}/100",
                            'Satisfacción APP':    f"{s_a:.2f}/100",
                            'Satisfacción Promedio Total': f"{s_t:.2f}/100",
                        })
                    st.dataframe(
                        pd.DataFrame(daily_data),
                        hide_index=True,
                        use_container_width=True,
                    )

    # ── Cuadro 3: Transaccion y Segmento mayor/menor satisfacción ────────────
    filas_rk = ""

    def ranking(df_sub, col):
        """Retorna (mejor_nombre, mejor_sat, mejor_n, peor_nombre, peor_sat, peor_n)."""
        if col not in df_sub.columns or 'respuesta_num' not in df_sub.columns:
            return None, None, None, None, None, None
        agg = (
            df_sub.groupby(col)
            .agg(sat=('respuesta_num', lambda x: ((x - 1) * 25).mean()),
                 n=('respuesta_num', 'count'))
            .reset_index()
        )
        agg = agg[agg['n'] >= 5]  # al menos 5 encuestas para ser representativo
        if len(agg) < 2:
            return None, None, None, None, None, None
        mejor = agg.loc[agg['sat'].idxmax()]
        peor  = agg.loc[agg['sat'].idxmin()]
        return (
            mejor[col], mejor['sat'], int(mejor['n']),
            peor[col],  peor['sat'],  int(peor['n']),
        )

    # Transaccion
    if 'modulo' in df_all.columns:
        bm, bms, bmn, wm, wms, wmn = ranking(df_all, 'modulo')
        if bm:
            filas_rk += (
                "<div class='gstat-row'>"
                "<span class='gstat-label' style='min-width:90px;'><strong>Transacción</strong></span>"
                "<div style='display:flex;gap:10px;flex-wrap:wrap;'>"
                f"<span class='gstat-up'>▲ <span class='gstat-badge'>{bm}</span> {bms:.2f}/100 ({bmn:,} enc.)</span>"
                f"<span class='gstat-down'>▼ <span class='gstat-badge'>{wm}</span> {wms:.2f}/100 ({wmn:,} enc.)</span>"
                "</div></div>"
            )

    # Segmento
    if 'segmentocliente' in df_all.columns:
        bs, bss, bsn, ws, wss, wsn = ranking(df_all, 'segmentocliente')
        if bs:
            filas_rk += (
                "<div class='gstat-row'>"
                "<span class='gstat-label' style='min-width:90px;'><strong>Segmento</strong></span>"
                "<div style='display:flex;gap:10px;flex-wrap:wrap;'>"
                f"<span class='gstat-up'>▲ <span class='gstat-badge'>{bs}</span> {bss:.2f}/100 ({bsn:,} enc.)</span>"
                f"<span class='gstat-down'>▼ <span class='gstat-badge'>{ws}</span> {wss:.2f}/100 ({wsn:,} enc.)</span>"
                "</div></div>"
            )

    if filas_rk:
        st.markdown(
            "<div class='gstat-box'>"
            "<div class='gstat-title'>Mayor y Menor Satisfacción por Transacción y Segmento "
            "<span style='font-weight:normal;color:#888;font-size:0.78rem;'>"
            "(▲ mayor &nbsp; ▼ menor)</span></div>"
            + filas_rk +
            "</div>",
            unsafe_allow_html=True
        )

        # ── Botones toggle: Tablas de resumen por Transaccion y Segmento ─────
        key_tx  = "report_show_tabla_transaccion"
        key_seg = "report_show_tabla_segmento"
        if key_tx  not in st.session_state: st.session_state[key_tx]  = False
        if key_seg not in st.session_state: st.session_state[key_seg] = False

        show_tx  = st.session_state[key_tx]
        show_seg = st.session_state[key_seg]

        # Fila de botones: si ambos están ocultos → dos botones lado a lado
        # Si uno ya está visible → solo queda el otro, expandido al ancho completo
        if not show_tx and not show_seg:
            col_tx, col_seg = st.columns(2)
            with col_tx:
                if st.button("Añadir Tabla de Resumen TRANSACCIÓN",
                             key="btn_tabla_tx", use_container_width=True):
                    st.session_state[key_tx] = True
                    st.rerun()
            with col_seg:
                if st.button("Añadir Tabla de Resumen SEGMENTO",
                             key="btn_tabla_seg", use_container_width=True):
                    st.session_state[key_seg] = True
                    st.rerun()

        elif show_tx and not show_seg:
            # Tabla de Transaccion visible — mostrar tabla y luego botón de Segmento ancho completo
            _show_resumen_dimension(df_all, 'modulo', 'Transacción')
            if st.button("Añadir Tabla de Resumen SEGMENTO",
                         key="btn_tabla_seg_solo", use_container_width=True):
                st.session_state[key_seg] = True
                st.rerun()
            if st.button("Ocultar Tabla de Resumen TRANSACCIÓN",
                         key="btn_ocultar_tx", use_container_width=False):
                st.session_state[key_tx] = False
                st.rerun()

        elif show_seg and not show_tx:
            # Tabla de Segmento visible — mostrar tabla y luego botón de Transaccion ancho completo
            _show_resumen_dimension(df_all, 'segmentocliente', 'Segmento')
            if st.button("Añadir Tabla de Resumen TRANSACCIÓN",
                         key="btn_tabla_tx_solo", use_container_width=True):
                st.session_state[key_tx] = True
                st.rerun()
            if st.button("Ocultar Tabla de Resumen SEGMENTO",
                         key="btn_ocultar_seg", use_container_width=False):
                st.session_state[key_seg] = False
                st.rerun()

        else:
            # Ambas tablas visibles — mostrar las dos y dos botones de ocultar
            _show_resumen_dimension(df_all, 'modulo', 'Transacción')
            _show_resumen_dimension(df_all, 'segmentocliente', 'Segmento')
            col_o1, col_o2 = st.columns(2)
            with col_o1:
                if st.button("Ocultar Tabla TRANSACCIÓN",
                             key="btn_ocultar_tx2", use_container_width=True):
                    st.session_state[key_tx] = False
                    st.rerun()
            with col_o2:
                if st.button("Ocultar Tabla SEGMENTO",
                             key="btn_ocultar_seg2", use_container_width=True):
                    st.session_state[key_seg] = False
                    st.rerun()

    st.markdown("<div style='margin-bottom:0.5rem;'></div>", unsafe_allow_html=True)


def _show_filtered_stats(df_all, filtro_tipo, filtro_valor):
    """
    Muestra cuadros adicionales de estadisticas en el reporte filtrado.

    Cuadro 1 — Distribucion por canal/dimension complementaria:
      - filtro por Transaccion o Segmento → Distribución por Canal (PORTAL vs APP)
      - filtro por Canal → Distribución por Transacción + Distribución por Segmento

    Cuadro 2 — Dias con mayor/menor satisfacción (oculto si hay un solo dia)
               Con boton toggle para mostrar la tabla completa.

    Cuadro 3 — Mayor/menor satisfaccion por las dimensiones NO usadas en el filtro:
      - filtro por Transaccion → Mayor/Menor por Segmento y Canal
      - filtro por Segmento    → Mayor/Menor por Transaccion y Canal
      - filtro por Canal       → Mayor/Menor por Transaccion y Segmento
               Con botones toggle para mostrar tablas de resumen por cada dimension.
    """
    import pandas as pd

    if df_all is None or len(df_all) == 0:
        return

    # Filtrar df al valor seleccionado
    if filtro_tipo and filtro_valor and filtro_tipo in df_all.columns:
        df = df_all[df_all[filtro_tipo] == filtro_valor].copy()
    else:
        return

    if len(df) == 0:
        return

    # Prefijo unico para las keys de session_state de este filtro
    # (evita colisiones si el usuario cambia de modulo sin recargar)
    sfx = f"{filtro_tipo}_{filtro_valor}".replace(' ', '_').replace('/', '_')

    sat = lambda d: ((d['respuesta_num'] - 1) * 25).mean() if 'respuesta_num' in d.columns and len(d) > 0 else 0.0

    # Estilos — reusan las mismas clases gstat que _show_general_stats
    st.markdown("""
    <style>
    .gstat-box  { background:#FFFFFF; border:0.5px solid #E5E7EB; border-radius:8px;
                  padding:1rem 1.25rem; margin-bottom:1rem; }
    .gstat-title{ font-size:0.85rem; font-weight:bold; color:#0066B3;
                  margin-bottom:0.75rem; padding-bottom:0.4rem; border-bottom:1px solid #E5E7EB; }
    .gstat-row  { display:flex; align-items:center; justify-content:space-between;
                  padding:6px 0; border-bottom:0.5px solid #F3F4F6; }
    .gstat-row:last-child { border-bottom:none; }
    .gstat-label{ font-size:0.83rem; color:#555; }
    .gstat-badge{ font-size:0.8rem; font-weight:500; color:#0066B3; background:#FFFEF0;
                  border:0.5px solid #F4E6A8; border-radius:10px; padding:2px 10px; white-space:nowrap; }
    .gstat-val  { font-size:0.88rem; font-weight:bold; color:#0066B3; }
    .gstat-sub  { font-size:0.75rem; color:#888; margin-left:6px; }
    .gstat-up   { color:#16A34A; }
    .gstat-down { color:#DC2626; }
    </style>
    """, unsafe_allow_html=True)

    total = len(df)

    # ── Helpers internos ─────────────────────────────────────────────────────

    def _canal_fila(df_sub, nombre):
        n = len(df_sub)
        pct = n / total * 100 if total > 0 else 0
        s = sat(df_sub)
        return (
            f"<div class='gstat-row'>"
            f"<span class='gstat-label'><strong>{nombre}</strong></span>"
            f"<div style='display:flex;align-items:center;gap:8px;'>"
            f"<span class='gstat-val'>{n:,} encuestas</span>"
            f"<span class='gstat-sub'>({pct:.1f}%)</span>"
            f"<span class='gstat-badge'>Satisf. {s:.2f}/100</span>"
            f"</div></div>"
        )

    def _dim_filas(df_sub, col, titulo_cuadro):
        """Genera un cuadro gstat con distribucion de una dimension."""
        if col not in df_sub.columns:
            return
        valores = sorted(df_sub[col].dropna().unique())
        filas = ""
        for v in valores:
            sub = df_sub[df_sub[col] == v]
            n = len(sub)
            pct = n / total * 100 if total > 0 else 0
            s = sat(sub)
            filas += (
                f"<div class='gstat-row'>"
                f"<span class='gstat-label'><strong>{v}</strong></span>"
                f"<div style='display:flex;align-items:center;gap:8px;'>"
                f"<span class='gstat-val'>{n:,} encuestas</span>"
                f"<span class='gstat-sub'>({pct:.1f}%)</span>"
                f"<span class='gstat-badge'>Satisf. {s:.2f}/100</span>"
                f"</div></div>"
            )
        if filas:
            st.markdown(
                f"<div class='gstat-box'>"
                f"<div class='gstat-title'>{titulo_cuadro}</div>"
                + filas +
                "</div>",
                unsafe_allow_html=True
            )

    def _ranking(df_sub, col):
        if col not in df_sub.columns or 'respuesta_num' not in df_sub.columns:
            return None, None, None, None, None, None
        agg = (
            df_sub.groupby(col)
            .agg(sat=('respuesta_num', lambda x: ((x - 1) * 25).mean()),
                 n=('respuesta_num', 'count'))
            .reset_index()
        )
        agg = agg[agg['n'] >= 5]
        if len(agg) < 2:
            return None, None, None, None, None, None
        mejor = agg.loc[agg['sat'].idxmax()]
        peor  = agg.loc[agg['sat'].idxmin()]
        return (
            mejor[col], mejor['sat'], int(mejor['n']),
            peor[col],  peor['sat'],  int(peor['n']),
        )

    # ── Cuadro 1: Distribucion ───────────────────────────────────────────────

    if filtro_tipo in ('modulo', 'segmentocliente'):
        # Distribución por Canal (PORTAL / APP)
        if 'canal' in df.columns:
            df_p = df[df['canal'] == 'PORTAL']
            df_a = df[df['canal'] == 'APP']
            st.markdown(
                "<div class='gstat-box'>"
                "<div class='gstat-title'>Distribución por Canal</div>"
                + _canal_fila(df_p, 'Encuestas PORTAL')
                + _canal_fila(df_a, 'Encuestas APP')
                + "</div>",
                unsafe_allow_html=True
            )

    elif filtro_tipo == 'canal':
        # Distribución por Transacción y por Segmento
        _dim_filas(df, 'modulo', 'Distribución por Transacción')
        _dim_filas(df, 'segmentocliente', 'Distribución por Segmento')

    # ── Cuadro 2: Dias con mayor/menor satisfacción ──────────────────────────

    if 'fecha' in df.columns and 'respuesta_num' in df.columns:
        df['_fecha_d'] = pd.to_datetime(df['fecha'], errors='coerce').dt.date
        fechas_unicas = df['_fecha_d'].dropna().nunique()

        if fechas_unicas > 1:

            def _mejor_peor(df_sub):
                agg = (
                    df_sub.groupby('_fecha_d')['respuesta_num']
                    .apply(lambda x: ((x - 1) * 25).mean())
                    .reset_index()
                )
                agg.columns = ['fecha', 'sat']
                agg = agg.dropna()
                if len(agg) == 0:
                    return None, None, None, None
                return (
                    agg.loc[agg['sat'].idxmax(), 'fecha'].strftime('%d/%m/%Y'),
                    agg.loc[agg['sat'].idxmax(), 'sat'],
                    agg.loc[agg['sat'].idxmin(), 'fecha'].strftime('%d/%m/%Y'),
                    agg.loc[agg['sat'].idxmin(), 'sat'],
                )

            filas_dias = ""
            m_tot, s_mt, p_tot, s_pt = _mejor_peor(df)
            if m_tot:
                filas_dias += (
                    "<div class='gstat-row'><span class='gstat-label'>"
                    f"<strong>Total</strong> &nbsp;&nbsp;"
                    f"<span class='gstat-up'>▲ {m_tot} ({s_mt:.2f}/100)</span>"
                    f"&nbsp;&nbsp;<span class='gstat-down'>▼ {p_tot} ({s_pt:.2f}/100)</span>"
                    "</span></div>"
                )

            if 'canal' in df.columns:
                for canal_nombre in ['PORTAL', 'APP']:
                    df_c = df[df['canal'] == canal_nombre]
                    m, sm, p, sp = _mejor_peor(df_c)
                    if m:
                        pad = '&nbsp;&nbsp;' if canal_nombre == 'PORTAL' else '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;'
                        filas_dias += (
                            f"<div class='gstat-row'><span class='gstat-label'>"
                            f"<strong>{canal_nombre}</strong>{pad}"
                            f"<span class='gstat-up'>▲ {m} ({sm:.2f}/100)</span>"
                            f"&nbsp;&nbsp;<span class='gstat-down'>▼ {p} ({sp:.2f}/100)</span>"
                            "</span></div>"
                        )

            if filas_dias:
                st.markdown(
                    "<div class='gstat-box'>"
                    "<div class='gstat-title'>Días con Mayor y Menor Satisfacción "
                    "<span style='font-weight:normal;color:#888;font-size:0.78rem;'>"
                    "(▲ mayor &nbsp; ▼ menor)</span></div>"
                    + filas_dias + "</div>",
                    unsafe_allow_html=True
                )

                # Botón toggle tabla de días
                key_dias = f"report_show_tabla_dias_{sfx}"
                if key_dias not in st.session_state:
                    st.session_state[key_dias] = False

                label_btn = (
                    "Ocultar Tabla de Satisfacción Total x Dia"
                    if st.session_state[key_dias]
                    else "Añadir Tabla de Satisfacción Total x Dia"
                )
                if st.button(label_btn, key=f"btn_dias_{sfx}", use_container_width=True):
                    st.session_state[key_dias] = not st.session_state[key_dias]
                    st.rerun()

                if st.session_state[key_dias]:
                    daily_data = []
                    for fecha in sorted(df['_fecha_d'].dropna().unique()):
                        df_dia = df[df['_fecha_d'] == fecha]
                        df_p_d = df_dia[df_dia['canal'] == 'PORTAL'] if 'canal' in df_dia.columns else df_dia.iloc[0:0]
                        df_a_d = df_dia[df_dia['canal'] == 'APP']    if 'canal' in df_dia.columns else df_dia.iloc[0:0]
                        s_p = ((df_p_d['respuesta_num'] - 1) * 25).mean() if len(df_p_d) > 0 else 0.0
                        s_a = ((df_a_d['respuesta_num'] - 1) * 25).mean() if len(df_a_d) > 0 else 0.0
                        s_t = ((df_dia['respuesta_num'] - 1) * 25).mean()
                        daily_data.append({
                            'Fecha': fecha,
                            'Satisfacción PORTAL': f"{s_p:.2f}/100",
                            'Satisfacción APP':    f"{s_a:.2f}/100",
                            'Satisfacción Promedio Total': f"{s_t:.2f}/100",
                        })
                    st.dataframe(
                        pd.DataFrame(daily_data),
                        hide_index=True,
                        use_container_width=True,
                    )

    # ── Cuadro 3: Mayor/menor por dimensiones complementarias ────────────────

    # Dimensiones a mostrar según el tipo de filtro
    dims_complementarias = {
        'modulo':           [('segmentocliente', 'Segmento'), ('canal', 'Canal')],
        'segmentocliente':  [('modulo', 'Transacción'),       ('canal', 'Canal')],
        'canal':            [('modulo', 'Transacción'),       ('segmentocliente', 'Segmento')],
    }
    dims = dims_complementarias.get(filtro_tipo, [])

    filas_rk = ""
    dims_con_datos = []  # para saber qué botones de tabla mostrar

    for col_dim, label_dim in dims:
        bv, bvs, bvn, wv, wvs, wvn = _ranking(df, col_dim)
        if bv:
            filas_rk += (
                "<div class='gstat-row'>"
                f"<span class='gstat-label' style='min-width:90px;'><strong>{label_dim}</strong></span>"
                "<div style='display:flex;gap:10px;flex-wrap:wrap;'>"
                f"<span class='gstat-up'>▲ <span class='gstat-badge'>{bv}</span> {bvs:.2f}/100 ({bvn:,} enc.)</span>"
                f"<span class='gstat-down'>▼ <span class='gstat-badge'>{wv}</span> {wvs:.2f}/100 ({wvn:,} enc.)</span>"
                "</div></div>"
            )
            dims_con_datos.append((col_dim, label_dim))

    if filas_rk:
        dims_str = ' y '.join(l for _, l in dims_con_datos)
        st.markdown(
            "<div class='gstat-box'>"
            f"<div class='gstat-title'>Mayor y Menor Satisfacción por {dims_str} "
            "<span style='font-weight:normal;color:#888;font-size:0.78rem;'>"
            "(▲ mayor &nbsp; ▼ menor)</span></div>"
            + filas_rk + "</div>",
            unsafe_allow_html=True
        )

        # Botones toggle de tabla para cada dimension complementaria
        # (misma lógica de 4 estados que en _show_general_stats)
        keys_dim = {
            col_dim: f"report_show_tabla_{sfx}_{col_dim}"
            for col_dim, _ in dims_con_datos
        }
        for k in keys_dim.values():
            if k not in st.session_state:
                st.session_state[k] = False

        states = {col_dim: st.session_state[keys_dim[col_dim]] for col_dim, _ in dims_con_datos}

        # Separar dims activas e inactivas
        activas   = [(c, l) for c, l in dims_con_datos if states[c]]
        inactivas = [(c, l) for c, l in dims_con_datos if not states[c]]

        # Mostrar tablas de dims activas
        for col_dim, label_dim in activas:
            _show_resumen_dimension(df, col_dim, label_dim)

        # Botones para dims inactivas
        if len(inactivas) == 2:
            col_a, col_b = st.columns(2)
            btns = [col_a, col_b]
            for i, (col_dim, label_dim) in enumerate(inactivas):
                with btns[i]:
                    if st.button(
                        f"Añadir Tabla de Resumen {label_dim.upper()}",
                        key=f"btn_tabla_{sfx}_{col_dim}",
                        use_container_width=True,
                    ):
                        st.session_state[keys_dim[col_dim]] = True
                        st.rerun()
        elif len(inactivas) == 1:
            col_dim, label_dim = inactivas[0]
            if st.button(
                f"Añadir Tabla de Resumen {label_dim.upper()}",
                key=f"btn_tabla_{sfx}_{col_dim}_solo",
                use_container_width=True,
            ):
                st.session_state[keys_dim[col_dim]] = True
                st.rerun()

        # Botones para ocultar dims activas (tamaño normal, sin ancho completo)
        for col_dim, label_dim in activas:
            if st.button(
                f"Ocultar Tabla de Resumen {label_dim}",
                key=f"btn_ocultar_{sfx}_{col_dim}",
            ):
                st.session_state[keys_dim[col_dim]] = False
                st.rerun()

    st.markdown("<div style='margin-bottom:0.5rem;'></div>", unsafe_allow_html=True)


def _show_resumen_dimension(df_all, col, label):
    """
    Muestra la tabla de resumen por dimension (Transaccion o Segmento),
    identica a la tabla de 'Resumen por dimension' de Categorizacion.
    """
    import pandas as pd

    if col not in df_all.columns or 'respuesta_num' not in df_all.columns:
        return

    st.markdown(f"**Tabla de Resumen por {label}**")

    # Marcar filas con comentario real (no nulo, no vacío)
    df_all = df_all.copy()
    if 'comentario' in df_all.columns:
        df_all['_tiene_comentario'] = (
            df_all['comentario'].notna() &
            (df_all['comentario'].str.strip() != '')
        )
    else:
        df_all['_tiene_comentario'] = False

    agg = (
        df_all.groupby(col)
        .agg(
            total_encuestas=('respuesta_num', 'count'),
            con_comentarios=('_tiene_comentario', 'sum'),
            satisfaccion_promedio=('respuesta_num', lambda x: ((x - 1) * 25).mean()),
        )
        .reset_index()
        .rename(columns={
            col:                    label,
            'total_encuestas':      'Total Encuestas',
            'con_comentarios':      'Encuestas con Comentarios',
            'satisfaccion_promedio':'Satisfacción Promedio',
        })
        .sort_values('Satisfacción Promedio', ascending=False)
    )
    agg['Satisfacción Promedio']       = agg['Satisfacción Promedio'].map('{:.2f}/100'.format)
    agg['Total Encuestas']             = agg['Total Encuestas'].map('{:,}'.format)
    agg['Encuestas con Comentarios']   = agg['Encuestas con Comentarios'].astype(int).map('{:,}'.format)

    st.dataframe(agg, hide_index=True, use_container_width=True)


def _display_summary(summary, filtro_tipo: str = None, filter_value: str = None):
    """
    Muestra el resumen ejecutivo con expanders.
    """
    st.markdown("## Resumen del Análisis")

    st.markdown("""
    <style>
    [data-testid="stExpander"] summary p {
        font-weight: bold !important;
        color: #0066B3 !important;
    }
    [data-testid="stExpander"] {
        background-color: #FFFFFF;
        border: 0.5px solid #E5E7EB;
        border-radius: 8px;
    }
    [data-testid="stExpander"] summary {
        background-color: #FFFFFF;
        border-radius: 8px;
    }
    [data-testid="stExpander"] [data-testid="stExpanderDetails"] {
        background-color: #FFFFFF;
    }
    </style>
    """, unsafe_allow_html=True)
    
    with st.expander("Diagnóstico General", expanded=True):
        st.markdown(summary.diagnostico, unsafe_allow_html=True)
    
    with st.expander("Análisis de Impacto", expanded=True):
        st.markdown(summary.impacto, unsafe_allow_html=True)
    
    with st.expander("Temas Más Comentados", expanded=True):
        st.markdown(summary.temas, unsafe_allow_html=True)
    
    if summary.has_recommendations() or summary.has_user_story():
        st.markdown("## Conclusiones")
        
        if summary.has_recommendations():
            with st.expander("Recomendaciones", expanded=True):
                st.markdown(summary.recomendaciones, unsafe_allow_html=True)
        
        # Plan de Accion: solo cuando el filtro es por Transaccion (modulo)
        if summary.has_user_story() and filtro_tipo == "modulo" and filter_value:
            with st.expander("Plan de Acción", expanded=False):
                _show_plan_accion(filter_value)


def _show_plan_accion(modulo_nombre: str):
    """
    Muestra el Plan de Accion para un modulo especifico usando exactamente
    el mismo formato de tarjetas que la seccion '¿Como lo hacemos?' de Simulacion.
    Requiere que cluster_result este disponible en session_state.
    """
    import re as _re

    if "cluster_result" not in st.session_state or st.session_state.cluster_result is None:
        st.info("No hay datos de categorización disponibles para generar el Plan de Acción.")
        return

    df_clustered = st.session_state.cluster_result.df

    if "cluster_label" not in df_clustered.columns or "modulo" not in df_clustered.columns:
        st.info("No hay datos de categorización disponibles para generar el Plan de Acción.")
        return

    # Importar la misma función que usa Simulación
    try:
        from src.analysis.simulation.module_recommendations import get_module_recommendation
    except ImportError as e:
        st.warning(f"No se pudo cargar el módulo de recomendaciones: {e}")
        return

    df_modulo = df_clustered[df_clustered["modulo"] == modulo_nombre]
    if len(df_modulo) == 0:
        st.info(f"No hay comentarios categorizados para el módulo '{modulo_nombre}'.")
        return

    rec = get_module_recommendation(df_modulo, modulo_nombre)

    # Mismo CSS que en _show_how_to_improve de simulation.py
    st.markdown("""
    <style>
    .how-card {
        background: #FFFFFF;
        border: 0.5px solid #E5E7EB;
        border-radius: 8px;
        padding: 0.85rem 1.1rem;
        margin-bottom: 0.6rem;
        border-left: 4px solid;
    }
    .how-card-rojo    { border-left-color: #DC2626; }
    .how-card-rojo    .how-card-modulo { color: #DC2626; }
    .how-card-amarillo { border-left-color: #D97706; }
    .how-card-amarillo .how-card-modulo { color: #D97706; }
    .how-card-ninguno { border-left-color: #16A34A; }
    .how-card-ninguno .how-card-modulo { color: #16A34A; }
    .how-card-modulo {
        font-size: 0.85rem;
        font-weight: bold;
        margin-bottom: 4px;
    }
    .how-card-texto {
        font-size: 0.85rem;
        color: #333;
        line-height: 1.55;
    }
    .how-card-texto strong { color: #0066B3; }
    </style>
    """, unsafe_allow_html=True)

    # Convertir **texto** markdown a <strong> igual que en simulation.py
    def md_to_html(text):
        return _re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text) if text else ""

    texto_principal  = md_to_html(rec.texto_principal)
    texto_secundario = md_to_html(rec.texto_secundario) if rec.texto_secundario else None

    if rec.nivel_principal == "rojo":
        st.markdown(
            f"<div class='how-card how-card-rojo'>"
            f"<div class='how-card-modulo'>Punto de dolor principal</div>"
            f"<div class='how-card-texto'>{texto_principal}</div>"
            f"</div>",
            unsafe_allow_html=True
        )
        if texto_secundario:
            st.markdown(
                f"<div class='how-card how-card-amarillo'>"
                f"<div class='how-card-modulo'>Oportunidad de mejora</div>"
                f"<div class='how-card-texto'>{texto_secundario}</div>"
                f"</div>",
                unsafe_allow_html=True
            )
    elif rec.nivel_principal == "amarillo":
        st.markdown(
            f"<div class='how-card how-card-amarillo'>"
            f"<div class='how-card-modulo'>Oportunidad de mejora</div>"
            f"<div class='how-card-texto'>{texto_principal}</div>"
            f"</div>",
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            f"<div class='how-card how-card-ninguno'>"
            f"<div class='how-card-modulo'>Mantener</div>"
            f"<div class='how-card-texto'>{texto_principal}</div>"
            f"</div>",
            unsafe_allow_html=True
        )