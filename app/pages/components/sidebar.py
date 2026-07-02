import streamlit as st
from pathlib import Path
 
 
def render_sidebar():
    """
    Renderiza el sidebar completo con logo, estado y navegación.
    
    Se llama desde main.py y es reutilizable en todas las páginas.
    """
    with st.sidebar:
        # ── Logo / título ─────────────────────────────────────────────────────
        logo_path = Path("app/assets/logo.png")
        
        if logo_path.exists():
            # Mostrar logo centrado SIN espacio superior
            col1, col2, col3 = st.columns([1.2, 7, 1])
            with col2:
                st.image(str(logo_path), width=200)
            st.markdown("""
            <div style='text-align:center; padding: 0 0 0.5rem'>
                <div style='font-size:0.75rem; font-weight:bold; margin-top:0.3rem; color: #0066B3;'>Análisis de Encuestas de Satisfacción</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            # Fallback si no encuentra el logo
            st.markdown("""
            <div style='text-align:center; padding: 0 0 0.5rem'>
                <div style='font-size:2.5rem'></div>
                <div style='font-size:1.1rem; font-weight:700; letter-spacing:1px; color: white;'>PROTECCIÓN</div>
                <div style='font-size:0.75rem; opacity:0.7; margin-top:2px; color: white;'>Análisis de Encuestas</div>
            </div>
            """, unsafe_allow_html=True)
        
        st.markdown("<hr style='border-color: rgba(255,255,255,0.3); margin: 0.8rem 0'>", unsafe_allow_html=True)
 
        # ── Navegación ────────────────────────────────────────────────────────
        #st.markdown(
            #"<div style='font-size:0.75rem; font-weight:bold; letter-spacing:1px; margin-bottom:0.8rem; color: #0066B3;'>NAVEGACIÓN</div>", 
           # unsafe_allow_html=True
        #)
        
        # Definir páginas con emojis como íconos
        pages_config = {
            " Inicio": "Inicio",
            " Categorización": "Categorización",
            #" Dashboard": "Dashboard",
            " Simulación": "Simulación",
            " Reportes": "Reportes"
        }
        
        # CSS para estilizar los botones
        st.markdown("""
        <style>
        /* Estilizar TODOS los botones del sidebar */
        div[data-testid="stSidebar"] .stButton > button {
            width: 100%;
            text-align: left;
            padding: 0.7rem 1rem !important;
            border-radius: 8px !important;
            background: transparent !important;
            color: white !important;
            font-size: 0.9rem !important;
            font-weight: bold;
            transition: all 0.25s ease !important;
            margin-bottom: 0.5rem !important;
            border: none !important;
            box-shadow: none !important;
        }
        
        div[data-testid="stSidebar"] .stButton > button:hover {
            background: rgba(0, 0, 0, 0.08) !important;
            transform: translateX(4px);
            color: white !important;
            font-weight: bold;
        }
        
        /* Clase especial para botón activo */
        div[data-testid="stSidebar"] .stButton > button:active,
        div[data-testid="stSidebar"] .stButton > button:focus {
            background: linear-gradient(90deg, #0066B3 0%, #0085FF 100%) !important;
            color: white !important;
            font-weight: bold;
            box-shadow: 0 4px 12px rgba(0, 102, 179, 0.4) !important;
            
        }
        </style>
        """, unsafe_allow_html=True)
        
        # Obtener página actual
        current_page = st.session_state.active_page
        
        # Renderizar botones
        for display_name, page_name in pages_config.items():
            is_active = page_name == current_page
            
            # Aplicar estilo activo mediante type
            button_type = "primary" if is_active else "secondary"
            
            if st.button(
                display_name,
                key=f"nav_{page_name}",
                type=button_type,
                use_container_width=True
            ):
                if page_name != "Inicio" and not st.session_state.processing_done:
                    st.warning("Primero procesa un CSV en Inicio.")
                else:
                    # Marcar que hubo un cambio real de página, para que
                    # main.py dispare el scroll-to-top justo después de este
                    # rerun (ver _scroll_to_top_pending en main.py).
                    if page_name != current_page:
                        st.session_state["_scroll_to_top_pending"] = True
                    st.session_state.active_page = page_name
                    st.rerun()
 
        # ── Footer ────────────────────────────────────────────────────────────
        st.markdown("""
        <hr style='border-color: rgba(255,255,255,0.3); margin-top: 2rem'>
        <div style='font-size:0.72rem; text-align:center; color: #0066B3;'>
            Práctica Profesional 2026<br>Canales Digitales · PROTECCIÓN
        </div>
        """, unsafe_allow_html=True)