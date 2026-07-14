import streamlit as st
import pandas as pd
import numpy as np
import re

import sys as _sys
_sys.path.insert(0, ".")
from src.analysis.simulation.optimal_simulation import calculate_optimal_simulation
from src.analysis.simulation.module_recommendations import get_module_recommendation


# Meta de satisfacción objetivo del equipo. Cambiar aquí si la meta se actualiza.
META_SATISFACCION = 91.0



def render():
    """
    Renderiza la página de Simulación de Satisfacción.
    
    Funcionalidad:
    - Muestra satisfacción total actual
    - Permite filtrar por Transacción/Segmento/Canal
    - Tabla interactiva con sliders para simular mejoras
    - Actualización en tiempo real de satisfacción total simulada
    """
    st.markdown("""
    <style>
    .sticky-header-sim {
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
    .sticky-header-sim h1 {
        color: black;
        font-weight: 700;
        font-size: 2.5rem;
        margin: 0;
        padding: 0;
    }
    .header-spacer-sim {
        height: 90px;
    }
    /* Animación de fade suave para evitar parpadeo */
    @keyframes smoothFade {
        0% { opacity: 0.95; }
        100% { opacity: 1; }
    }
    .stMarkdown > div {
        animation: smoothFade 0.15s ease-in-out;
    }
    </style>
    
    <div class="sticky-header-sim">
        <h1>Simulación de Satisfacción Total</h1>
    </div>
    <div class="header-spacer-sim"></div>
    """, unsafe_allow_html=True)
    
    # Verificar que haya análisis completado
    if not st.session_state.processing_done:
        st.warning("Primero debes cargar un archivo CSV y ejecutar el análisis en la página de Inicio.")
        return
    
    # IMPORTANTE: Cargar el CSV COMPLETO (con y sin comentarios) igual que home.py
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
        st.error("Error al cargar el CSV completo.")
        return
    
    df = result_full.df
    
    if 'respuesta_num' not in df.columns:
        st.error("Error: El CSV no contiene la columna 'respuesta_num'.")
        return
    
    if 'simulation_adjustments' not in st.session_state:
        st.session_state.simulation_adjustments = {}
    
    if 'simulation_reset_counter' not in st.session_state:
        st.session_state.simulation_reset_counter = 0
    
    # Crear placeholders (se llenarán al final)
    header_placeholder = st.empty()
    summary_placeholder = st.empty()
    
        # Cuadro informativo animado debajo de los cuadros de satisfacción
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
        <p style="color: #0066B3; margin: 0; font-size: 0.85rem; line-height: 1.6;">
            <strong>Simula y haz pruebas:</strong> En esta sección puedes simular la satisfacción total aumentando y disminuyendo el módulo a elección, 
            después podrás generar un resumen de la simulación.
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    summary_placeholder = st.empty()
    
    st.markdown("<div style='margin: 0.5rem 0;'></div>", unsafe_allow_html=True)
    
    
    # Filtro dinámico
    st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.9rem; font-weight: bold; color: #0066B3;'>Filtrar por:</p>", unsafe_allow_html=True)
    
    col_tipo, col_valor = st.columns([1, 2])
    
    with col_tipo:
        tipo_filtro = st.selectbox(
            "Tipo de filtro",
            ["Transacción", "Segmento", "Canal"],
            label_visibility="collapsed",
            key="tipo_filtro_select"
        )
        
        # ✅ NUEVO: Si cambió el tipo de filtro, limpiar simulaciones previas
        if 'previous_filter_type' not in st.session_state:
            st.session_state.previous_filter_type = tipo_filtro
        
        if st.session_state.previous_filter_type != tipo_filtro:
            st.session_state.simulation_adjustments.clear()
            st.session_state.simulation_reset_counter += 1
            st.session_state.previous_filter_type = tipo_filtro
            st.rerun()
    
    with col_valor:
        # Mapear tipo de filtro a columna del DataFrame
        columna_map = {
            "Transacción": "modulo",
            "Segmento": "segmentocliente",
            "Canal": "canal"
        }
        columna = columna_map[tipo_filtro]
        
        # Opciones de filtro
        opciones = ["Todos"] + sorted(df[columna].dropna().unique().tolist())
        valor_seleccionado = st.selectbox(
            "Selecciona un valor",
            opciones,
            label_visibility="collapsed"
        )
    
    st.markdown("<div style='margin: 0.5rem 0;'></div>", unsafe_allow_html=True)
    
    # Mostrar tabla de simulación
    if valor_seleccionado == "Todos":
        _show_all_simulations(df, columna, tipo_filtro)
    else:
        _show_single_simulation(df, columna, valor_seleccionado, tipo_filtro)
    
    st.markdown("---")
    
    # Ancla para el botón "Simulación Óptima" (scroll hacia esta sección)
    st.markdown("<div id='simulacion-optima'></div>", unsafe_allow_html=True)
    
    # ── NUEVO: Posible Simulación Óptima (conectada al mismo tipo_filtro) ──────
    _show_optimal_simulation(df, columna, tipo_filtro)
    
    # AHORA renderizar el header con valores actualizados (al final para que sea reactivo)
    with header_placeholder.container():
        _show_satisfaction_header(df)
    
    # Y JUSTO DESPUÉS mostrar el resumen (en su propio placeholder)
    with summary_placeholder.container():
        hay_cambios = len(st.session_state.simulation_adjustments) > 0
        if st.session_state.get('show_simulation_summary', False) and hay_cambios:
            _display_simulation_summary(df, columna, tipo_filtro)


