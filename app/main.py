import streamlit as st
from pathlib import Path

# Importar componentes y páginas
from app.pages.components.sidebar import render_sidebar
from app.pages import home

# ─── Configuración global de la página ───────────────────────────────────────
_logo_path = Path("app/assets/proteccionlogo.png")

st.set_page_config(
    page_title="Insight de Experiencia al Cliente | PROTECCIÓN",
    page_icon=str(_logo_path) if _logo_path.exists() else "🌐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Estilos globales ─────────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Strichpunkt+Sans:wght@300;400;600;700&display=swap');

    *:not([data-testid="stFileUploader"]):not([data-testid="stFileUploader"] *):not([data-testid="collapsedControl"]):not([data-testid="collapsedControl"] *):not([data-testid="stSidebarCollapseButton"]):not([data-testid="stSidebarCollapseButton"] *):not([data-testid="stExpander"]):not([data-testid="stExpander"] *):not([role="menu"]):not([role="menu"] *):not([role="menuitem"]):not([role="menuitem"] *):not([role="option"]):not([role="option"] *):not([role="tooltip"]):not([role="tooltip"] *):not([class*="portal"]):not([class*="portal"] *):not([class*="dvn"]):not([class*="dvn"] *):not([class*="gdg"]):not([class*="gdg"] *) {
        font-family: 'Strichpunkt Sans', sans-serif !important;
    }
            
    /* Ocultar botón de colapsar sidebar */
    [data-testid="collapsedControl"],
    [data-testid="stSidebarCollapseButton"],
    button[kind="header"] {
        display: none !important;
    }
     
    /* Fondo general */
    .stApp {
        background-color: #F4F6FB;
    }
    
    .block-container {
        padding-top: 1rem !important;
    }
            
    /* Ocultar botón Deploy y menú superior */
    [data-testid="stToolbar"] {
        display: none !important;
    }
    header[data-testid="stHeader"] {
        display: none !important;
    }
    
    /* Ocultar navegación automática de Streamlit */
    [data-testid="stSidebarNav"] {
        display: none !important;
    }
    section[data-testid="stSidebarNav"] {
        display: none !important;
    }       

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #E6FC19 0%, #E6FC19 100%);
    }
    [data-testid="stSidebar"] .stRadio label {
        font-size: 0.95rem;
        padding: 6px 0;
    }
    
    /* Botones de navegación del sidebar - ACTIVO (primary) */
    [data-testid="stSidebar"] .stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #0066B3 0%, #0085FF 100%) !important;
        color: white !important;
        font-weight: bold !important;
        box-shadow: 0 4px 12px rgba(0, 102, 179, 0.4) !important;
        border: none !important;
    }
    
    [data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {
        background: linear-gradient(90deg, #0080D6 0%, #00A3FF 100%) !important;
        transform: translateX(4px);
    }

    /* Botón primario */
    .stButton > button {
        background: linear-gradient(135deg, #E6FC19, #E1F70C);
        color: #3B7ED9 !important;
        border: none;
        border-radius: 8px;
        padding: 0.6rem 1.5rem;
        font-family: 'Strichpunkt Sans', sans-serif;
        font-weight: bold !important;
        letter-spacing: 0.3px;
        transition: all 0.2s ease;
        font-size: 1rem !important;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #E6FC19, #E1F70C);
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(0,48,87,0.25);
        font-size: 1rem !important;
    }
    
    /* Botón deshabilitado */
    .stButton > button:disabled {
        background: #cccccc;
        color: #ffffff !important;
        cursor: not-allowed;
        transform: none;
        font-size: 1rem !important;
    }
    
    /* Botón primario específico (use_container_width) - AZUL */
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #0066B3, #0066B3) !important;
        color: white !important;
        font-size: 1rem !important;
        font-weight: bold !important;
    }
    .stButton > button[kind="primary"] p {
        font-weight: bold !important;
        font-size: 1rem !important;
    }
    .stButton > button[kind="primary"]:hover {
        background: linear-gradient(135deg, #0080D6, #00508C) !important;
        font-weight: bold !important;
    }
    .stButton > button[kind="primary"]:disabled {
        background: #cccccc !important;
        color: #666666 !important;
    }

    /* Texto interno de TODOS los botones en negrilla */
    .stButton > button p,
    .stButton > button span,
    [data-testid="stDownloadButton"] > button p,
    [data-testid="stDownloadButton"] > button span {
        font-weight: bold !important;
        font-size: 1rem !important;
    }
    

    /* Cards métricas */
    [data-testid="stMetric"] {
        background: white;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        border-left: 4px solid #0066B3;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06);
    }

    /* Títulos */
    h1 { color: #003057; font-weight: 700; }
    h2 { color: #003057; font-weight: 600; }
    h3 { color: #00508C; font-weight: 600; }

    /* File uploader */
    [data-testid="stFileUploader"] {
        border: 2px dashed #0066B3;
        border-radius: 12px;
        padding: 1rem;
        background: white;
    }

    /* Badges de estado */
    .badge-success {
        display: inline-block;
        background: #E6F4EA;
        color: #1B7A36;
        border-radius: 20px;
        padding: 3px 12px;
        font-size: 0.82rem;
        font-weight: 600;
    }
    .badge-warning {
        display: inline-block;
        background: #FFF8E1;
        color: #B8720A;
        border-radius: 20px;
        padding: 3px 12px;
        font-size: 0.82rem;
        font-weight: 600;
    }
    .badge-info {
        display: inline-block;
        background: #E3F0FB;
        color: #003057;
        border-radius: 20px;
        padding: 3px 12px;
        font-size: 0.82rem;
        font-weight: 600;
    }

    /* Separador decorativo */
    .divider {
        height: 3px;
        background: linear-gradient(90deg, #000000, #000000);
        border-radius: 2px;
        margin: 1.5rem 0;
    }

    /* Info box */
    .info-box {
        background: white;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        border-left: 4px solid #0066B3;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06);
        margin-bottom: 1rem;
    }
</style>
""", unsafe_allow_html=True)


# ─── Inicializar session state ────────────────────────────────────────────────
def init_session():
    defaults = {
        "pipeline_result": None,
        "cluster_result": None,
        "df_filtered": None,
        "active_page": "Inicio",
        "processing_done": False,
        "n_clusters": 6,
        "algorithm": "kmeans",
        "vectorization_method": "tfidf_svd",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

init_session()


# ─── Enrutador principal ──────────────────────────────────────────────────────
render_sidebar()

page = st.session_state.active_page

# ─── Scroll al inicio cuando hubo un cambio REAL de página ────────────────────
# Usamos components.v1.html() en vez de st.markdown(): crea un iframe real y
# aislado, lo que permite acceder a window.top de forma mucho más directa y
# confiable para forzar el scroll del documento raíz de Streamlit — evita los
# problemas de timing/contexto que teníamos al mezclar el script dentro de un
# bloque de markdown+HTML normal.
#
# El flag _scroll_to_top_pending se activa en sidebar.py SOLO cuando el botón
# presionado corresponde a una página distinta a la actual (evita reactivar
# el scroll en cada rerun normal de la página, solo en cambios de sección).
if st.session_state.pop("_scroll_to_top_pending", False):
    import streamlit.components.v1 as components
    components.html(
        """
        <script>
            function scrollAppToTop() {
                try { window.top.scrollTo(0, 0); } catch (e) {}
                try { window.top.document.documentElement.scrollTo(0, 0); } catch (e) {}
                try { window.top.document.body.scrollTo(0, 0); } catch (e) {}
                try {
                    const containers = window.top.document.querySelectorAll(
                        '[data-testid="stAppViewContainer"], section.main, .main'
                    );
                    containers.forEach(el => el.scrollTo(0, 0));
                } catch (e) {}
            }
            scrollAppToTop();
            setTimeout(scrollAppToTop, 50);
            setTimeout(scrollAppToTop, 150);
            setTimeout(scrollAppToTop, 350);
            setTimeout(scrollAppToTop, 700);
        </script>
        """,
        height=0,
    )

# ─── Contenedor único para el contenido de la página ──────────────────────────
# Todo el contenido de cada página se renderiza DENTRO de este mismo
# placeholder. Al usar st.empty() + container(), Streamlit borra explícitamente
# lo que había antes de dibujar el contenido nuevo, en vez de dejar que el
# contenido viejo se acumule en el flujo normal y se desmonte de forma
# asíncrona — que es lo que causaba ver, por un instante, contenido de la
# página anterior mezclado con el de la página nueva durante la carga.
page_placeholder = st.empty()

with page_placeholder.container():
    if page == "Inicio":
        home.render()

    elif page == "Categorización":
        from app.pages.categorization import render as render_categorization
        render_categorization()

    elif page == "Simulación":
        from app.pages import simulation
        simulation.render()

    elif page == "Reportes":
        from app.pages import reports_page
        reports_page.render()