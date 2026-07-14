import streamlit as st
from pathlib import Path
import pandas as pd


def render():
    """
    Renderiza la página de inicio con carga de CSV y análisis.
    
    Se llama desde main.py cuando active_page == "🏠 Inicio"
    """
    # CSS personalizado para la barra de progreso y header fijo
    st.markdown("""
    <style>
    /* Cambiar color de la barra de progreso a #C8DB18 */
    .stProgress > div > div > div > div {
        background-color: #C8DB18 !important;
    }

    /* Texto encima de la barra de progreso en cursiva */
    [data-testid="stProgress"] p {
        font-style: italic !important;
    }
                
    /* Botón de descarga PDF */
    [data-testid="stDownloadButton"] > button {
        background: #E6FC19 !important;
        background-image: none !important;
        color: #0066B3 !important;
        border: none !important;
        font-weight: bold !important;
        font-size: 1rem !important;
    }
    [data-testid="stDownloadButton"] > button p {
        font-weight: bold !important;
        font-size: 1rem !important;
        color: #0066B3 !important;
    }
    [data-testid="stDownloadButton"] > button:hover {
        background: #d4ea16 !important;
        background-image: none !important;
        color: #0066B3 !important;
    }
            
    /* Header fijo con fondo blanco */
    .sticky-header {
        position: fixed;
        top: 0;
        left: 300px;
        right: 0;
        z-index: 999;
        background: white;
        padding: 2rem;
        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        border-bottom: 1px solid #E5E7EB;
    }
    
    .sticky-header h1 {
        color: black;
        font-weight: 700;
        font-size: 2.5rem;
        margin: 0;
        padding: 0;
    }
    
    /* Espaciado para que el contenido no quede tapado por el header */
    .header-spacer {
        height: 90px;
    }

    /* Expanders (Ver detalle por transacción) con fondo blanco */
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
    
    <div class="sticky-header">
        <h1>Análisis de Encuestas de Satisfacción</h1>
    </div>
    <div class="header-spacer"></div>
    """, unsafe_allow_html=True)

    # ── Métricas iniciales si hay análisis completo ───────────────────────────
    if st.session_state.processing_done:
        _show_initial_metrics()
        st.markdown("---")
        _show_comments_table()
        _show_daily_satisfaction_table()

    # ── Sección de carga de archivos ──────────────────────────────────────────
    st.markdown("### Cargar archivo de encuestas")

    tab_upload, tab_local = st.tabs(["Subir archivo", "Usar archivo en data/raw/"])

    # Tab 1: Subir desde interfaz
    with tab_upload:
        uploaded = st.file_uploader(
            "Arrastra o selecciona el CSV de encuestas",
            type=["csv"],
            help="Archivo exportado del portal de encuestas de PROTECCIÓN",
        )

        if uploaded:
            st.success(f"Archivo cargado: **{uploaded.name}** ({uploaded.size / 1024:.1f} KB)")
            st.session_state["uploaded_file"] = uploaded
            st.session_state["file_source"] = "streamlit"

    # Tab 2: Usar archivo en disco
    with tab_local:
        raw_path = Path("data/raw")
        csv_files = list(raw_path.glob("*.csv")) if raw_path.exists() else []

        if csv_files:
            col_select, col_button = st.columns([3, 1])
            
            with col_select:
                selected = st.selectbox(
                    "Selecciona un archivo de data/raw/",
                    options=[f.name for f in csv_files],
                )
            
            with col_button:
                st.markdown("<br>", unsafe_allow_html=True)
                usar_archivo = st.button("Usar este archivo", use_container_width=True)
            
            if usar_archivo:
                st.session_state["local_file_path"] = str(raw_path / selected)
                st.session_state["file_source"] = "local"
                st.success(f"Archivo seleccionado: **{selected}**")
        else:
            st.info("No hay archivos CSV en `data/raw/`. Sube uno en la pestaña anterior.")

    # ── Botón de inicio de análisis ───────────────────────────────────────────
    file_ready = (
        st.session_state.get("file_source") == "streamlit" and st.session_state.get("uploaded_file")
    ) or (
        st.session_state.get("file_source") == "local" and st.session_state.get("local_file_path")
    )

    if st.button("Iniciar análisis", type="primary", use_container_width=True, disabled=not file_ready):
        _run_analysis()
    
    if not file_ready:
        st.info("Primero carga un archivo CSV para habilitar el análisis.")
        
        st.markdown("""
        <style>
        @keyframes slideInFromLeft {
            0% { opacity: 0; transform: translateX(-100px); }
            100% { opacity: 1; transform: translateX(0); }
        }
        .info-box-animated { animation: slideInFromLeft 0.8s ease-out; }
        </style>
        
        <div class="info-box-animated" style="background: #FFFEF0; 
                    border-radius: 8px; padding: 1rem 1.5rem; margin-top: 1rem;
                    border: 1px solid #F4E6A8; box-shadow: none;">
            <p style="color: #0066B3; margin: 0; font-size: 0.95rem; line-height: 1.6;">
                <strong>Sube un archivo de encuestas:</strong> Para comenzar el análisis, sube un archivo CSV con las encuestas de satisfacción. 
                Puedes arrastrarlo directamente a la zona de carga o seleccionarlo desde tu computador.
            </p>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <style>
        @keyframes slideInFromLeft {
            0% { opacity: 0; transform: translateX(-100px); }
            100% { opacity: 1; transform: translateX(0); }
        }
        .info-box-animated-analysis { animation: slideInFromLeft 0.8s ease-out; }
        </style>
        
        <div class="info-box-animated-analysis" style="background: #FFFEF0; 
                    border-radius: 8px; padding: 1rem 1.5rem; margin-top: 1rem;
                    border: 1px solid #F4E6A8; box-shadow: none;">
            <p style="color: #0066B3; margin: 0; font-size: 0.95rem; line-height: 1.6;">
                <strong>Inicia el Análisis:</strong> El sistema procesará las encuestas, aplicará algoritmos de clustering para agrupar comentarios similares, 
                y generará automáticamente categorías con sus respectivos nombres descriptivos. Este proceso puede tomar algunos minutos dependiendo del tamaño del archivo.
            </p>
        </div>
        """, unsafe_allow_html=True)

    # ── Botón toggle: Consulta Splunk (oculto mientras corre el análisis) ──────
    if not st.session_state.get("analysis_running", False):
        st.markdown("""
        <style>
        div[data-testid="stButton"]:has(button[kind="secondary"]) > button {
            background: #E6FC19 !important;
            background-image: none !important;
            color: #0066B3 !important;
            border: none !important;
            font-weight: bold !important;
        }
        div[data-testid="stButton"]:has(button[kind="secondary"]) > button:hover {
            background: #d4ea16 !important;
            color: #0066B3 !important;
        }
        div[data-testid="stButton"]:has(button[kind="secondary"]) > button p {
            color: #0066B3 !important;
            font-weight: bold !important;
        }
        </style>
        """, unsafe_allow_html=True)

        if "show_splunk_query" not in st.session_state:
            st.session_state.show_splunk_query = False

        label_splunk = (
            "Ocultar Consulta de Splunk para Encuestas de Satisfacción"
            if st.session_state.show_splunk_query
            else "Mostrar Consulta de Splunk para Encuestas de Satisfacción"
        )

        if st.button(label_splunk, key="btn_splunk_query", use_container_width=True):
            st.session_state.show_splunk_query = not st.session_state.show_splunk_query
            st.rerun()

        if st.session_state.show_splunk_query:
            st.markdown("""
            <style>
            div[data-testid="stCode"] {
                border: 2px solid #0066B3 !important;
                border-radius: 8px !important;
            }
            </style>
            """, unsafe_allow_html=True)
            SPLUNK_QUERY = """|multisearch
 
[search index="idx_gestionarmicxn1" source="eventos_encuestas_portal_afiliados"
|rex field=segmentocliente "(?<segmentocliente>[^-]+)"
| rex field=canal "(?<canal>[^_]+)_(?<medio>[^_]+)_(?<certificado>[^_]+(?:_[^_]+)?)"
|eval canal = case( modulo ="APP/TRANSVERSAL", "APP",canal="Portal","PORTAL",canal="App","APP", isnotnull(canal),canal,isnull(canal), "PORTAL")]
 
[search
index=idx_prontocxn1 
|rename request.context.conversation_id as chat_id
| rename request.context.skills."main skill".user_defined.afiliadoid as idafiliado
| spath output=scaleV   response{}.context{}.retroalimentacion
| spath output=scaleN   response{}.context{}.skills{}."main skill"{}.user_defined{}.retroalimentacion
| spath output=comentarioV response{}.context{}.retroalimentacion_comentario
|spath output=comentarioN response{}.context{}.skills{}."main skill"{}.user_defined{}.retroalimentacion_comentario
|spath output=channelN request{}.context{}.skills{}."main skill"{}.user_defined{}.channelId
|spath output=channelV path=request.context.channelId
|spath output=segmentocliente path=request{}.context{}.skills{}."main skill".user_defined{}.descripcionSegmento
|spath output=nombrecliente path=request{}.context{}.skills{}."main skill".user_defined{}.datos_iniciales{}.consultaPersonaResponse{}.cuerpo{}.nombreCompleto
|eval respuesta=coalesce(scaleV, scaleN), canal=coalesce(channelN, channelV), comentario=coalesce(comentarioN, comentarioV)
|fields respuesta, nombrecliente, segmentocliente, idafiliado, comentario, canal
|eval pregunta="¿Cómo fue tu experiencia en nuestra conversación? *(De 1 a 5, siendo 5 la mayor calificación que me puedes dar 😀)*"
|rex field=idafiliado "(?<tipoidcliente>[^_]+)_(?<numeroidcliente>\\d+)"
|eval canal=if(canal="directline","PRONTO WEB","PRONTO WHATSAPP")
|eval modulo=canal, fecha=strftime(_time,"%Y-%m-%d %H:%M:%S .%Q")
|where isnotnull(comentario)
]
 
|search modulo="*"  NOT (modulo="nada" OR "PRONTO WEB" OR modulo="PRONTO WHATSAPP" OR "TRANSACCION CERTIFACIL" OR "TRANSACCION SEGUIMIENTO RETIRO DE CESANTIAS" OR "REALIZA SOLICITUD DE TRACKING AFILIADOS")
|search segmentocliente = "*"  AND canal = "*"
|table modulo, pregunta, respuesta, tipoidcliente, numeroidcliente, nombrecliente, segmentocliente, comentario, canal, fecha, medio, certificado
|where isnotnull(respuesta)
| where isnotnull(respuesta)
| eval respuesta_num = tonumber(respuesta)"""

            st.code(SPLUNK_QUERY, language="text")

    # ── Tabla de comentarios si hay análisis completo ─────────────────────────
    if st.session_state.processing_done:
        pass