def _render_jump_to_optimal_button():
    """
    Renderiza un botón estilo enlace que hace scroll hacia la sección
    "Posible Simulación Óptima" (ancla #simulacion-optima), usando un
    anchor HTML nativo en vez de JavaScript — más confiable en Streamlit,
    ya que no depende de que un script se re-ejecute tras cada rerun.
    """
    st.markdown(
        "<a href='#simulacion-optima' style='"
        "display:flex;align-items:center;justify-content:center;gap:6px;"
        "background-color:#0066B3;color:white;text-decoration:none;"
        "font-weight:500;font-size:0.875rem;padding:0.4rem 0.75rem;"
        "border-radius:8px;height:38px;box-sizing:border-box;"
        "white-space:nowrap;'>"
        "<svg xmlns='http://www.w3.org/2000/svg' width='14' height='14' viewBox='0 0 24 24' "
        "fill='none' stroke='white' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
        "<path stroke='none' d='M0 0h24v24H0z' fill='none'/>"
        "<path d='M12 5l0 14'/>"
        "<path d='M18 13l-6 6'/>"
        "<path d='M6 13l6 6'/>"
        "</svg>"
        "Simulación Óptima"
        "</a>",
        unsafe_allow_html=True
    )


def _show_satisfaction_header(df):
    """
    Muestra el header con satisfacción total actual y simulada.
    """
    # Calcular satisfacción actual
    satisfaccion_actual = _calculate_satisfaction_percentage(df)
    
    # Calcular satisfacción simulada
    satisfaccion_simulada = _calculate_simulated_satisfaction(df)
    
    # ═══════════════════════════════════════════════════════════════════════════
    # CRÍTICO: Calcular diferencia DESPUÉS de redondear a 2 decimales
    # Esto evita mostrar cambios que no se ven en los números mostrados
    # ═══════════════════════════════════════════════════════════════════════════
    satisfaccion_actual_display = round(satisfaccion_actual, 2)
    satisfaccion_simulada_display = round(satisfaccion_simulada, 2)
    diferencia = satisfaccion_simulada_display - satisfaccion_actual_display
    
    # Color según la diferencia
    if diferencia > 0:
        delta_label = f"+{diferencia:.2f}"
        color_bg = "#10b981"  # Verde
    elif diferencia < 0:
        delta_label = f"{diferencia:.2f}"
        color_bg = "#ef4444"  # Rojo
    else:
        delta_label = "Sin cambios"
        color_bg = "#0066B3"  # Morado (igual que actual)
    
    # Mostrar en tres columnas: Actual | Simulada | Meta
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # Satisfacción actual (izquierda) - MÁS COMPACTO
        st.markdown("""
        <div style='text-align: center; background: linear-gradient(135deg, #DEF21F 0%, #DEF21F 100%); 
                    padding: 1rem; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                    min-height: 120px; display: flex; flex-direction: column; justify-content: center;'>
            <div style='color: black; font-size: 0.75rem; font-weight: 500; 
                        text-transform: uppercase; letter-spacing: 1px; margin-bottom: 0.3rem;'>
                <strong>Satisfacción Actual</strong>
            </div>
            <div id='sat-actual' style='color: black; font-size: 4rem; font-weight: 700; margin: 0.2rem 0;
                        transition: opacity 0.2s ease;'>
                {:.2f}/100
            </div>
            <div style='color: black; font-size: 0.7rem; min-height: 1rem;'>
                <strong>Promedio general</strong>
            </div>
        </div>
        """.format(satisfaccion_actual), unsafe_allow_html=True)
    
    with col2:
        # Satisfacción simulada (centro) - MÁS COMPACTO
        st.markdown(f"""
        <div id='sat-simulada-box' style='text-align: center; background: {color_bg}; 
                    padding: 1rem; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                    min-height: 120px; display: flex; flex-direction: column; justify-content: center;
                    transition: background-color 0.3s ease;'>
            <div style='color: white; font-size: 0.75rem; font-weight: 500; 
                        text-transform: uppercase; letter-spacing: 1px; margin-bottom: 0.3rem;'>
                Satisfacción Simulada
            </div>
            <div id='sat-simulada' style='color: white; font-size: 4rem; font-weight: 700; margin: 0.2rem 0;
                        transition: opacity 0.2s ease;'>
                {satisfaccion_simulada:.2f}/100
            </div>
            <div id='sat-delta' style='color: white; font-size: 0.75rem; font-weight: 600; min-height: 1rem;
                        transition: opacity 0.2s ease;'>
                {delta_label}
            </div>
        </div>
        
        <script>
        // Animación suave de opacidad para el número
        document.addEventListener('DOMContentLoaded', function() {{
            const satSimulada = document.getElementById('sat-simulada');
            const satDelta = document.getElementById('sat-delta');
            
            if (satSimulada) {{
                // Fade out
                satSimulada.style.opacity = '0.5';
                satDelta.style.opacity = '0.5';
                
                // Fade in después de 100ms
                setTimeout(() => {{
                    satSimulada.style.opacity = '1';
                    satDelta.style.opacity = '1';
                }}, 100);
            }}
        }});
        </script>
        """, unsafe_allow_html=True)

    with col3:
        # Meta de Satisfacción (derecha) - fija en META_SATISFACCION, mismo estilo visual
        st.markdown("""
        <div style='text-align: center; background: linear-gradient(135deg, #9ACD32 0%, #9ACD32 100%); 
                    padding: 1rem; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                    min-height: 120px; display: flex; flex-direction: column; justify-content: center;'>
            <div style='color: white; font-size: 0.75rem; font-weight: 500; 
                        text-transform: uppercase; letter-spacing: 1px; margin-bottom: 0.3rem;'>
                Meta de Satisfacción
            </div>
            <div style='color: white; font-size: 4rem; font-weight: 700; margin: 0.2rem 0;'>
                {:.0f}/100
            </div>
            <div style='color: white; font-size: 0.7rem; min-height: 1rem;'>
                Objetivo del equipo
            </div>
        </div>
        """.format(META_SATISFACCION), unsafe_allow_html=True)

    # ── NUEVO: cuadro de éxito cuando la satisfacción simulada alcanza la meta ──
    if satisfaccion_simulada_display >= META_SATISFACCION:
        st.markdown(
            "<div style='background:#E1F5EE;border-radius:8px;padding:1rem 1.5rem;"
            "margin-top:1rem;margin-bottom:0.5rem;border:1px solid #A7E8CE;'>"
            "<p style='color:#0F6E56;margin:0;font-size:0.9rem;line-height:1.6;'>"
            "<strong>¡Si logramos cumplir la satisfacción como los datos simulados, "
            f"lograremos llegar a la meta anual!</strong>"
            "</p></div>",
            unsafe_allow_html=True
        )


