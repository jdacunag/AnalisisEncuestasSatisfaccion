import streamlit as st
import pandas as pd


def render():
    """
    Renderiza la página de Categorización con tablas sintetizadas.
    """
    # CSS para header fijo
    st.markdown("""
    <style>
    .sticky-header-cat {
        position: fixed;
        top: 0;
        left: 300px;
        right: 0;
        z-index: 999;
        background: white;
        padding: 1.2rem 2rem 0.8rem 2rem;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        border-bottom: 1px solid #E5E7EB;
    }
    .sticky-header-cat h1 {
        color: black;
        font-weight: 700;
        font-size: 2.5rem;
        margin: 0 0 0.6rem 0;
        padding: 0;
    }
    .header-metrics {
        display: flex;
        gap: 2rem;
        justify-content: center;
    }
    .header-metric-item {
        text-align: center;
        font-size: 2.5rem;
    }
    .header-metric-label {
        font-size: 0.9rem !important;
        color: #666;
        margin: 0;
    }
    .header-metric-value {
        font-size: 2.5rem;
        font-weight: bold;
        color: #0066B3;
        margin: 0;
    }
    .header-spacer-cat {
        height: 160px;
    }

    /* Expanders (¿Qué SEGMENTOS/CANALES/TRANSACCIONES afectan más?) con fondo blanco */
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

    # Verificar que haya análisis completado
    if not st.session_state.processing_done:
        st.warning("Primero debes cargar un archivo CSV y ejecutar el análisis en la página de Inicio.")
        return

    # Obtener datos del clustering
    df = st.session_state.cluster_result.df

    if 'cluster_label' not in df.columns:
        st.error("Error: El análisis no contiene la columna 'cluster_label'.")
        return

    # Calcular métricas para el header
    import sys
    sys.path.insert(0, ".")
    from src.ingesta.csv_loader import SurveyCSVLoader, LoaderConfig

    config_full = LoaderConfig(only_with_comments=False)
    loader = SurveyCSVLoader(config=config_full)
    source = st.session_state.get("file_source")
    if source == "streamlit":
        result_full = loader.load_from_streamlit(st.session_state["uploaded_file"])
    else:
        result_full = loader.load(st.session_state["local_file_path"])

    if result_full.success:
        df_all = result_full.df
        total_encuestas = len(df_all)
        con_comentarios = result_full.rows_with_comment
        satisfaccion_promedio = ((df_all['respuesta_num'] - 1) * 25).mean() if 'respuesta_num' in df_all.columns else 0
    else:
        df_all = df.copy()
        total_encuestas = len(df)
        con_comentarios = len(df)
        satisfaccion_promedio = ((df['respuesta_num'] - 1) * 25).mean() if 'respuesta_num' in df.columns else 0

    # Renderizar header fijo con métricas
    st.markdown(f"""
    <div class="sticky-header-cat">
        <h1>Categorización de Comentarios de Encuestas de Satisfacción</h1>
        <div class="header-metrics">
            <div class="header-metric-item">
                <p class="header-metric-label">Total de encuestas</p>
                <p class="header-metric-value">{total_encuestas:,}</p>
            </div>
            <div class="header-metric-item">
                <p class="header-metric-label">Encuestas con comentarios</p>
                <p class="header-metric-value">{con_comentarios:,}</p>
            </div>
            <div class="header-metric-item">
                <p class="header-metric-label">Satisfacción promedio</p>
                <p class="header-metric-value">{satisfaccion_promedio:.2f}/100</p>
            </div>
        </div>
    </div>
    <div class="header-spacer-cat"></div>
    """, unsafe_allow_html=True)

    # ── TABLA DE RESUMEN POR DIMENSIÓN ────────────────────────────────────────
    col_titulo, col_btn = st.columns([5, 1])
    with col_titulo:
        st.markdown("## Resumen por dimensión")
    with col_btn:
        st.markdown(
            "<div style='display:flex;align-items:center;height:100%;padding-top:0.5rem;'>"
            "<a href='#categorizacion-por-modulo' style='"
            "display:flex;align-items:center;justify-content:center;gap:6px;"
            "background-color:#0066B3;color:white;text-decoration:none;"
            "font-weight:500;font-size:0.85rem;padding:0.4rem 0.75rem;"
            "border-radius:8px;height:38px;box-sizing:border-box;"
            "white-space:nowrap;width:100%;'>"
            "<svg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' "
            "fill='none' stroke='white' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
            "<path stroke='none' d='M0 0h24v24H0z' fill='none'/>"
            "<path d='M12 5l0 14'/>"
            "<path d='M18 13l-6 6'/>"
            "<path d='M6 13l6 6'/>"
            "</svg>"
            "Ver por Módulo"
            "</a></div>",
            unsafe_allow_html=True
        )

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
    .info-box-sim {
        animation: slideInFromLeft 0.8s ease-out;
    }
    </style>
    
    <div class="info-box-sim" style="background: #EBF5FB; 
                border-radius: 8px; 
                padding: 1rem 1.5rem; 
                margin-top: 1rem;
                margin-bottom: 0.5rem;
                border: 1px solid #AED6F1;
                box-shadow: none;">
        <p style="color: #0066B3; margin: 0; font-size: 0.9rem; line-height: 1.6;">
            <strong>Resumen de cada módulo:</strong> Acá podrás ver una tabla con cada módulo, su satisfacción promedio, cuanto aporta a la satisfacción total, número total de encuestas y total de encuestas con comentarios.
    """, unsafe_allow_html=True)

    col_filter_table, col_spacer = st.columns([1, 2])

    with col_filter_table:
        dimension_table = st.selectbox(
            "Agrupar por:",
            ["Transacción", "Segmento", "Canal"],
            index=0,
            key="dimension_table_filter"
        )

    dimension_map = {
        "Transacción": "modulo",
        "Segmento": "segmentocliente",
        "Canal": "canal"
    }

    dimension_col = dimension_map[dimension_table]

    if dimension_col in df_all.columns:
        tabla_resumen = _create_dimension_summary_table(df_all, df, dimension_col, dimension_table)

        if tabla_resumen is not None and len(tabla_resumen) > 0:
            col_config = {
                dimension_table: st.column_config.TextColumn(dimension_table, width="large"),
                "Satisfacción Promedio": st.column_config.TextColumn("Satisfacción Promedio", width="medium"),
                "Peso en Satisfacción Total": st.column_config.TextColumn("Peso en Satisfacción Total", width="medium"),
                "Total Encuestas": st.column_config.NumberColumn("Total Encuestas", width="small"),
                "Total Comentarios": st.column_config.NumberColumn("Total Comentarios", width="small"),
            }
            if dimension_col != 'canal':
                col_config["Satisfacción Promedio PORTAL"] = st.column_config.TextColumn("Satisfacción Promedio PORTAL", width="medium")
                col_config["Satisfacción Promedio APP"]    = st.column_config.TextColumn("Satisfacción Promedio APP", width="medium")

            st.dataframe(
                tabla_resumen,
                column_config=col_config,
                hide_index=True,
                use_container_width=True,
                height=(len(tabla_resumen) + 1) * 35 + 10
            )
            
            # ── DESPLEGABLES DE CRUCE DE DIMENSIONES ─────────────────────────
            st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)
            
            # Definir las dimensiones cruzadas según la dimensión principal
            cruces_map = {
                "Transacción": [("SEGMENTOS", "segmentocliente"), ("CANALES", "canal")],
                "Segmento":    [("TRANSACCIONES", "modulo"),        ("CANALES", "canal")],
                "Canal":       [("TRANSACCIONES", "modulo"),        ("SEGMENTOS", "segmentocliente")],
            }
            cruces = cruces_map[dimension_table]
            
            for cruce_nombre, cruce_col in cruces:
                titulo_exp = f"**¿Qué {cruce_nombre} afectan más?**"
                with st.expander(titulo_exp):
                    if cruce_col in df_all.columns:
                        grupos_principales = sorted(df_all[dimension_col].dropna().unique())

                        for grupo in grupos_principales:
                            df_grupo = df_all[df_all[dimension_col] == grupo]
                            sat_grupo = ((df_grupo['respuesta_num'] - 1) * 25).mean() if 'respuesta_num' in df_grupo.columns else 0

                            # Calcular satisfacción por cada valor del cruce dentro de este grupo
                            cruces_data = []
                            for cruce_val in sorted(df_grupo[cruce_col].dropna().unique()):
                                df_cruce = df_grupo[df_grupo[cruce_col] == cruce_val]
                                sat_cruce = ((df_cruce['respuesta_num'] - 1) * 25).mean() if 'respuesta_num' in df_cruce.columns else 0
                                n_enc = len(df_cruce)

                                # Obtener hasta 4 comentarios MALOS (menor calificación primero)
                                if 'comentario' in df_cruce.columns and 'respuesta_num' in df_cruce.columns:
                                    df_com = df_cruce[
                                        df_cruce['comentario'].notna() &
                                        (df_cruce['comentario'].str.strip() != '')
                                    ].sort_values('respuesta_num', ascending=True)
                                    ejemplos = df_com['comentario'].head(4).tolist()
                                else:
                                    ejemplos = []

                                cruces_data.append((cruce_val, sat_cruce, n_enc, ejemplos))

                            # Ordenar por satisfacción ascendente (más dolor primero)
                            cruces_data.sort(key=lambda x: x[1])

                            if not cruces_data:
                                continue

                            # Header del grupo
                            st.markdown(f"""
<div style="margin-top: 1rem; margin-bottom: 0.3rem;">
<span style="font-size: 0.95rem; font-weight: bold; color: #003057;">{grupo}</span>
<span style="font-size: 0.8rem; color: #888; margin-left: 8px;">Satisfacción general: {sat_grupo:.2f}/100</span>
</div>""", unsafe_allow_html=True)

                            for cruce_val, sat_cruce, n_enc, ejemplos in cruces_data:
                                # Color según qué tan bajo está
                                if sat_cruce < 75:
                                    color = "#ef4444"
                                elif sat_cruce < 85:
                                    color = "#f59e0b"
                                else:
                                    color = "#6b7280"

                                if ejemplos:
                                    ejemplos_html = ""
                                    for ej in ejemplos:
                                        ej_corto = ej[:100] + "..." if len(ej) > 100 else ej
                                        ejemplos_html += f'<div style="font-size:0.78rem;color:#555;margin-top:4px;">"{ej_corto}"</div>'
                                else:
                                    ejemplos_html = '<div style="font-size:0.78rem;color:#aaa;margin-top:4px;">Sin comentarios</div>'

                                st.markdown(f"""
<div style="display:flex;align-items:flex-start;justify-content:space-between;padding:8px 0;border-bottom:0.5px solid #E5E7EB;">
<div style="flex:1;">
<span style="font-size:0.88rem;color:#333;"><strong>{cruce_val}</strong></span>
<span style="font-size:0.75rem;color:#888;margin-left:8px;">{n_enc:,} encuestas</span>
{ejemplos_html}
</div>
<div style="text-align:right;min-width:70px;">
<span style="font-size:1rem;font-weight:500;color:{color};">{sat_cruce:.2f}/100</span>
</div>
</div>""", unsafe_allow_html=True)
                    else:
                        st.info(f"No hay datos de {cruce_nombre} disponibles.")

        else:
            st.info(f"No hay datos para agrupar por {dimension_table}")
    else:
        st.error(f"La columna '{dimension_col}' no existe en los datos.")

    st.markdown("---")

    # ── CATEGORIZACIÓN POR MÓDULO ─────────────────────────────────────────────
    st.markdown("<div id='categorizacion-por-modulo'></div>", unsafe_allow_html=True)
    st.markdown("<h2 id='categorizacion-por-modulo' style='margin-top:0;padding-top:0;'>Categorización por Módulo</h2>", unsafe_allow_html=True)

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
    .info-box-sim {
        animation: slideInFromLeft 0.8s ease-out;
    }
    </style>
    
    <div class="info-box-sim" style="background: #EBF5FB; 
                border-radius: 8px; 
                padding: 1rem 1.5rem; 
                margin-top: 1rem;
                margin-bottom: 0.5rem;
                border: 1px solid #AED6F1;
                box-shadow: none;">
        <p style="color: #0066B3; margin: 0; font-size: 0.9rem; line-height: 1.6;">
            <strong>Categorías agrupadas por etiquetas:</strong> En esta sección se pueden visualizar por cada módulo, una tabla con el nombre de la categoría, el peso porcentual de esa categoría, el número de comentarios asociados, la calificación promedio de la categoría y algunos ejemplos asociados
    """, unsafe_allow_html=True)

    st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.9rem; font-weight: bold; color: #0066B3;'>Filtrar por:</p>", unsafe_allow_html=True)

    col_tipo, col_valor = st.columns([1, 2])

    with col_tipo:
        tipo_filtro = st.selectbox(
            "Tipo de filtro",
            ["Transacción", "Segmento", "Canal"],
            label_visibility="collapsed"
        )

    with col_valor:
        columna_map = {
            "Transacción": "modulo",
            "Segmento": "segmentocliente",
            "Canal": "canal"
        }

        columna = columna_map[tipo_filtro]

        if columna not in df.columns:
            st.error(f"La columna '{columna}' no existe en los datos.")
            return

        valores = ["Todos"] + sorted(df[columna].dropna().unique().tolist())

        valor_seleccionado = st.selectbox(
            f"Selecciona {tipo_filtro.lower()}",
            valores,
            label_visibility="collapsed"
        )

    if valor_seleccionado == "Todos":
        _show_all_groups(df, df_all, columna, tipo_filtro)
    else:
        _show_single_group(df, df_all, columna, valor_seleccionado, tipo_filtro)


def _create_dimension_summary_table(df_all, df_with_comments, dimension_col, dimension_name):
    if dimension_col not in df_all.columns:
        return None

    grupos = df_all[dimension_col].dropna().unique()
    incluir_canal = dimension_col != 'canal' and 'canal' in df_all.columns

    rows = []
    for grupo in sorted(grupos):
        df_grupo_all = df_all[df_all[dimension_col] == grupo]
        df_grupo_comments = df_with_comments[df_with_comments[dimension_col] == grupo] if dimension_col in df_with_comments.columns else pd.DataFrame()

        total_encuestas = len(df_grupo_all)
        total_comentarios = len(df_grupo_comments)

        if 'respuesta_num' in df_grupo_all.columns:
            satisfaccion_grupo = ((df_grupo_all['respuesta_num'] - 1) * 25).mean()
        else:
            satisfaccion_grupo = 0

        peso_satisfaccion = (total_encuestas / len(df_all)) * 100 if len(df_all) > 0 else 0

        row = {
            dimension_name: grupo,
            "Satisfacción Promedio": f"{satisfaccion_grupo:.2f}/100",
            "Peso en Satisfacción Total": f"{peso_satisfaccion:.2f}%",
        }

        # Columnas PORTAL y APP solo para Transacción y Segmento
        if incluir_canal:
            df_portal = df_grupo_all[df_grupo_all['canal'] == 'PORTAL']
            df_app    = df_grupo_all[df_grupo_all['canal'] == 'APP']
            sat_portal = ((df_portal['respuesta_num'] - 1) * 25).mean() if len(df_portal) > 0 else 0.0
            sat_app    = ((df_app['respuesta_num'] - 1) * 25).mean()    if len(df_app)    > 0 else 0.0
            row["Satisfacción Promedio PORTAL"] = f"{sat_portal:.2f}/100"
            row["Satisfacción Promedio APP"]    = f"{sat_app:.2f}/100"

        row["Total Encuestas"]   = total_encuestas
        row["Total Comentarios"] = total_comentarios

        rows.append(row)

    tabla = pd.DataFrame(rows)
    tabla = tabla.sort_values('Total Encuestas', ascending=False).reset_index(drop=True)

    return tabla


def _get_group_satisfaction(df_all, columna, grupo):
    """
    Calcula la satisfacción promedio de un grupo usando la MISMA fórmula
    y la MISMA fuente de datos (df_all) que la tabla de "Resumen por dimensión",
    para que el número mostrado en "Categorización por Módulo" sea siempre
    idéntico al de esa tabla.

    Retorna None si no se puede calcular (columna ausente, grupo sin datos, etc.)
    """
    if df_all is None or columna not in df_all.columns or 'respuesta_num' not in df_all.columns:
        return None

    df_grupo_all = df_all[df_all[columna] == grupo]

    if len(df_grupo_all) == 0:
        return None

    return ((df_grupo_all['respuesta_num'] - 1) * 25).mean()


def _render_group_header(grupo, satisfaccion):
    """
    Renderiza el título del grupo junto con su satisfacción promedio,
    en el mismo azul (#0066B3) usado en el resto de la página.

    Ejemplo: "Adjuntar Incapacidades  -  Satisfacción Promedio: 87.50%"
    """
    if satisfaccion is not None:
        st.markdown(
            f"### {grupo} "
            f"<span style='color:#0066B3;'>- Satisfacción Promedio: {satisfaccion:.2f}/100</span>",
            unsafe_allow_html=True
        )
    else:
        st.markdown(f"### {grupo}")


def _show_all_groups(df, df_all, columna, tipo_filtro):
    grupos = sorted(df[columna].dropna().unique())

    for i, grupo in enumerate(grupos):
        df_grupo = df[df[columna] == grupo]

        satisfaccion = _get_group_satisfaction(df_all, columna, grupo)
        _render_group_header(grupo, satisfaccion)

        tabla_sintesis = _create_synthesis_table(df_grupo)

        st.dataframe(
            tabla_sintesis,
            column_config={
                "Categorización": st.column_config.TextColumn("Categorización", width="medium"),
                "Peso": st.column_config.TextColumn("Peso", width="small"),
                "Comentarios": st.column_config.NumberColumn("Comentarios", width="small"),
                "Calificación Promedio": st.column_config.TextColumn("Calificación Promedio", width="small"),
                "Ejemplo de Comentarios": st.column_config.TextColumn("Ejemplo de Comentarios", width="large"),
            },
            hide_index=True,
            use_container_width=True,
            height=(len(tabla_sintesis) + 1) * 35 + 10
        )

        if i < len(grupos) - 1:
            st.markdown("---")


def _show_single_group(df, df_all, columna, valor, tipo_filtro):
    df_grupo = df[df[columna] == valor]

    if len(df_grupo) == 0:
        st.warning(f"No hay comentarios para '{valor}'.")
        return

    satisfaccion = _get_group_satisfaction(df_all, columna, valor)
    _render_group_header(valor, satisfaccion)

    tabla_sintesis = _create_synthesis_table(df_grupo)

    st.markdown(f"**{len(df_grupo):,} comentarios analizados**")

    st.dataframe(
        tabla_sintesis,
        column_config={
            "Categorización": st.column_config.TextColumn("Categorización", width="medium"),
            "Peso": st.column_config.TextColumn("Peso", width="small"),
            "Comentarios": st.column_config.NumberColumn("Comentarios", width="small"),
            "Calificación Promedio": st.column_config.TextColumn("Calificación Promedio", width="small"),
            "Ejemplo de Comentarios": st.column_config.TextColumn("Ejemplo de Comentarios", width="large"),
        },
        hide_index=True,
        use_container_width=True,
        height=(len(tabla_sintesis) + 1) * 35 + 10
    )

    st.markdown("---")
    st.markdown("### Comentarios por Categoría")

    categorias = sorted(df_grupo['cluster_label'].unique())
    selected_category = st.selectbox(
        "Selecciona una categoría para ver comentarios",
        categorias
    )

    _show_category_comments(df_grupo, selected_category, tipo_filtro)


def _create_synthesis_table(df_grupo):
    cluster_counts = df_grupo['cluster_label'].value_counts()
    total = len(df_grupo)

    rows = []
    for cluster, count in cluster_counts.items():
        peso_pct = (count / total) * 100

        df_cat = df_grupo[df_grupo['cluster_label'] == cluster]

        if 'respuesta_num' in df_cat.columns:
            calif_promedio = df_cat['respuesta_num'].dropna().mean()
            calif_str = f"{calif_promedio:.2f}/5"
        else:
            calif_str = "N/A"

        if 'comentario' in df_cat.columns:
            ejemplos = (
                df_cat['comentario']
                .dropna()
                .str.strip()
                .replace("", None)
                .dropna()
                .head(3)
                .tolist()
            )
            ejemplos_str = " | ".join(f'"{e[:80]}..."' if len(e) > 80 else f'"{e}"' for e in ejemplos)
        else:
            ejemplos_str = ""

        rows.append({
            "Categorización": cluster,
            "Peso": f"{peso_pct:.2f}%",
            "Comentarios": count,
            "Calificación Promedio": calif_str,
            "Ejemplo de Comentarios": ejemplos_str
        })

    tabla = pd.DataFrame(rows)
    tabla = tabla.sort_values('Comentarios', ascending=False).reset_index(drop=True)

    return tabla


def _show_category_comments(df_grupo, categoria, tipo_filtro=None):
    df_categoria = df_grupo[df_grupo['cluster_label'] == categoria]

    st.markdown(f"**{len(df_categoria):,} comentarios en esta categoría**")

    # Determinar columnas complementarias según el filtro activo
    cols_extra = {
        'modulo':          [('modulo', 'Transacción'), ('segmentocliente', 'Segmento'), ('canal', 'Canal')],
        'segmentocliente': [('modulo', 'Transacción'), ('segmentocliente', 'Segmento'), ('canal', 'Canal')],
        'canal':           [('modulo', 'Transacción'), ('segmentocliente', 'Segmento'), ('canal', 'Canal')],
    }
    # Para cada tipo de filtro, excluir la columna que ya es el filtro principal
    excluir = {
        'modulo':          'modulo',
        'segmentocliente': 'segmentocliente',
        'canal':           'canal',
    }
    todas_cols = [('modulo', 'Transacción'), ('segmentocliente', 'Segmento'), ('canal', 'Canal')]
    col_excluir = excluir.get(tipo_filtro, None)
    cols_mostrar = [(c, l) for c, l in todas_cols if c != col_excluir]

    # CSS estilo reports_page opción 3
    st.markdown("""
    <style>
    .op3-header-cat {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 12px 16px;
        background: #F4F6FB;
        border-radius: 8px 8px 0 0;
        border: 0.5px solid #E5E7EB;
        margin-top: 10px;
    }
    .op3-name-cat {
        font-size: 0.95rem;
        font-weight: bold;
        color: #0066B3;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .op3-count-cat {
        font-size: 0.8rem;
        color: #185FA5;
        background: #E6F1FB;
        padding: 2px 10px;
        border-radius: 12px;
        white-space: nowrap;
    }
    .op3-quotes-cat {
        padding: 4px 16px 8px;
        border: 0.5px solid #E5E7EB;
        border-top: none;
        border-radius: 0 0 8px 8px;
        margin-bottom: 4px;
    }
    .op3-q-cat {
        font-size: 0.85rem;
        color: #333;
        line-height: 1.6;
        padding: 8px 0;
        border-bottom: 0.5px solid #E5E7EB;
        font-style: italic;
    }
    .op3-q-cat:last-child {
        border-bottom: none;
        padding-bottom: 0;
    }
    .op3-q-meta {
        font-size: 0.75rem;
        color: #0066B3;
        font-style: normal;
        margin-top: 2px;
    }
    .op3-q-badge {
        display: inline-block;
        background: #EBF5FB;
        border: 0.5px solid #AED6F1;
        border-radius: 8px;
        padding: 1px 8px;
        font-size: 0.72rem;
        color: #0066B3;
        margin-right: 4px;
    }
    </style>
    """, unsafe_allow_html=True)

    n = len(df_categoria)
    label = "comentario" if n == 1 else "comentarios"
    cat_title = categoria.title()

    st.markdown(f"""
<div class="op3-header-cat">
    <span class="op3-name-cat">
        <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#378ADD" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path stroke="none" d="M0 0h24v24H0z" fill="none"/>
            <path d="M4 21v-13a3 3 0 0 1 3 -3h10a3 3 0 0 1 3 3v6a3 3 0 0 1 -3 3h-9l-4 4"/>
            <line x1="12" y1="11" x2="12" y2="11.01"/>
            <line x1="8" y1="11" x2="8" y2="11.01"/>
            <line x1="16" y1="11" x2="16" y2="11.01"/>
        </svg>
        {cat_title}
    </span>
    <span class="op3-count-cat">{n} {label}</span>
</div>""", unsafe_allow_html=True)

    quotes_html = ""
    for _, row in df_categoria.iterrows():
        comentario = row.get('comentario', '')
        if not comentario or str(comentario).strip() == '':
            continue

        # Construir badges con las columnas complementarias
        badges = ""
        for col, label_col in cols_mostrar:
            val = row.get(col, None)
            if val and str(val).strip():
                badges += f"<span class='op3-q-badge'>{label_col}: {str(val).strip()}</span>"

        meta_html = f"<div class='op3-q-meta'>{badges}</div>" if badges else ""

        quotes_html += (
            f"<div class='op3-q-cat'>"
            f"\"{comentario}\""
            f"{meta_html}"
            f"</div>"
        )

    st.markdown(f'<div class="op3-quotes-cat">{quotes_html}</div>', unsafe_allow_html=True)