def _show_initial_metrics():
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
        
        if 'respuesta_num' in df_all.columns:
            satisfaccion_promedio = ((df_all['respuesta_num'] - 1) * 25).mean()
            calificacion_promedio = df_all['respuesta_num'].mean()
            
            if 'canal' in df_all.columns:
                df_portal = df_all[df_all['canal'] == 'PORTAL']
                df_app = df_all[df_all['canal'] == 'APP']
                satisfaccion_portal = ((df_portal['respuesta_num'] - 1) * 25).mean() if len(df_portal) > 0 else 0
                satisfaccion_app = ((df_app['respuesta_num'] - 1) * 25).mean() if len(df_app) > 0 else 0
            else:
                satisfaccion_portal = 0
                satisfaccion_app = 0
        else:
            satisfaccion_promedio = 0
            calificacion_promedio = 0
            satisfaccion_portal = 0
            satisfaccion_app = 0
    else:
        df_con_comentarios = st.session_state.cluster_result.df
        total_encuestas = len(df_con_comentarios)
        con_comentarios = total_encuestas
        satisfaccion_promedio = ((df_con_comentarios['respuesta_num'] - 1) * 25).mean()
        calificacion_promedio = df_con_comentarios['respuesta_num'].mean()
        satisfaccion_portal = 0
        satisfaccion_app = 0
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(f"""
        <div style="text-align: center;">
            <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Total de encuestas</p>
            <p style="font-size: 2.5rem; font-weight: bold; color: #0066B3; margin: 0;">{total_encuestas:,}</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"""
        <div style="text-align: center;">
            <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Encuestas con comentarios</p>
            <p style="font-size: 2.5rem; font-weight: bold; color: #0066B3; margin: 0;">{con_comentarios:,}</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown(f"""
        <div style="text-align: center;">
            <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Satisfacción Promedio Total</p>
            <p style="font-size: 2.5rem; font-weight: bold; color: #0066B3; margin: 0;">{satisfaccion_promedio:.2f}/100</p>
        </div>
        """, unsafe_allow_html=True)
    
    col4, col5, col6 = st.columns(3)
    
    with col4:
        st.markdown(f"""
        <div style="text-align: center;">
            <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Satisfacción PORTAL</p>
            <p style="font-size: 2.5rem; font-weight: bold; color: #0066B3; margin: 0;">{satisfaccion_portal:.2f}/100</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col5:
        st.markdown(f"""
        <div style="text-align: center;">
            <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Satisfacción APP</p>
            <p style="font-size: 2.5rem; font-weight: bold; color: #0066B3; margin: 0;">{satisfaccion_app:.2f}/100</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col6:
        st.markdown(f"""
        <div style="text-align: center;">
            <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Calificación Promedio</p>
            <p style="font-size: 2.5rem; font-weight: bold; color: #0066B3; margin: 0;">{calificacion_promedio:.2f} / 5</p>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")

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
    
    <div class="info-box-sim" style="background: #FFFEF0; 
                border-radius: 8px; 
                padding: 1rem 1.5rem; 
                margin-top: 1rem;
                margin-bottom: 0.5rem;
                border: 1px solid #F4E6A8;
                box-shadow: none;">
        <p style="color: #0066B3; margin: 0; font-size: 0.9rem; line-height: 1.6;">
            <strong>Datos generales de las Encuestas:</strong> Aquí podrás encontrar los datos del análisis general, del PORTAL y la APP. También podrás visualizar la tabla con todas las encuestas con comentarios y la tabla de satisfacción por cada día.
    """, unsafe_allow_html=True)
    
    # ── Sección PORTAL ────────────────────────────────────────────────────────
    if result_full.success and 'canal' in df_all.columns:
        df_portal = df_all[df_all['canal'] == 'PORTAL']
        df_app = df_all[df_all['canal'] == 'APP']
        
        # Métricas PORTAL
        total_portal = len(df_portal)
        con_comentarios_portal = int((df_portal['comentario'].notna() & (df_portal['comentario'].str.strip() != '')).sum())
        sat_portal_val = ((df_portal['respuesta_num'] - 1) * 25).mean() if total_portal > 0 else 0
        cal_portal = df_portal['respuesta_num'].mean() if total_portal > 0 else 0
        peso_portal = (total_portal / len(df_all) * 100) if len(df_all) > 0 else 0
        
        # Métricas APP
        total_app = len(df_app)
        con_comentarios_app = int((df_app['comentario'].notna() & (df_app['comentario'].str.strip() != '')).sum())
        sat_app_val = ((df_app['respuesta_num'] - 1) * 25).mean() if total_app > 0 else 0
        cal_app = df_app['respuesta_num'].mean() if total_app > 0 else 0
        peso_app = (total_app / len(df_all) * 100) if len(df_all) > 0 else 0
        
        st.markdown("## Análisis de Encuestas de PORTAL")
        
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Total de Encuestas PORTAL</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{total_portal:,}</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Total Comentarios PORTAL</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{con_comentarios_portal:,}</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Satisfacción PORTAL</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{sat_portal_val:.2f}/100</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Calificación Promedio PORTAL</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{cal_portal:.2f} / 5</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col5:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Peso en Satisfacción Total</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{peso_portal:.2f}%</p>
            </div>
            """, unsafe_allow_html=True)
        
        # Expander con detalle por transacción PORTAL
        st.markdown("<div style='margin-top: 1.2rem;'></div>", unsafe_allow_html=True)
        with st.expander("**Ver detalles por transacción — PORTAL**"):
            if 'modulo' in df_portal.columns:
                modulos_portal = sorted(df_portal['modulo'].dropna().unique())
                filas_portal_html = []
                for modulo in modulos_portal:
                    df_mod = df_portal[df_portal['modulo'] == modulo]
                    n_enc = len(df_mod)
                    n_com = int((df_mod['comentario'].notna() & (df_mod['comentario'].str.strip() != '')).sum())
                    filas_portal_html.append(
                        "<div style='display:flex;align-items:center;justify-content:space-between;"
                        "padding:10px 16px;border-bottom:0.5px solid #E5E7EB;'>"
                        f"<span style='font-size:0.9rem;color:#333;'><strong>{modulo}</strong></span>"
                        "<div style='display:flex;gap:32px;'>"
                        f"<div style='text-align:right;'><div style='font-size:1.4rem;font-weight:500;color:#0066B3;'>{n_enc:,}</div><div style='font-size:0.75rem;color:#888;'>encuestas</div></div>"
                        f"<div style='text-align:right;'><div style='font-size:1.4rem;font-weight:500;color:#0066B3;'>{n_com:,}</div><div style='font-size:0.75rem;color:#888;'>con comentarios</div></div>"
                        "</div>"
                        "</div>"
                    )
                st.markdown(
                    "<div style='background:#FFFFFF;border:0.5px solid #E5E7EB;border-radius:8px;overflow:hidden;'>"
                    + "".join(filas_portal_html)
                    + "</div>",
                    unsafe_allow_html=True
                )
        
        st.markdown("---")
        
        st.markdown("## Análisis de Encuestas de APP")
        
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Total de Encuestas APP</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{total_app:,}</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Total Comentarios APP</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{con_comentarios_app:,}</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Satisfacción APP</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{sat_app_val:.2f}/100</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Calificación Promedio APP</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{cal_app:.2f} / 5</p>
            </div>
            """, unsafe_allow_html=True)
        
        with col5:
            st.markdown(f"""
            <div style="text-align: center;">
                <p style="font-size: 0.9rem; color: #666; margin-bottom: 0.5rem;">Peso en Satisfacción Total</p>
                <p style="font-size: 2rem; font-weight: bold; color: #0066B3; margin: 0;">{peso_app:.2f}%</p>
            </div>
            """, unsafe_allow_html=True)
        
        # Expander con detalle por transacción APP
        st.markdown("<div style='margin-top: 1.2rem;'></div>", unsafe_allow_html=True)
        with st.expander("**Ver detalles por transacción — APP**"):
            if 'modulo' in df_app.columns:
                modulos_app = sorted(df_app['modulo'].dropna().unique())
                filas_app_html = []
                for modulo in modulos_app:
                    df_mod = df_app[df_app['modulo'] == modulo]
                    n_enc = len(df_mod)
                    n_com = int((df_mod['comentario'].notna() & (df_mod['comentario'].str.strip() != '')).sum())
                    filas_app_html.append(
                        "<div style='display:flex;align-items:center;justify-content:space-between;"
                        "padding:10px 16px;border-bottom:0.5px solid #E5E7EB;'>"
                        f"<span style='font-size:0.9rem;color:#333;'><strong>{modulo}</strong></span>"
                        "<div style='display:flex;gap:32px;'>"
                        f"<div style='text-align:right;'><div style='font-size:1.4rem;font-weight:500;color:#0066B3;'>{n_enc:,}</div><div style='font-size:0.75rem;color:#888;'>encuestas</div></div>"
                        f"<div style='text-align:right;'><div style='font-size:1.4rem;font-weight:500;color:#0066B3;'>{n_com:,}</div><div style='font-size:0.75rem;color:#888;'>con comentarios</div></div>"
                        "</div>"
                        "</div>"
                    )
                st.markdown(
                    "<div style='background:#FFFFFF;border:0.5px solid #E5E7EB;border-radius:8px;overflow:hidden;'>"
                    + "".join(filas_app_html)
                    + "</div>",
                    unsafe_allow_html=True
                )
    

def _show_comments_table():
    st.markdown("## Tabla de encuestas con comentarios")
    
    df_with_comments = st.session_state.cluster_result.df.copy()
    
    col_search, col_filter_type, col_filter_value = st.columns([2, 1, 1])
    
    with col_search:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.9rem; font-weight: bold; color: #0066B3;'>Buscar en comentarios:</p>", unsafe_allow_html=True)
        search_term = st.text_input(
            "Búsqueda",
            placeholder="Ej: error, no carga...",
            label_visibility="collapsed",
            key="search_comments"
        )
    
    with col_filter_type:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.9rem; font-weight: bold; color: #0066B3;'>Filtrar por:</p>", unsafe_allow_html=True)
        filter_type = st.selectbox(
            "Tipo de filtro",
            ["Ninguno", "Módulo", "Segmento", "Canal"],
            label_visibility="collapsed",
            key="filter_type"
        )
    
    with col_filter_value:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.9rem; font-weight: bold; color: #0066B3;'>Valor:</p>", unsafe_allow_html=True)
        if filter_type == "Módulo":
            column_to_filter = "modulo"
        elif filter_type == "Segmento":
            column_to_filter = "segmentocliente"
        elif filter_type == "Canal":
            column_to_filter = "canal"
        else:
            column_to_filter = None
        
        if column_to_filter and column_to_filter in df_with_comments.columns:
            unique_values = ["Todos"] + sorted(df_with_comments[column_to_filter].dropna().unique().tolist())
            filter_value = st.selectbox(
                "Valor del filtro",
                unique_values,
                label_visibility="collapsed",
                key="filter_value"
            )
        else:
            filter_value = "Todos"
            st.selectbox(
                "Valor del filtro",
                ["Todos"],
                label_visibility="collapsed",
                disabled=True,
                key="filter_value_disabled"
            )
    
    df_display = df_with_comments.copy()
    
    if search_term:
        df_display = df_display[
            df_display['comentario'].str.contains(search_term, case=False, na=False)
        ]
    
    if filter_type != "Ninguno" and column_to_filter and filter_value != "Todos":
        df_display = df_display[df_display[column_to_filter] == filter_value]
    
    st.markdown(f"**{len(df_display):,} comentarios encontrados**")
    
    df_display_with_index = df_display.copy()
    df_display_with_index.insert(0, '#', range(1, len(df_display) + 1))
    
    columns_order = [
        '#', 'fecha', 'canal', 'modulo', 'pregunta', 'respuesta',
        'tipoidcliente', 'numeroidcliente', 'nombrecliente', 'segmentocliente',
        'comentario', 'medio', 'certificado', 'respuesta_num', 'satisfaccion'
    ]
    
    columns_to_show = [col for col in columns_order if col in df_display_with_index.columns]
    
    column_config = {}
    column_config['#'] = st.column_config.NumberColumn("#", width="small", help="Número de fila")
    column_config['fecha'] = st.column_config.DatetimeColumn("Fecha", format="YYYY-MM-DD HH:mm")
    column_config['canal'] = st.column_config.TextColumn("Canal", width="small")
    column_config['modulo'] = st.column_config.TextColumn("Módulo", width="medium")
    column_config['pregunta'] = st.column_config.TextColumn("Pregunta", width="medium")
    column_config['respuesta'] = st.column_config.TextColumn("Respuesta", width="small")
    column_config['tipoidcliente'] = st.column_config.TextColumn("Tipo ID", width="small")
    column_config['numeroidcliente'] = st.column_config.NumberColumn("Número ID", format="%d")
    column_config['nombrecliente'] = st.column_config.TextColumn("Nombre", width="medium")
    column_config['segmentocliente'] = st.column_config.TextColumn("Segmento", width="medium")
    column_config['comentario'] = st.column_config.TextColumn("Comentario", width="large")
    column_config['medio'] = st.column_config.TextColumn("Medio", width="small")
    column_config['certificado'] = st.column_config.TextColumn("Certificado", width="small")
    column_config['respuesta_num'] = st.column_config.NumberColumn("Satisfacción (1-5)", width="small", format="%.0f")
    column_config['satisfaccion'] = st.column_config.TextColumn("Satisfacción", width="medium")
    
    st.dataframe(
        df_display_with_index[columns_to_show],
        column_config=column_config,
        hide_index=True,
        use_container_width=True,
        height=500
    )
    
    st.info(f"Mostrando {len(df_display):,} de {len(df_with_comments):,} comentarios totales")
    
    columns_for_csv = [col for col in columns_to_show if col != '#']
    csv = df_display[columns_for_csv].to_csv(index=False)
    st.download_button(
        "Descargar CSV",
        csv,
        "encuestas_con_comentarios.csv",
        "text/csv",
        use_container_width=True
    )


def _show_daily_satisfaction_table():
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
    
    if not result_full.success:
        return
    
    df_all = result_full.df
    
    if 'fecha_date' not in df_all.columns:
        return
    
    fechas_unicas = df_all['fecha_date'].dropna().nunique()
    
    if fechas_unicas <= 1:
        return
    
    st.markdown("---")
    st.markdown("## Satisfacción Total x Día")
    
    if 'respuesta_num' not in df_all.columns or 'canal' not in df_all.columns:
        st.warning("No se pueden calcular métricas diarias (faltan columnas requeridas)")
        return
    
    daily_data = []
    
    for fecha in sorted(df_all['fecha_date'].dropna().unique()):
        df_dia = df_all[df_all['fecha_date'] == fecha]
        
        df_portal = df_dia[df_dia['canal'] == 'PORTAL']
        sat_portal = ((df_portal['respuesta_num'] - 1) * 25).mean() if len(df_portal) > 0 else 0.0
        
        df_app = df_dia[df_dia['canal'] == 'APP']
        sat_app = ((df_app['respuesta_num'] - 1) * 25).mean() if len(df_app) > 0 else 0.0
        
        sat_total = ((df_dia['respuesta_num'] - 1) * 25).mean()
        
        daily_data.append({
            'Fecha': fecha,
            'Satisfacción PORTAL': f"{sat_portal:.2f}/100",
            'Satisfacción APP': f"{sat_app:.2f}/100",
            'Satisfacción Promedio Total': f"{sat_total:.2f}/100"
        })
    
    df_daily = pd.DataFrame(daily_data)
    
    st.dataframe(
        df_daily,
        hide_index=True,
        use_container_width=True
    )


def _run_analysis():
    import sys
    sys.path.insert(0, ".")

    st.session_state.analysis_running = True

    progress = st.progress(0, text="Iniciando... (0%)")
    status = st.empty()

    # Cuadro informativo morado mientras dura el análisis completo
    analyzing_box = st.empty()
    analyzing_box.markdown(
        "<div style='background:#FFFEF0;border-radius:8px;padding:1rem 1.5rem;"
        "margin-top:0.5rem;border:1px solid #F4E6A8;'>"
        "<p style='color:#0066B3;margin:0;font-size:0.95rem;line-height:1.6;'>"
        "<strong>Realizando el análisis de las encuestas.</strong> "
        "Esto puede tardar unos segundos..."
        "</p></div>",
        unsafe_allow_html=True
    )

    try:
        import threading
        import time as _time

        from src.pipeline import SurveyPipeline, PipelineConfig
        from src.analysis.clustering import CommentClusterer, ClusterConfig

        progress.progress(10, text="Configurando pipeline... (10%)")
        config = PipelineConfig(
            vectorization_method=st.session_state.vectorization_method,
            verbose=False,
        )
        pipeline = SurveyPipeline(config=config)

        progress.progress(20, text="Cargando y limpiando CSV... (20%)")

        # ── Animar la barra mientras corre la llamada bloqueante ──────────────
        # pipeline.run()/run_from_streamlit() es una sola llamada que internamente
        # hace tanto la carga del CSV como la vectorización completa (incluyendo
        # SBERT, que es lo más lento). Como no hay puntos intermedios reales para
        # reportar avance, se anima la barra en pasos pequeños en un hilo aparte
        # mientras la llamada real corre en el hilo principal, dando la sensación
        # de movimiento continuo en vez de quedarse congelada en un solo número.
        #
        # initial_delay es deliberadamente corto (no igual a interval): así el
        # primer incremento se ve casi de inmediato al llegar a start_pct, en
        # vez de esperar el intervalo completo antes de mostrar cualquier
        # movimiento — que es lo que hacía parecer que la barra estaba
        # "pegada" cuando el cálculo real tardaba menos que ese primer intervalo.
        def _animate_progress(start_pct, end_pct, label, stop_event, step=5, interval=0.6, initial_delay=None):
            pct = start_pct
            first_wait = initial_delay if initial_delay is not None else interval
            while not stop_event.is_set() and pct < end_pct:
                _time.sleep(first_wait)
                first_wait = interval  # a partir del segundo paso, usar el intervalo normal
                if stop_event.is_set():
                    break
                pct = min(pct + step, end_pct - 1)  # nunca llega al final por su cuenta
                try:
                    progress.progress(pct, text=f"{label} ({pct}%)")
                except Exception:
                    break

        _stop_loading_animation = threading.Event()

        anim_thread = threading.Thread(
            target=_animate_progress,
            args=(20, 60, "Cargando, limpiando y vectorizando comentarios", _stop_loading_animation),
            kwargs={"initial_delay": 0.3},
            daemon=True,
        )
        anim_thread.start()

        source = st.session_state.get("file_source")
        if source == "streamlit":
            pipe_result = pipeline.run_from_streamlit(st.session_state["uploaded_file"])
        else:
            pipe_result = pipeline.run(st.session_state["local_file_path"])

        _stop_loading_animation.set()
        anim_thread.join(timeout=1)

        if not pipe_result.success:
            st.error(f"Error en la carga: {pipe_result.errors}")
            return

        progress.progress(60, text="Vectorización completada (60%)")

        progress.progress(75, text="Agrupando comentarios... (75%)")

        auto_k = st.session_state.n_clusters is None
        n_k = st.session_state.n_clusters or 6

        # ClusterConfig v2.0 — sin parámetros de la versión anterior
        cluster_config = ClusterConfig(
            algorithm=st.session_state.algorithm,
            n_clusters=n_k,
            auto_k=auto_k,
            clustering_mode="hierarchical",
            dimension_column="modulo",
            use_anchor_init=True,
            use_semantic=True,
            add_parent_cluster=True,
            add_multi_label=True,
        )

        # Pasar el transformer del pipeline para reutilizar SBERT ya cargado
        clusterer = CommentClusterer(
            config=cluster_config,
            transformer=pipeline._transformer,
        )

        # ── Animar la barra mientras corre el clustering ───────────────────────
        # clusterer.fit() es otra llamada bloqueante pesada (KMeans + naming
        # híbrido + validación semántica/léxica individual) sin puntos
        # intermedios reales de reporte. Igual que en el tramo de vectorización,
        # se anima la barra en pasos pequeños (2% cada 6 segundos) hasta un techo
        # cercano al 100% mientras el cálculo real corre, para que se note
        # movimiento aunque el proceso tarde.
        _stop_clustering_animation = threading.Event()

        clustering_anim_thread = threading.Thread(
            target=_animate_progress,
            args=(75, 97, "Agrupando comentarios", _stop_clustering_animation),
            kwargs={"step": 2, "interval": 6, "initial_delay": 1},
            daemon=True,
        )
        clustering_anim_thread.start()

        cluster_result = clusterer.fit(
            vectors=pipe_result.vectors,
            df=pipe_result.df,
        )

        _stop_clustering_animation.set()
        clustering_anim_thread.join(timeout=1)

        if not cluster_result.success:
            st.error(f"Error en clustering: {cluster_result.errors}")
            return

        progress.progress(95, text="Guardando resultados... (95%)")
        st.session_state.pipeline_result = pipe_result
        st.session_state.cluster_result = cluster_result
        st.session_state.df_filtered = cluster_result.df.copy()
        st.session_state.processing_done = True

        progress.progress(100, text="Análisis completado! (100%)")
        status.success(
            f"Análisis completado: **{cluster_result.n_clusters} clusters** "
            f"encontrados en **{len(cluster_result.df):,} comentarios**."
        )

        import time
        time.sleep(1)
        st.rerun()

    except ImportError as e:
        st.error(f"Módulo no encontrado: {e}. Verifica que el entorno virtual esté activo.")
    except Exception as e:
        st.error(f"Error inesperado: {e}")
        import traceback
        st.code(traceback.format_exc())
    finally:
        # El cuadro morado solo debe verse mientras dura el análisis,
        # sin importar si terminó con éxito, error, o el rerun final.
        analyzing_box.empty()
        st.session_state.analysis_running = False