def _show_all_simulations(df, columna, tipo_filtro):
    """
    Muestra tabla de simulación para TODOS los grupos de una dimensión.
    """
    # ✅ CAMBIADO: Header con título y botones (resetear + resumen)
    col_title, col_buttons = st.columns([1.6, 1.4])
    
    with col_title:
        st.markdown(f"## Simulación por {tipo_filtro}")
    
    with col_buttons:
        # CSS personalizado para los botones
        st.markdown("""
        <style>
        div[data-testid="column"] > div > div > div > button {
            background-color: #0066B3 !important;
            color: white !important;
            border: none !important;
            font-weight: 500 !important;
        }
        div[data-testid="column"] > div > div > div > button:hover {
            background-color: #004d8a !important;
        }
        div[data-testid="column"] > div > div > div > button:disabled {
            background-color: #cccccc !important;
            color: #666666 !important;
        }
        </style>
        """, unsafe_allow_html=True)
        
        # Tres botones más juntos (reducir gap entre columnas)
        col_jump, col_reset, col_summary = st.columns([1.3, 1, 1], gap="small")
        
        with col_jump:
            _render_jump_to_optimal_button()
        
        with col_reset:
            if st.button("Resetear", key="reset_all", help="Restablecer todos los valores", use_container_width=True):
                # Limpiar TODOS los ajustes
                st.session_state.simulation_adjustments.clear()
                # ✅ NUEVO: Incrementar contador para forzar recreación de widgets
                st.session_state.simulation_reset_counter += 1
                # Limpiar flag de mostrar resumen
                if 'show_simulation_summary' in st.session_state:
                    st.session_state.show_simulation_summary = False
                st.rerun()
        
        with col_summary:
            # Botón habilitado solo si hay cambios
            hay_cambios = len(st.session_state.simulation_adjustments) > 0
            if st.button("Resumen", key="show_summary_all", help="Ver resumen de cambios", 
                        disabled=not hay_cambios, use_container_width=True):
                st.session_state.show_simulation_summary = True
                st.rerun()
    
    # ✅ NUEVO: Encabezados de columna
    col1, col2, col3, col4 = st.columns([3, 1.5, 1.5, 2])
    
    with col1:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.85rem; font-weight: bold; color: #0066B3;'>Módulo</p>", 
                   unsafe_allow_html=True)
    
    with col2:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.85rem; font-weight: bold; color: #0066B3;'>Total Encuestas</p>", 
                   unsafe_allow_html=True)
    
    with col3:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.85rem; font-weight: bold; color: #0066B3;'>Promedio Satisf.</p>", 
                   unsafe_allow_html=True)
    
    with col4:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.85rem; font-weight: bold; color: #0066B3;'>Simulación</p>", 
                   unsafe_allow_html=True)
    
    # Calcular datos para cada grupo
    grupos = sorted(df[columna].dropna().unique())
    
    tabla_data = []
    for grupo in grupos:
        df_grupo = df[df[columna] == grupo]
        
        # Calcular métricas
        n_encuestas = len(df_grupo)
        satisfaccion_actual = _calculate_satisfaction_percentage(df_grupo)
        
        # Obtener valor simulado (si existe ajuste)
        key = f"{columna}_{grupo}"
        satisfaccion_simulada = st.session_state.simulation_adjustments.get(
            key, 
            satisfaccion_actual
        )
        
        tabla_data.append({
            "grupo": grupo,
            "n_encuestas": n_encuestas,
            "satisfaccion_actual": satisfaccion_actual,
            "satisfaccion_simulada": satisfaccion_simulada,
            "key": key
        })
    
    # Crear tabla interactiva MÁS COMPACTA
    for i, row in enumerate(tabla_data):
        # Usar HTML directo para máximo control de espaciado
        col1, col2, col3, col4 = st.columns([3, 1.5, 1.5, 2])
        
        with col1:
            st.markdown(f"<p style='margin: 0; padding: 0.1rem 0; font-size: 1rem; line-height: 1.2;'><strong>{row['grupo']}</strong></p>", 
                       unsafe_allow_html=True)
        
        with col2:
            st.markdown(f"<p style='margin: 0; padding: 0.1rem 0; font-size: 1rem; line-height: 1.2;'>{row['n_encuestas']} encuestas</p>", 
                       unsafe_allow_html=True)
        
        with col3:
            st.markdown(f"<p style='margin: 0; padding: 0.1rem 0; font-size: 1rem; line-height: 1.2;'>{row['satisfaccion_actual']:.2f}/100</p>", 
                       unsafe_allow_html=True)
        
        with col4:
            # ✅ CAMBIADO: Key incluye contador de reset para forzar recreación
            nuevo_valor = st.number_input(
                "Simulación",
                min_value=0.0,
                max_value=100.0,
                value=float(row['satisfaccion_simulada']),
                step=0.01,
                format="%.2f",
                key=f"number_{row['key']}_reset{st.session_state.simulation_reset_counter}",
                label_visibility="collapsed",
                help=f"Ajusta la satisfacción de '{row['grupo']}' (usa las flechas ↑↓)"
            )
            
            # Guardar INMEDIATAMENTE en session state
            st.session_state.simulation_adjustments[row['key']] = nuevo_valor
            
            # Mostrar diferencia MÁS COMPACTA
            diferencia = nuevo_valor - row['satisfaccion_actual']
            if diferencia > 0:
                st.markdown(f"<span style='color: #10b981; font-weight: 600; font-size: 0.8rem;'>+{diferencia:.2f}</span>", 
                           unsafe_allow_html=True)
            elif diferencia < 0:
                st.markdown(f"<span style='color: #ef4444; font-weight: 600; font-size: 0.8rem;'>{diferencia:.2f}</span>", 
                           unsafe_allow_html=True)
            else:
                st.markdown(f"<span style='color: #6b7280; font-size: 0.7rem;'>Sin cambios</span>", 
                           unsafe_allow_html=True)
        
        # Separador más delgado con menos margen
        if i < len(tabla_data) - 1:
            st.markdown("<hr style='margin: 0.15rem 0; opacity: 0.15; border: none; border-top: 1px solid #e5e7eb;'>", unsafe_allow_html=True)


def _show_single_simulation(df, columna, valor, tipo_filtro):
    """
    Muestra simulación para UN grupo específico.
    """
    df_grupo = df[df[columna] == valor]
    
    if len(df_grupo) == 0:
        st.warning(f"No hay datos para '{valor}'.")
        return
    
    # ✅ CAMBIADO: Header con título y botones (resetear + resumen)
    col_title, col_buttons = st.columns([1.6, 1.4])
    
    with col_title:
        st.markdown(f"### {valor}")
    
    with col_buttons:
        # CSS personalizado para los botones
        st.markdown("""
        <style>
        div[data-testid="column"] > div > div > div > button {
            background-color: #0066B3 !important;
            color: white !important;
            border: none !important;
            font-weight: 500 !important;
        }
        div[data-testid="column"] > div > div > div > button:hover {
            background-color: #004d8a !important;
        }
        div[data-testid="column"] > div > div > div > button:disabled {
            background-color: #cccccc !important;
            color: #666666 !important;
        }
        </style>
        """, unsafe_allow_html=True)
        
        # Tres botones más juntos (reducir gap entre columnas)
        col_jump, col_reset, col_summary = st.columns([1.3, 1, 1], gap="small")
        
        with col_jump:
            _render_jump_to_optimal_button()
        
        with col_reset:
            if st.button("Resetear", key="reset_single", help="Restablecer todos los valores", use_container_width=True):
                # Limpiar TODOS los ajustes
                st.session_state.simulation_adjustments.clear()
                # ✅ NUEVO: Incrementar contador para forzar recreación de widgets
                st.session_state.simulation_reset_counter += 1
                # Limpiar flag de mostrar resumen
                if 'show_simulation_summary' in st.session_state:
                    st.session_state.show_simulation_summary = False
                st.rerun()
        
        with col_summary:
            # Botón habilitado solo si hay cambios
            hay_cambios = len(st.session_state.simulation_adjustments) > 0
            if st.button("Resumen", key="show_summary_single", help="Ver resumen de cambios", 
                        disabled=not hay_cambios, use_container_width=True):
                st.session_state.show_simulation_summary = True
                st.rerun()
    
    # Calcular métricas
    n_encuestas = len(df_grupo)
    satisfaccion_actual = _calculate_satisfaction_percentage(df_grupo)
    
    # ✅ NUEVO: Encabezados de columna
    col1, col2, col3, col4 = st.columns([3, 1.5, 1.5, 2])
    
    with col1:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.85rem; font-weight: bold; color: #0066B3;'>Módulo</p>", 
                   unsafe_allow_html=True)
    
    with col2:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.85rem; font-weight: bold; color: #0066B3;'>Total Encuestas</p>", 
                   unsafe_allow_html=True)
    
    with col3:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.85rem; font-weight: bold; color: #0066B3;'>Promedio Satisf.</p>", 
                   unsafe_allow_html=True)
    
    with col4:
        st.markdown("<p style='margin: 0; padding: 0.3rem 0; font-size: 0.85rem; font-weight: bold; color: #0066B3;'>Simulación</p>", 
                   unsafe_allow_html=True)
    
    # Crear tabla compacta con las 3 columnas
    col1, col2, col3, col4 = st.columns([3, 1.5, 1.5, 2])
    
    with col1:
        st.markdown(f"<p style='margin: 0; padding: 0.1rem 0; font-size: 0.9rem; line-height: 1.2;'><strong>{valor}</strong></p>", 
                   unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"<p style='margin: 0; padding: 0.1rem 0; font-size: 0.85rem; line-height: 1.2;'>{n_encuestas} enc.</p>", 
                   unsafe_allow_html=True)
    
    with col3:
        st.markdown(f"<p style='margin: 0; padding: 0.1rem 0; font-size: 0.85rem; line-height: 1.2;'>{satisfaccion_actual:.2f}/100</p>", 
                   unsafe_allow_html=True)
    
    with col4:
        # Slider para simular
        key = f"{columna}_{valor}"
        valor_actual = st.session_state.simulation_adjustments.get(key, satisfaccion_actual)
        
        # ✅ CAMBIADO: Key incluye contador de reset
        nuevo_valor = st.number_input(
            "Simulación",
            min_value=0.0,
            max_value=100.0,
            value=float(valor_actual),
            step=0.01,
            format="%.2f",
            key=f"number_single_{key}_reset{st.session_state.simulation_reset_counter}",
            label_visibility="collapsed",
            help="Ajusta el porcentaje para ver el impacto en la satisfacción total (usa las flechas ↑↓)"
        )
        
        # Guardar en session state
        st.session_state.simulation_adjustments[key] = nuevo_valor
        
        # Mostrar diferencia MÁS COMPACTA
        diferencia = nuevo_valor - satisfaccion_actual
        if diferencia > 0:
            st.markdown(f"<span style='color: #10b981; font-weight: 600; font-size: 0.75rem;'>+{diferencia:.2f}</span>", 
                       unsafe_allow_html=True)
        elif diferencia < 0:
            st.markdown(f"<span style='color: #ef4444; font-weight: 600; font-size: 0.75rem;'>{diferencia:.2f}</span>", 
                       unsafe_allow_html=True)
        else:
            st.markdown(f"<span style='color: #6b7280; font-size: 0.55rem;'>Sin cambios</span>", 
                       unsafe_allow_html=True)


def _show_optimal_simulation(df, columna, tipo_filtro):
    """
    Muestra la sección "Posible Simulación Óptima" con un diseño consistente
    al componente de "Comentarios por Categoría" de categorization.py:
    header azul claro, body blanco con borde continuo, separadores internos,
    y fila de total destacada en verde al fondo.
    """
    st.markdown(f"## Posible Simulación Óptima por {tipo_filtro}")

    st.markdown(
        "<div style='background:#EBF5FB;border-radius:8px;padding:1rem 1.5rem;"
        "margin-top:0.5rem;margin-bottom:1rem;border:1px solid #AED6F1;'>"
        "<p style='color:#0066B3;margin:0;font-size:0.85rem;line-height:1.6;'>"
        "<strong>¿Qué es esto?</strong> Es una propuesta calculada automáticamente "
        "que distribuye el esfuerzo de mejora entre los grupos, priorizando aquellos "
        "con mayor volumen de encuestas y mayor distancia a la meta, para alcanzar el "
        f"{META_SATISFACCION:.0f}% de satisfacción general."
        "</p></div>",
        unsafe_allow_html=True
    )

    result = calculate_optimal_simulation(df, columna, meta=META_SATISFACCION)

    if not result.sugerencias:
        st.info(f"No hay datos suficientes para calcular la simulación óptima por {tipo_filtro.lower()}.")
        return

    # ── CSS — mismo sistema que op3-header-cat / op3-quotes-cat ──────────────
    st.markdown("""
    <style>
    .opt-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 12px 16px;
        background: #FFFFFF;
        border-radius: 8px 8px 0 0;
        border: 0.5px solid #E5E7EB;
        margin-top: 10px;
    }
    .opt-header-title {
        font-size: 0.95rem;
        font-weight: bold;
        color: #0066B3;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .opt-header-badge {
        font-size: 0.8rem;
        color: #185FA5;
        background: #E6F1FB;
        padding: 2px 10px;
        border-radius: 12px;
        white-space: nowrap;
    }
    .opt-body {
        background: #FFFFFF;
        border: 0.5px solid #E5E7EB;
        border-top: none;
        border-radius: 0 0 8px 8px;
        margin-bottom: 4px;
    }
    .opt-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 8px 16px;
        border-bottom: 0.5px solid #E5E7EB;
        gap: 0.75rem;
    }
    .opt-row:last-child {
        border-bottom: none;
    }
    .opt-row-name {
        font-size: 0.88rem;
        color: #0066B3;
        background: #FFFEF0;
        border: 0.5px solid #F4E6A8;
        border-radius: 12px;
        padding: 2px 10px;
        display: inline-block;
        flex-shrink: 0;
        margin-right: 0.5rem;
    }
    .opt-row-valores {
        display: flex;
        align-items: center;
        gap: 1rem;
        flex-shrink: 0;
    }
    .opt-n-encuestas {
        font-size: 0.78rem;
        color: #6b7280;
        min-width: 90px;
        text-align: right;
    }
    .opt-actual {
        font-size: 0.85rem;
        color: #0066B3;
        opacity: 0.7;
    }
    .opt-sugerido {
        font-size: 0.88rem;
        font-weight: bold;
        color: #0066B3;
    }
    .opt-chip-cambio {
        font-size: 0.78rem;
        padding: 2px 8px;
        border-radius: 12px;
        white-space: nowrap;
        min-width: 64px;
        text-align: center;
    }
    .opt-chip-verde {
        background: #DCFCE7;
        color: #166534;
    }
    .opt-chip-gris {
        background: #F3F4F6;
        color: #6b7280;
    }
    .opt-total {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 14px 16px;
        background: #ECFDF5;
        border-top: 2px solid #1D9E75;
        border-radius: 0 0 8px 8px;
    }
    .opt-total-label {
        font-size: 1rem;
        font-weight: bold;
        color: #085041;
    }
    .opt-total-valores {
        display: flex;
        align-items: center;
        gap: 1rem;
    }
    .opt-total-actual {
        font-size: 0.9rem;
        color: #0F6E56;
    }
    .opt-total-sugerido {
        font-size: 1.1rem;
        font-weight: bold;
        color: #0F6E56;
    }
    .opt-total-cambio {
        font-size: 0.88rem;
        font-weight: bold;
        color: #0F6E56;
        background: #A7F3D0;
        padding: 2px 10px;
        border-radius: 12px;
    }
    </style>
    """, unsafe_allow_html=True)

    # ── Header del bloque ─────────────────────────────────────────────────────
    n_ajustar = result.n_modulos_a_ajustar
    badge_texto = f"{n_ajustar} {'grupo' if n_ajustar == 1 else 'grupos'} a ajustar"

    st.markdown(
        "<div class='opt-header'>"
        "<span class='opt-header-title'>"
        "<svg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24' "
        "fill='none' stroke='#378ADD' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'>"
        "<path stroke='none' d='M0 0h24v24H0z' fill='none'/>"
        "<path d='M3 12a9 9 0 1 0 18 0a9 9 0 0 0 -18 0'/>"
        "<path d='M12 8v4l3 3'/>"
        "</svg>"
        f"Simulación óptima para alcanzar el {META_SATISFACCION:.0f}%"
        "</span>"
        f"<span class='opt-header-badge'>{badge_texto}</span>"
        "</div>",
        unsafe_allow_html=True
    )

    # ── Filas de módulos ──────────────────────────────────────────────────────
    filas = []
    for s in result.sugerencias:
        if s.tiene_cambio:
            chip = f"<span class='opt-chip-cambio opt-chip-verde'>+{s.cambio:.2f}</span>"
        else:
            chip = "<span class='opt-chip-cambio opt-chip-gris'>Sin cambio</span>"

        fila = (
            "<div class='opt-row'>"
            f"<span class='opt-row-name'>{s.grupo}</span>"
            "<div class='opt-row-valores'>"
            f"<span class='opt-n-encuestas'>{s.n_encuestas:,} encuestas</span>"
            f"<span class='opt-actual'>{s.satisfaccion_actual:.2f}/100</span>"
            "<span style='color:#ccc;font-size:0.8rem;'>→</span>"
            f"<span class='opt-sugerido'>{s.satisfaccion_sugerida:.2f}/100</span>"
            f"{chip}"
            "</div>"
            "</div>"
        )
        filas.append(fila)

    cambio_total = result.cambio_total
    cambio_total_str = f"+{cambio_total:.2f}" if cambio_total > 0.005 else "Sin cambio"

    total_row = (
        "<div class='opt-total'>"
        "<span class='opt-total-label'>Total ponderado</span>"
        "<div class='opt-total-valores'>"
        f"<span class='opt-total-actual'>{result.satisfaccion_actual_total:.2f}/100  →</span>"
        f"<span class='opt-total-sugerido'>{result.satisfaccion_sugerida_total:.2f}/100</span>"
        f"<span class='opt-total-cambio'>{cambio_total_str}</span>"
        "</div>"
        "</div>"
    )

    st.markdown(
        "<div class='opt-body'>"
        + "".join(filas)
        + "</div>"
        + total_row,
        unsafe_allow_html=True
    )

    # ── Botón de aplicar ──────────────────────────────────────────────────────
    st.markdown("<div style='margin-top:0.75rem;'></div>", unsafe_allow_html=True)

    st.markdown(
        f"""
        <style>
        div[data-testid="stButton"] button[kind="primary"] {{
            background-color: #0066B3 !important;
            border-color: #0066B3 !important;
        }}
        div[data-testid="stButton"] button[kind="primary"] p {{
            color: white !important;
            font-weight: bold !important;
        }}
        div[data-testid="stButton"] button[kind="primary"]:hover {{
            background-color: #004d8a !important;
            border-color: #004d8a !important;
        }}
        </style>
        """,
        unsafe_allow_html=True
    )

    if result.n_modulos_a_ajustar > 0:
        if st.button(
            "**Aplicar esta simulación**",
            key=f"apply_optimal_{columna}",
            type="primary",
            use_container_width=True,
            help=f"Llena la tabla de Simulación por {tipo_filtro} con estos valores sugeridos"
        ):
            st.session_state.simulation_adjustments.update(result.to_adjustments_dict())
            st.session_state.simulation_reset_counter += 1
            st.rerun()
    else:
        st.success(
            f"La satisfacción actual por {tipo_filtro.lower()} ya alcanza "
            f"la meta de {META_SATISFACCION:.0f}%. No se requieren ajustes."
        )

    # ── NUEVO: subsección "¿Cómo lo hacemos?" — solo aplica por Transacción ──
    # (las plantillas dependen de categorías de comentarios, que viven a
    # nivel de módulo, no de segmento/canal)
    if columna == "modulo":
        _show_how_to_improve(df, columna)


def _show_how_to_improve(df, columna):
    """
    Subsección "¿Cómo lo hacemos?" dentro de Posible Simulación Óptima:
    para cada módulo, muestra tarjetas separadas con el principal punto
    de dolor (rojo), la oportunidad de mejora secundaria (amarillo, si
    existe), y un recordatorio de mantener cuando no hay nada que ajustar.

    IMPORTANTE: usa st.session_state.cluster_result.df (el DataFrame con
    las columnas de clustering ya calculadas: cluster_label, cluster_padre)
    en lugar del `df` recibido como parámetro, que es el CSV crudo cargado
    para los cálculos de satisfacción general y NO tiene esas columnas.
    """
    if "cluster_result" not in st.session_state or st.session_state.cluster_result is None:
        return

    df_clustered = st.session_state.cluster_result.df

    if "cluster_label" not in df_clustered.columns:
        return

    st.markdown("<div style='margin-top:1.5rem;'></div>", unsafe_allow_html=True)
    st.markdown("### ¿Cómo lo hacemos?")

    st.markdown(
        "<div style='background:#EBF5FB;border-radius:8px;padding:1rem 1.5rem;"
        "margin-top:0.5rem;margin-bottom:1rem;border:1px solid #AED6F1;'>"
        "<p style='color:#0066B3;margin:0;font-size:0.85rem;line-height:1.6;'>"
        "<strong>¿Qué es esto?</strong> Para cada módulo, se identifica "
        "automáticamente (a partir de las categorías de comentarios) el "
        "principal punto de dolor y, si existe, una oportunidad de mejora "
        "adicional, con una recomendación concreta de acción."
        "</p></div>",
        unsafe_allow_html=True
    )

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
    .how-card-rojo {
        border-left-color: #DC2626;
    }
    .how-card-rojo .how-card-modulo {
        color: #DC2626;
    }
    .how-card-amarillo {
        border-left-color: #D97706;
    }
    .how-card-amarillo .how-card-modulo {
        color: #D97706;
    }
    .how-card-ninguno {
        border-left-color: #16A34A;
    }
    .how-card-ninguno .how-card-modulo {
        color: #16A34A;
    }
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
    .how-card-texto strong {
        color: #0066B3;
    }
    </style>
    """, unsafe_allow_html=True)

    if columna not in df_clustered.columns:
        st.info(f"No hay datos categorizados disponibles para la columna '{columna}'.")
        return

    modulos = sorted(df_clustered[columna].dropna().unique())

    for modulo in modulos:
        df_modulo = df_clustered[df_clustered[columna] == modulo]
        rec = get_module_recommendation(df_modulo, modulo)

        # Convertir **texto** (markdown) a <strong>texto</strong> (HTML),
        # ya que dentro de un bloque con unsafe_allow_html=True Streamlit
        # no procesa la sintaxis markdown por su cuenta.
        texto_principal_html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', rec.texto_principal)
        texto_secundario_html = (
            re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', rec.texto_secundario)
            if rec.texto_secundario else None
        )

        with st.expander(f"**{modulo}**"):
            if rec.nivel_principal == "rojo":
                st.markdown(
                    f"<div class='how-card how-card-rojo'>"
                    f"<div class='how-card-modulo'>Punto de dolor principal</div>"
                    f"<div class='how-card-texto'>{texto_principal_html}</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )
                if texto_secundario_html:
                    st.markdown(
                        f"<div class='how-card how-card-amarillo'>"
                        f"<div class='how-card-modulo'>Oportunidad de mejora</div>"
                        f"<div class='how-card-texto'>{texto_secundario_html}</div>"
                        f"</div>",
                        unsafe_allow_html=True
                    )
            elif rec.nivel_principal == "amarillo":
                st.markdown(
                    f"<div class='how-card how-card-amarillo'>"
                    f"<div class='how-card-modulo'>Oportunidad de mejora</div>"
                    f"<div class='how-card-texto'>{texto_principal_html}</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    f"<div class='how-card how-card-ninguno'>"
                    f"<div class='how-card-modulo'>Mantener</div>"
                    f"<div class='how-card-texto'>{texto_principal_html}</div>"
                    f"</div>",
                    unsafe_allow_html=True
                )


def _calculate_satisfaction_percentage(df):
    """
    Calcula el porcentaje de satisfacción usando la misma fórmula que csv_loader.py
    
    Fórmula: (respuesta_num - 1) * 25
    Escala: 1-5 → 0%-100%
    """
    if 'respuesta_num' not in df.columns:
        return 0.0
    
    try:
        # Filtrar valores válidos
        satisfaccion_values = df['respuesta_num'].dropna()
        
        if len(satisfaccion_values) == 0:
            return 0.0
        
        # Aplicar la misma fórmula que csv_loader.py
        # (respuesta_num - 1) * 25
        # 1 → 0%, 2 → 25%, 3 → 50%, 4 → 75%, 5 → 100%
        satisfaccion_pct = (satisfaccion_values - 1) * 25
        
        # Retornar promedio
        return satisfaccion_pct.mean()
    
    except Exception as e:
        st.error(f"Error calculando satisfacción: {e}")
        return 0.0


def _calculate_simulated_satisfaction(df):
    """
    Calcula la satisfacción total considerando los ajustes simulados.
    
    Pondera cada grupo por su cantidad de encuestas.
    """
    if not st.session_state.simulation_adjustments:
        # Sin ajustes, retornar satisfacción actual
        return _calculate_satisfaction_percentage(df)
    
    # Obtener todas las dimensiones que pueden ser ajustadas
    dimensiones = ['modulo', 'segmentocliente', 'canal']
    
    # Diccionario para guardar satisfacción por grupo
    # key: (columna, grupo), value: satisfaccion_pct
    satisfaccion_por_grupo = {}
    
    # Primero, poblar con satisfacciones actuales de todos los grupos
    for columna in dimensiones:
        if columna not in df.columns:
            continue
        
        grupos = df[columna].dropna().unique()
        for grupo in grupos:
            df_grupo = df[df[columna] == grupo]
            if len(df_grupo) > 0:
                sat_actual = _calculate_satisfaction_percentage(df_grupo)
                key = f"{columna}_{grupo}"
                satisfaccion_por_grupo[key] = sat_actual
    
    # Sobrescribir con valores simulados si existen
    for key, valor_simulado in st.session_state.simulation_adjustments.items():
        satisfaccion_por_grupo[key] = valor_simulado
    
    # Ahora calcular el promedio ponderado usando LA DIMENSIÓN ACTUAL
    # Necesitamos saber qué dimensión se está usando actualmente
    # Para eso, miramos qué keys existen in simulation_adjustments
    
    # Detectar la dimensión activa (la que tiene ajustes)
    dimensiones_activas = set()
    for key in st.session_state.simulation_adjustments.keys():
        columna = key.split("_", 1)[0]
        dimensiones_activas.add(columna)
    
    if not dimensiones_activas:
        return _calculate_satisfaction_percentage(df)
    
    # Usar la primera dimensión activa para calcular
    columna_activa = list(dimensiones_activas)[0]
    
    if columna_activa not in df.columns:
        return _calculate_satisfaction_percentage(df)
    
    # Calcular satisfacción ponderada por esta dimensión
    total_encuestas = 0
    satisfaccion_ponderada = 0.0
    
    grupos = df[columna_activa].dropna().unique()
    for grupo in grupos:
        df_grupo = df[df[columna_activa] == grupo]
        n_encuestas = len(df_grupo)
        
        if n_encuestas > 0:
            key = f"{columna_activa}_{grupo}"
            # Usar valor simulado si existe, sino usar actual
            if key in st.session_state.simulation_adjustments:
                sat_grupo = st.session_state.simulation_adjustments[key]
            else:
                sat_grupo = _calculate_satisfaction_percentage(df_grupo)
            
            total_encuestas += n_encuestas
            satisfaccion_ponderada += sat_grupo * n_encuestas
    
    if total_encuestas > 0:
        return satisfaccion_ponderada / total_encuestas
    else:
        return _calculate_satisfaction_percentage(df)


def _display_simulation_summary(df, columna, tipo_filtro):
    """
    Muestra el resumen de la simulación generado automáticamente.
    
    Args:
        df: DataFrame completo
        columna: Columna de agrupación ('modulo', 'segmentocliente', 'canal')
        tipo_filtro: Tipo de filtro ('Transacción', 'Segmento', 'Canal')
    """
    from src.analysis.simulation.simulation_summary import generate_simulation_summary
    
    st.markdown("---")
    st.markdown("## Resumen de la Simulación")
    
    # Obtener dimensión label
    dimension_map = {
        "Transacción": "módulo",
        "Segmento": "segmento",
        "Canal": "canal"
    }
    dimension_label = dimension_map.get(tipo_filtro, "módulo")
    
    # Construir diccionario de valores originales
    originals = {}
    grupos = df[columna].dropna().unique()
    for grupo in grupos:
        df_grupo = df[df[columna] == grupo]
        sat_actual = _calculate_satisfaction_percentage(df_grupo)
        key = f"{columna}_{grupo}"
        originals[key] = sat_actual
    
    # Calcular satisfacciones totales
    satisfaccion_total_anterior = _calculate_satisfaction_percentage(df)
    satisfaccion_total_nueva = _calculate_simulated_satisfaction(df)
    
    # Generar resumen
    summary = generate_simulation_summary(
        adjustments=st.session_state.simulation_adjustments,
        originals=originals,
        satisfaccion_total_anterior=satisfaccion_total_anterior,
        satisfaccion_total_nueva=satisfaccion_total_nueva,
        dimension_label=dimension_label
    )
    
    # Mostrar el texto del resumen con estilo de cuadro animado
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
    .summary-box-animated {
        animation: slideInFromLeft 0.8s ease-out;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Convertir markdown (**texto**) a HTML (<strong>) para renderizar dentro del div
    import re
    texto_html = summary.texto_resumen.replace(chr(10), '<br>')
    texto_html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', texto_html)
    
    st.markdown(f"""
    <div class="summary-box-animated" style="background: #FFFEF0; 
                border-radius: 8px; 
                padding: 1rem 1.5rem; 
                margin-top: 0rem;
                border: 1px solid #F4E6A8;
                box-shadow: none;">
        <p style="color: #0066B3; margin: 0; font-size: 0.95rem; line-height: 1.8; font-weight: bold;">
            <strong>Resumen: </strong></n>
        </p>
        <p style="color: #0066B3; margin: 0; font-size: 0.95rem; line-height: 1.8;">
            {texto_html}
        </p>
    </div>
    """, unsafe_allow_html=True)