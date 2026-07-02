import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from datetime import date
from io import BytesIO
 
# ─── Paleta corporativa PROTECCIÓN ───────────────────────────────────────────
COLORS = {
    "primary":   "#F0E68C",
    "secondary": "#F0E68C",
    "accent":    "#00A3E0",
    "success":   "#1B7A36",
    "warning":   "#E08A00",
    "danger":    "#C0392B",
    "neutral":   "#6B7A8D",
    "bg":        "#F4F6FB",
    "white":     "#FFFFFF",
}
 
CLUSTER_PALETTE = [
    "#F0E68C", "#F0E68C", "#00A3E0", "#38BFA1",
    "#F4A832", "#E05C3A", "#8E44AD", "#2ECC71",
    "#E74C3C", "#1ABC9C", "#F39C12", "#2980B9",
]
 
SATISFACTION_COLORS = {
    "Muy insatisfecho": "#C0392B",
    "Insatisfecho":     "#E67E22",
    "Neutro":           "#95A5A6",
    "Satisfecho":       "#27AE60",
    "Muy satisfecho":   "#1B7A36",
}
 
 
# ─── Helpers ──────────────────────────────────────────────────────────────────
def _get_data() -> pd.DataFrame:
    """Retorna el DataFrame filtrado activo del session_state."""
    return st.session_state.get("df_filtered", pd.DataFrame())
 
 
def _get_cluster_result():
    return st.session_state.get("cluster_result")
 
 
def _check_ready() -> bool:
    """Verifica que el análisis esté listo. Muestra aviso si no."""
    if not st.session_state.get("processing_done"):
        st.warning("⏳ No hay análisis activo. Ve a **🏠 Inicio** y procesa un CSV.")
        if st.button("Ir a Inicio"):
            st.session_state.active_page = "🏠 Inicio"
            st.rerun()
        return False
    return True
 
 
def _render_filters(df: pd.DataFrame, prefix: str = "") -> pd.DataFrame:
    """
    Renderiza filtros en el sidebar y retorna el DataFrame filtrado.
    prefix evita colisiones de keys entre páginas.
    """
    with st.sidebar:
        st.markdown(
            "<hr style='border-color: rgba(255,255,255,0.2)'>"
            "<div style='font-size:0.75rem; opacity:0.6; letter-spacing:1px; margin-bottom:0.4rem'>FILTROS</div>",
            unsafe_allow_html=True,
        )
 
        df_f = df.copy()
 
        # Filtro Canal
        if "canal" in df.columns:
            canales = ["Todos"] + sorted(df["canal"].dropna().unique().tolist())
            canal = st.selectbox("Canal", canales, key=f"{prefix}_canal")
            if canal != "Todos":
                df_f = df_f[df_f["canal"] == canal]
 
        # Filtro Transacción / Módulo
        if "modulo" in df.columns:
            modulos = ["Todos"] + sorted(df["modulo"].dropna().unique().tolist())
            modulo = st.selectbox("Transacción", modulos, key=f"{prefix}_modulo")
            if modulo != "Todos":
                df_f = df_f[df_f["modulo"] == modulo]
 
        # Filtro Segmento
        if "segmentocliente" in df.columns:
            segmentos = ["Todos"] + sorted(
                df["segmentocliente"].dropna().str.strip().unique().tolist()
            )
            segmento = st.selectbox("Segmento", segmentos, key=f"{prefix}_segmento")
            if segmento != "Todos":
                df_f = df_f[df_f["segmentocliente"].str.strip() == segmento]
 
        # Filtro Calificación
        if "respuesta_num" in df.columns:
            cal_range = st.slider(
                "Calificación",
                min_value=1, max_value=5,
                value=(1, 5),
                key=f"{prefix}_cal",
            )
            df_f = df_f[
                df_f["respuesta_num"].between(cal_range[0], cal_range[1])
            ]
 
        # Filtro Satisfacción
        if "satisfaccion" in df.columns:
            sats = df["satisfaccion"].dropna().unique().tolist()
            selected_sat = st.multiselect(
                "Satisfacción",
                options=sats,
                default=sats,
                key=f"{prefix}_sat",
            )
            if selected_sat:
                df_f = df_f[df_f["satisfaccion"].isin(selected_sat)]
 
        # Filtro Fecha
        if "fecha_date" in df.columns:
            fechas = df["fecha_date"].dropna()
            if len(fechas):
                f_min, f_max = fechas.min(), fechas.max()
                rango = st.date_input(
                    "Rango de fechas",
                    value=(f_min, f_max),
                    min_value=f_min,
                    max_value=f_max,
                    key=f"{prefix}_fecha",
                )
                if isinstance(rango, (list, tuple)) and len(rango) == 2:
                    df_f = df_f[
                        (df_f["fecha_date"] >= rango[0])
                        & (df_f["fecha_date"] <= rango[1])
                    ]
 
        st.markdown(
            f"<div style='color:rgba(255,255,255,0.6); font-size:0.8rem; margin-top:0.5rem'>"
            f"📝 {len(df_f):,} comentarios filtrados</div>",
            unsafe_allow_html=True,
        )
 
    return df_f
 
 
def _divider():
    st.markdown('<div style="height:3px;background:linear-gradient(90deg,#003057,#0066B3,transparent);border-radius:2px;margin:1.2rem 0"></div>', unsafe_allow_html=True)
 
 
# ═══════════════════════════════════════════════════════════════════════════════
# PÁGINA 1 — DASHBOARD (Resumen ejecutivo)
# ═══════════════════════════════════════════════════════════════════════════════
def render_dashboard():
    if not _check_ready():
        return
 
    df_all = _get_data()
    df = _render_filters(df_all, prefix="dash")
    cr = _get_cluster_result()
 
    st.markdown("# 📊 Dashboard — Resumen Ejecutivo")
    _divider()
 
    if df.empty:
        st.warning("Los filtros activos no arrojan resultados. Ajusta los filtros.")
        return
 
    # ── KPIs principales ──────────────────────────────────────────────────────
    total = len(df)
    cal_prom = df["respuesta_num"].mean() if "respuesta_num" in df.columns else 0
    pct_neg = (df["respuesta_num"] <= 2).sum() / total * 100 if total else 0
    pct_pos = (df["respuesta_num"] >= 4).sum() / total * 100 if total else 0
    n_clusters = df["cluster"].nunique() if "cluster" in df.columns else 0
 
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("💬 Comentarios", f"{total:,}")
    k2.metric("⭐ Calificación promedio", f"{cal_prom:.2f} / 5")
    k3.metric("😊 % Positivos (4-5)", f"{pct_pos:.1f}%")
    k4.metric("😞 % Negativos (1-2)", f"{pct_neg:.1f}%")
    k5.metric("🔵 Clusters activos", n_clusters)
 
    _divider()
 
    # ── Gráficas fila 1 ───────────────────────────────────────────────────────
    col_scatter, col_sat = st.columns([3, 2])
 
    with col_scatter:
        st.markdown("#### 🗺️ Mapa de clusters (PCA 2D)")
        if "pca_x" in df.columns and "pca_y" in df.columns and "cluster" in df.columns:
            df_plot = df.copy()
            df_plot["cluster_str"] = df_plot["cluster"].astype(str)
            fig = px.scatter(
                df_plot,
                x="pca_x", y="pca_y",
                color="cluster_str",
                hover_data=["comentario", "modulo", "satisfaccion"] if "comentario" in df.columns else None,
                color_discrete_sequence=CLUSTER_PALETTE,
                labels={"cluster_str": "Cluster", "pca_x": "Dimensión 1", "pca_y": "Dimensión 2"},
                height=380,
            )
            fig.update_traces(marker=dict(size=7, opacity=0.75))
            fig.update_layout(
                plot_bgcolor="white",
                paper_bgcolor="white",
                font_family="Sora",
                legend_title="Cluster",
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Coordenadas PCA no disponibles. Ejecuta con add_2d_coords=True.")
 
    with col_sat:
        st.markdown("#### 😊 Distribución de satisfacción")
        if "satisfaccion" in df.columns:
            sat_counts = df["satisfaccion"].value_counts().reset_index()
            sat_counts.columns = ["satisfaccion", "count"]
            order = ["Muy insatisfecho", "Insatisfecho", "Neutro", "Satisfecho", "Muy satisfecho"]
            sat_counts["satisfaccion"] = pd.Categorical(sat_counts["satisfaccion"], categories=order, ordered=True)
            sat_counts = sat_counts.sort_values("satisfaccion")
            fig2 = px.bar(
                sat_counts,
                x="count", y="satisfaccion",
                orientation="h",
                color="satisfaccion",
                color_discrete_map=SATISFACTION_COLORS,
                text="count",
                height=380,
            )
            fig2.update_traces(textposition="outside")
            fig2.update_layout(
                plot_bgcolor="white",
                paper_bgcolor="white",
                showlegend=False,
                font_family="Sora",
                xaxis_title="Comentarios",
                yaxis_title="",
            )
            st.plotly_chart(fig2, use_container_width=True)
 
    _divider()
 
    # ── Gráficas fila 2 ───────────────────────────────────────────────────────
    col_modulo, col_canal = st.columns(2)
 
    with col_modulo:
        st.markdown("#### 🏷️ Comentarios por transacción")
        if "modulo" in df.columns:
            mod_counts = df["modulo"].value_counts().head(10).reset_index()
            mod_counts.columns = ["modulo", "count"]
            fig3 = px.bar(
                mod_counts,
                x="count", y="modulo",
                orientation="h",
                color_discrete_sequence=[COLORS["secondary"]],
                text="count",
                height=350,
            )
            fig3.update_traces(textposition="outside")
            fig3.update_layout(
                plot_bgcolor="white", paper_bgcolor="white",
                font_family="Sora", showlegend=False,
                yaxis=dict(categoryorder="total ascending"),
                xaxis_title="Comentarios", yaxis_title="",
            )
            st.plotly_chart(fig3, use_container_width=True)
 
    with col_canal:
        st.markdown("#### 📱 Calificación promedio por canal")
        if "canal" in df.columns and "respuesta_num" in df.columns:
            canal_avg = df.groupby("canal")["respuesta_num"].mean().reset_index()
            canal_avg.columns = ["canal", "promedio"]
            fig4 = px.bar(
                canal_avg,
                x="canal", y="promedio",
                color="canal",
                color_discrete_sequence=[COLORS["primary"], COLORS["accent"]],
                text=canal_avg["promedio"].round(2),
                height=350,
            )
            fig4.update_traces(textposition="outside")
            fig4.update_layout(
                plot_bgcolor="white", paper_bgcolor="white",
                font_family="Sora", showlegend=False,
                yaxis=dict(range=[0, 5.5]),
                xaxis_title="Canal", yaxis_title="Calificación promedio",
            )
            st.plotly_chart(fig4, use_container_width=True)
 
    # ── Tabla resumen de clusters ─────────────────────────────────────────────
    if cr and cr.cluster_summary is not None:
        _divider()
        st.markdown("#### 📋 Resumen por cluster")
        st.dataframe(
            cr.cluster_summary.style.background_gradient(
                subset=["total_comentarios"], cmap="Blues"
            ).format({"calificacion_promedio": "{:.2f}", "pct_negativos": "{:.1f}%"}),
            use_container_width=True,
            hide_index=True,
        )
 
 
# ═══════════════════════════════════════════════════════════════════════════════
# PÁGINA 2 — CATEGORIZACIÓN
# ═══════════════════════════════════════════════════════════════════════════════
def render_categorizacion():
    if not _check_ready():
        return
 
    df_all = _get_data()
    df = _render_filters(df_all, prefix="cat")
    cr = _get_cluster_result()
 
    st.markdown("# 🗂️ Categorización de Comentarios")
    st.markdown("Visualización de clusters agrupados por transacción, con porcentajes y detalle.")
    _divider()
 
    if df.empty:
        st.warning("Los filtros activos no arrojan resultados.")
        return
 
    # ── Selector de vista ─────────────────────────────────────────────────────
    vista = st.radio(
        "Vista",
        ["Por cluster", "Por transacción", "Detalle de comentarios"],
        horizontal=True,
    )
 
    _divider()
 
    # ── Vista 1: Por cluster ──────────────────────────────────────────────────
    if vista == "Por cluster":
        st.markdown("#### 🔵 Distribución de comentarios por cluster")
 
        if "cluster" not in df.columns:
            st.info("No hay datos de cluster disponibles.")
            return
 
        cluster_stats = (
            df.groupby(["cluster", "cluster_label"])
            .agg(
                total=("comentario", "count"),
                cal_prom=("respuesta_num", "mean"),
                negativos=("respuesta_num", lambda x: (x <= 2).sum()),
            )
            .reset_index()
        )
        cluster_stats["pct_total"] = (cluster_stats["total"] / cluster_stats["total"].sum() * 100).round(1)
        cluster_stats["pct_negativos"] = (cluster_stats["negativos"] / cluster_stats["total"] * 100).round(1)
        cluster_stats = cluster_stats.sort_values("total", ascending=False)
 
        col_pie, col_bar = st.columns(2)
 
        with col_pie:
            fig = px.pie(
                cluster_stats,
                names="cluster_label",
                values="total",
                color_discrete_sequence=CLUSTER_PALETTE,
                hole=0.45,
                height=380,
            )
            fig.update_traces(textposition="outside", textinfo="percent+label")
            fig.update_layout(
                font_family="Sora",
                showlegend=False,
                paper_bgcolor="white",
            )
            st.plotly_chart(fig, use_container_width=True)
 
        with col_bar:
            fig2 = px.bar(
                cluster_stats,
                x="total",
                y="cluster_label",
                orientation="h",
                color="pct_negativos",
                color_continuous_scale=["#27AE60", "#F39C12", "#C0392B"],
                text=cluster_stats["pct_total"].apply(lambda x: f"{x}%"),
                height=380,
                labels={"pct_negativos": "% Negativos", "total": "Comentarios", "cluster_label": ""},
            )
            fig2.update_traces(textposition="outside")
            fig2.update_layout(
                plot_bgcolor="white", paper_bgcolor="white",
                font_family="Sora",
                yaxis=dict(categoryorder="total ascending"),
            )
            st.plotly_chart(fig2, use_container_width=True)
 
        # Tabla detallada de clusters
        st.markdown("##### 📋 Tabla de clusters")
        display_cols = {
            "cluster": "Cluster",
            "cluster_label": "Etiqueta",
            "total": "Total",
            "pct_total": "% del total",
            "cal_prom": "Calif. prom.",
            "pct_negativos": "% Negativos",
        }
        st.dataframe(
            cluster_stats[list(display_cols.keys())]
            .rename(columns=display_cols)
            .style
            .background_gradient(subset=["Total"], cmap="Blues")
            .background_gradient(subset=["% Negativos"], cmap="Reds")
            .format({"Calif. prom.": "{:.2f}", "% del total": "{:.1f}%", "% Negativos": "{:.1f}%"}),
            use_container_width=True,
            hide_index=True,
        )
 
        # Keywords por cluster
        if cr and cr.keywords:
            st.markdown("##### 🔑 Palabras clave por cluster")
            cols = st.columns(min(3, len(cr.keywords)))
            for i, (cid, words) in enumerate(cr.keywords.items()):
                with cols[i % len(cols)]:
                    st.markdown(f"""
                    <div style='background:white; border-radius:10px; padding:0.8rem 1rem;
                                border-left:4px solid {CLUSTER_PALETTE[i % len(CLUSTER_PALETTE)]};
                                box-shadow:0 2px 6px rgba(0,0,0,0.06); margin-bottom:0.8rem'>
                        <b style='color:#003057'>Cluster {cid}</b><br>
                        <span style='font-size:0.85rem; color:#555'>{", ".join(words) if words else "—"}</span>
                    </div>
                    """, unsafe_allow_html=True)
 
    # ── Vista 2: Por transacción ──────────────────────────────────────────────
    elif vista == "Por transacción":
        st.markdown("#### 🏷️ Clusters por transacción")
 
        if "modulo" not in df.columns or "cluster" not in df.columns:
            st.info("No hay datos de módulo o cluster.")
            return
 
        trans_cluster = (
            df.groupby(["modulo", "cluster_label"])
            .size()
            .reset_index(name="total")
        )
        trans_total = df.groupby("modulo").size().reset_index(name="total_trans")
        trans_cluster = trans_cluster.merge(trans_total, on="modulo")
        trans_cluster["pct"] = (trans_cluster["total"] / trans_cluster["total_trans"] * 100).round(1)
 
        fig = px.bar(
            trans_cluster,
            x="modulo",
            y="total",
            color="cluster_label",
            color_discrete_sequence=CLUSTER_PALETTE,
            text="pct",
            barmode="stack",
            height=480,
            labels={"total": "Comentarios", "modulo": "Transacción", "cluster_label": "Cluster"},
        )
        fig.update_traces(texttemplate="%{text:.0f}%", textposition="inside")
        fig.update_layout(
            plot_bgcolor="white", paper_bgcolor="white",
            font_family="Sora",
            xaxis_tickangle=-35,
            legend_title="Cluster",
        )
        st.plotly_chart(fig, use_container_width=True)
 
        # Heatmap transacción × cluster
        st.markdown("##### 🌡️ Heatmap: transacciones vs clusters")
        pivot = trans_cluster.pivot_table(
            index="modulo", columns="cluster_label", values="pct", fill_value=0
        )
        fig2 = px.imshow(
            pivot,
            color_continuous_scale="Blues",
            text_auto=".1f",
            height=400,
            labels=dict(color="% comentarios"),
        )
        fig2.update_layout(font_family="Sora", paper_bgcolor="white")
        st.plotly_chart(fig2, use_container_width=True)
 
    # ── Vista 3: Detalle de comentarios ───────────────────────────────────────
    elif vista == "Detalle de comentarios":
        st.markdown("#### 💬 Explorador de comentarios")
 
        cluster_opts = ["Todos"] + sorted(df["cluster"].unique().tolist()) if "cluster" in df.columns else ["Todos"]
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            sel_cluster = st.selectbox("Filtrar por cluster", cluster_opts)
        with col_f2:
            search = st.text_input("🔍 Buscar en comentarios", placeholder="Ej: error, no carga...")
 
        df_view = df.copy()
        if sel_cluster != "Todos":
            df_view = df_view[df_view["cluster"] == sel_cluster]
        if search:
            df_view = df_view[
                df_view["comentario"].str.contains(search, case=False, na=False)
            ]
 
        st.markdown(f"**{len(df_view):,}** comentarios encontrados")
 
        cols_show = [c for c in ["fecha", "canal", "modulo", "segmentocliente",
                                  "satisfaccion", "cluster_label", "comentario"] if c in df_view.columns]
        st.dataframe(
            df_view[cols_show].rename(columns={
                "fecha": "Fecha", "canal": "Canal", "modulo": "Transacción",
                "segmentocliente": "Segmento", "satisfaccion": "Satisfacción",
                "cluster_label": "Cluster", "comentario": "Comentario",
            }),
            use_container_width=True,
            height=450,
        )
 
 
# ═══════════════════════════════════════════════════════════════════════════════
# PÁGINA 3 — SIMULACIÓN
# ═══════════════════════════════════════════════════════════════════════════════
def render_simulacion():
    if not _check_ready():
        return
 
    df_all = _get_data()
    df = _render_filters(df_all, prefix="sim")
 
    st.markdown("# 📈 Simulador de Impacto en Satisfacción")
    st.markdown(
        "Explora cuántos comentarios negativos deben mejorar su calificación "
        "para alcanzar una meta de satisfacción objetivo."
    )
    _divider()
 
    if df.empty or "respuesta_num" not in df.columns:
        st.warning("No hay datos disponibles con los filtros seleccionados.")
        return
 
    total = len(df)
    cal_actual = df["respuesta_num"].mean()
    negativos = (df["respuesta_num"] <= 2).sum()
    pct_neg = negativos / total * 100
 
    # ── Métricas actuales ─────────────────────────────────────────────────────
    st.markdown("### 📊 Estado actual")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total comentarios", f"{total:,}")
    c2.metric("Calificación actual", f"{cal_actual:.3f}")
    c3.metric("Comentarios negativos", f"{negativos:,}")
    c4.metric("% Negativos", f"{pct_neg:.1f}%")
 
    _divider()
 
    # ── Controles de simulación ───────────────────────────────────────────────
    st.markdown("### 🎛️ Parámetros de simulación")
    col_a, col_b, col_c = st.columns(3)
 
    with col_a:
        meta = st.slider(
            "🎯 Calificación objetivo",
            min_value=float(round(cal_actual, 1)),
            max_value=5.0,
            value=min(cal_actual + 0.3, 5.0),
            step=0.05,
            format="%.2f",
        )
 
    with col_b:
        cal_nueva = st.slider(
            "⬆️ Nueva calificación para negativos",
            min_value=3,
            max_value=5,
            value=4,
            help="Calificación a la que subirían los comentarios negativos intervenidos",
        )
 
    with col_c:
        scope = st.selectbox(
            "📦 Aplicar sobre",
            ["Todos los negativos (1-2)", "Solo calificación 1", "Solo calificación 2"],
        )
 
    # ── Cálculo del simulador ─────────────────────────────────────────────────
    if scope == "Solo calificación 1":
        pool = df[df["respuesta_num"] == 1]
    elif scope == "Solo calificación 2":
        pool = df[df["respuesta_num"] == 2]
    else:
        pool = df[df["respuesta_num"] <= 2]
 
    pool_size = len(pool)
    otros = df[~df.index.isin(pool.index)]
    suma_otros = otros["respuesta_num"].sum()
 
    # Calcular cuántos necesito cambiar para llegar a la meta
    # meta = (suma_otros + n_cambiar * cal_nueva + (pool_size - n_cambiar) * cal_orig_prom) / total
    cal_pool_prom = pool["respuesta_num"].mean() if pool_size > 0 else 0
    # Despejando n_cambiar:
    # meta * total = suma_otros + n_cambiar * cal_nueva + pool_size * cal_pool_prom - n_cambiar * cal_pool_prom
    # meta * total - suma_otros - pool_size * cal_pool_prom = n_cambiar * (cal_nueva - cal_pool_prom)
    numerador = meta * total - suma_otros - pool_size * cal_pool_prom
    denominador = cal_nueva - cal_pool_prom if cal_nueva != cal_pool_prom else 0.001
    n_necesario = max(0, min(pool_size, int(np.ceil(numerador / denominador))))
 
    # Simular para distintos valores de n
    sim_points = list(range(0, pool_size + 1, max(1, pool_size // 50)))
    if pool_size not in sim_points:
        sim_points.append(pool_size)
 
    sim_results = []
    for n in sim_points:
        nueva_cal = (suma_otros + n * cal_nueva + (pool_size - n) * cal_pool_prom) / total
        sim_results.append({"n_mejorados": n, "calificacion": nueva_cal})
    sim_df = pd.DataFrame(sim_results)
 
    _divider()
    st.markdown("### 📉 Curva de impacto")
 
    fig = go.Figure()
 
    # Curva de simulación
    fig.add_trace(go.Scatter(
        x=sim_df["n_mejorados"],
        y=sim_df["calificacion"],
        mode="lines",
        name="Calificación simulada",
        line=dict(color=COLORS["secondary"], width=3),
        fill="tozeroy",
        fillcolor="rgba(0,102,179,0.08)",
    ))
 
    # Línea de meta
    fig.add_hline(
        y=meta,
        line_dash="dash",
        line_color=COLORS["success"],
        annotation_text=f"Meta: {meta:.2f}",
        annotation_position="top right",
        annotation_font_color=COLORS["success"],
    )
 
    # Línea actual
    fig.add_hline(
        y=cal_actual,
        line_dash="dot",
        line_color=COLORS["neutral"],
        annotation_text=f"Actual: {cal_actual:.3f}",
        annotation_position="bottom right",
    )
 
    # Punto de cruce
    if n_necesario <= pool_size:
        fig.add_vline(
            x=n_necesario,
            line_dash="dash",
            line_color=COLORS["warning"],
            annotation_text=f"Necesario: {n_necesario:,}",
            annotation_position="top left",
            annotation_font_color=COLORS["warning"],
        )
 
    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_family="Sora",
        height=380,
        xaxis_title="Comentarios negativos mejorados",
        yaxis_title="Calificación promedio resultante",
        yaxis=dict(range=[0, 5.3]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)
 
    # ── Resultado de la simulación ────────────────────────────────────────────
    _divider()
    st.markdown("### 🎯 Resultado de la simulación")
 
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Comentarios a mejorar", f"{n_necesario:,}", f"de {pool_size:,} posibles")
    r2.metric("% del pool negativo", f"{n_necesario/pool_size*100:.1f}%" if pool_size else "0%")
    r3.metric("Calificación final estimada", f"{meta:.2f}")
    delta_str = f"+{meta - cal_actual:.3f}"
    r4.metric("Incremento necesario", delta_str)
 
    if n_necesario == 0:
        st.success("✅ Ya se cumple la meta con los datos actuales.")
    elif n_necesario >= pool_size:
        st.warning(
            f"⚠️ Para alcanzar {meta:.2f} necesitarías mejorar **todos** los comentarios "
            f"negativos ({pool_size:,}) a calificación {cal_nueva}. Considera bajar la meta."
        )
    else:
        st.info(
            f"💡 Mejorando **{n_necesario:,} comentarios** ({n_necesario/pool_size*100:.1f}% "
            f"del pool negativo) de calificación ≤2 a {cal_nueva}, "
            f"la calificación promedio subiría de **{cal_actual:.3f}** a **{meta:.2f}**."
        )
 
    # ── Desglose por módulo ───────────────────────────────────────────────────
    if "modulo" in df.columns:
        _divider()
        st.markdown("### 🏷️ Negativos por transacción")
        mod_neg = (
            pool.groupby("modulo").size().reset_index(name="negativos")
            .sort_values("negativos", ascending=False)
        )
        mod_total = df.groupby("modulo").size().reset_index(name="total")
        mod_neg = mod_neg.merge(mod_total, on="modulo")
        mod_neg["pct_negativo"] = (mod_neg["negativos"] / mod_neg["total"] * 100).round(1)
 
        fig2 = px.bar(
            mod_neg.head(10),
            x="negativos", y="modulo",
            orientation="h",
            color="pct_negativo",
            color_continuous_scale=["#27AE60", "#F39C12", "#C0392B"],
            text=mod_neg.head(10)["pct_negativo"].apply(lambda x: f"{x:.0f}%"),
            height=380,
            labels={"negativos": "Comentarios negativos", "modulo": "", "pct_negativo": "% negativo"},
        )
        fig2.update_traces(textposition="outside")
        fig2.update_layout(
            plot_bgcolor="white", paper_bgcolor="white",
            font_family="Sora",
            yaxis=dict(categoryorder="total ascending"),
        )
        st.plotly_chart(fig2, use_container_width=True)
 
 
# ═══════════════════════════════════════════════════════════════════════════════
# PÁGINA 4 — REPORTES
# ═══════════════════════════════════════════════════════════════════════════════
def render_reportes():
    if not _check_ready():
        return
 
    df_all = _get_data()
    df = _render_filters(df_all, prefix="rep")
    cr = _get_cluster_result()
 
    st.markdown("# 📄 Reportes y Conclusiones")
    st.markdown("Genera y exporta el reporte completo del análisis para distribución a equipos.")
    _divider()
 
    if df.empty:
        st.warning("No hay datos con los filtros seleccionados.")
        return
 
    # ── Sección: resumen ejecutivo ────────────────────────────────────────────
    total = len(df)
    cal_prom = df["respuesta_num"].mean() if "respuesta_num" in df.columns else 0
    pct_neg = (df["respuesta_num"] <= 2).sum() / total * 100 if total else 0
    pct_pos = (df["respuesta_num"] >= 4).sum() / total * 100 if total else 0
    n_clusters = df["cluster"].nunique() if "cluster" in df.columns else 0
 
    st.markdown("### 📌 Resumen ejecutivo")
    col1, col2 = st.columns(2)
 
    with col1:
        st.markdown(f"""
        <div style='background:white; border-radius:12px; padding:1.2rem 1.5rem;
                    box-shadow:0 2px 8px rgba(0,0,0,0.07); margin-bottom:1rem'>
            <b style='color:#003057; font-size:1rem'>📊 Métricas generales</b><br><br>
            • <b>Comentarios analizados:</b> {total:,}<br>
            • <b>Calificación promedio:</b> {cal_prom:.3f} / 5.0<br>
            • <b>Comentarios positivos (4-5):</b> {pct_pos:.1f}%<br>
            • <b>Comentarios negativos (1-2):</b> {pct_neg:.1f}%<br>
            • <b>Clusters identificados:</b> {n_clusters}<br>
        </div>
        """, unsafe_allow_html=True)
 
    with col2:
        # Alertas automáticas
        alertas = _generate_alerts(df)
        alert_html = "<br>".join([f"{'🔴' if a['nivel']=='alto' else '🟡'} {a['mensaje']}" for a in alertas])
        st.markdown(f"""
        <div style='background:white; border-radius:12px; padding:1.2rem 1.5rem;
                    box-shadow:0 2px 8px rgba(0,0,0,0.07); margin-bottom:1rem;
                    border-left:4px solid #E08A00'>
            <b style='color:#003057; font-size:1rem'>⚠️ Alertas detectadas</b><br><br>
            {alert_html if alertas else "✅ Sin alertas críticas en el período analizado."}
        </div>
        """, unsafe_allow_html=True)
 
    _divider()
 
    # ── Categorización por cluster ────────────────────────────────────────────
    st.markdown("### Categorización por cluster")
    if cr and cr.cluster_summary is not None:
        st.dataframe(
            cr.cluster_summary.rename(columns={
                "cluster": "Cluster", "cluster_label": "Etiqueta",
                "total_comentarios": "Total", "calificacion_promedio": "Calif. prom.",
                "canal_dominante": "Canal", "pct_negativos": "% Negativos",
            }).style
            .background_gradient(subset=["Total"], cmap="Blues")
            .background_gradient(subset=["% Negativos"], cmap="Reds")
            .format({"Calif. prom.": "{:.2f}", "% Negativos": "{:.1f}%"}),
            use_container_width=True,
            hide_index=True,
        )
 
    _divider()
 
    # ── Conclusiones automáticas ──────────────────────────────────────────────
    st.markdown("### Conclusiones automáticas")
    conclusiones = _generate_conclusions(df, cr)
    for i, c in enumerate(conclusiones, 1):
        st.markdown(f"""
        <div style='background:white; border-radius:10px; padding:1rem 1.2rem;
                    border-left:4px solid {COLORS["secondary"]};
                    box-shadow:0 2px 6px rgba(0,0,0,0.05); margin-bottom:0.7rem'>
            <b style='color:#003057'>{i}.</b> {c}
        </div>
        """, unsafe_allow_html=True)
 
    _divider()
 
    # ── Exportar reporte ──────────────────────────────────────────────────────
    st.markdown("### Exportar reporte")
    col_xl, col_csv = st.columns(2)
 
    with col_xl:
        excel_bytes = _build_excel_report(df, cr, conclusiones, alertas)
        st.download_button(
            label="⬇️ Descargar reporte Excel",
            data=excel_bytes,
            file_name=f"reporte_encuestas_{date.today().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
 
    with col_csv:
        cols_export = [c for c in ["fecha", "canal", "modulo", "segmentocliente",
                                    "respuesta_num", "satisfaccion", "cluster",
                                    "cluster_label", "comentario"] if c in df.columns]
        csv_bytes = df[cols_export].to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="⬇️ Descargar CSV comentarios clusterizados",
            data=csv_bytes,
            file_name=f"comentarios_clusters_{date.today().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True,
        )
 
 
# ─── Helpers internos de reportes ────────────────────────────────────────────
def _generate_alerts(df: pd.DataFrame) -> list:
    """Genera alertas automáticas basadas en el DataFrame filtrado."""
    alerts = []
    if "respuesta_num" not in df.columns or len(df) == 0:
        return alerts
 
    total = len(df)
    pct_neg = (df["respuesta_num"] <= 2).sum() / total * 100
 
    if pct_neg > 40:
        alerts.append({"nivel": "alto", "mensaje": f"El {pct_neg:.1f}% de los comentarios son negativos (1-2). Nivel crítico."})
    elif pct_neg > 20:
        alerts.append({"nivel": "medio", "mensaje": f"El {pct_neg:.1f}% de los comentarios son negativos. Requiere atención."})
 
    if "modulo" in df.columns:
        mod_neg = df[df["respuesta_num"] <= 2].groupby("modulo").size()
        mod_total = df.groupby("modulo").size()
        mod_pct = (mod_neg / mod_total * 100).dropna().sort_values(ascending=False)
        if len(mod_pct) > 0 and mod_pct.iloc[0] > 50:
            alerts.append({
                "nivel": "alto",
                "mensaje": f"Transacción '{mod_pct.index[0]}' tiene {mod_pct.iloc[0]:.0f}% de comentarios negativos.",
            })
 
    cal_prom = df["respuesta_num"].mean()
    if cal_prom < 3.0:
        alerts.append({"nivel": "alto", "mensaje": f"Calificación promedio crítica: {cal_prom:.2f}/5."})
    elif cal_prom < 3.8:
        alerts.append({"nivel": "medio", "mensaje": f"Calificación promedio por debajo del objetivo: {cal_prom:.2f}/5."})
 
    return alerts
 
 
def _generate_conclusions(df: pd.DataFrame, cr) -> list:
    """Genera conclusiones textuales automáticas del análisis."""
    conclusions = []
    if len(df) == 0:
        return ["No hay datos suficientes para generar conclusiones."]
 
    total = len(df)
    cal_prom = df["respuesta_num"].mean() if "respuesta_num" in df.columns else 0
    pct_neg = (df["respuesta_num"] <= 2).sum() / total * 100 if total else 0
    pct_pos = (df["respuesta_num"] >= 4).sum() / total * 100 if total else 0
 
    conclusions.append(
        f"Del total de {total:,} comentarios analizados, el {pct_pos:.1f}% corresponde a experiencias "
        f"positivas (calificación 4-5) y el {pct_neg:.1f}% a experiencias negativas (1-2), con una "
        f"calificación promedio de {cal_prom:.2f}/5."
    )
 
    if "modulo" in df.columns:
        top_neg = (
            df[df["respuesta_num"] <= 2].groupby("modulo").size()
            .sort_values(ascending=False)
        )
        if len(top_neg) > 0:
            conclusions.append(
                f"La transacción con mayor concentración de comentarios negativos es "
                f"'{top_neg.index[0]}' con {top_neg.iloc[0]:,} quejas registradas, "
                f"lo que sugiere una oportunidad prioritaria de mejora en ese flujo."
            )
 
    if "canal" in df.columns and "respuesta_num" in df.columns:
        canal_avg = df.groupby("canal")["respuesta_num"].mean()
        if len(canal_avg) > 1:
            mejor = canal_avg.idxmax()
            peor = canal_avg.idxmin()
            conclusions.append(
                f"En cuanto a canales, {mejor} presenta la mejor calificación promedio "
                f"({canal_avg[mejor]:.2f}), mientras que {peor} requiere mayor atención "
                f"({canal_avg[peor]:.2f})."
            )
 
    if cr and cr.n_clusters > 0:
        conclusions.append(
            f"El análisis de clustering identificó {cr.n_clusters} grupos temáticos distintos "
            f"en los comentarios (Silhouette Score: {cr.silhouette:.3f}), lo que permite "
            f"priorizar acciones por categoría de inconveniente."
        )
 
    if pct_neg > 20:
        conclusions.append(
            f"Se recomienda escalar el análisis de los {int(total * pct_neg / 100):,} comentarios "
            f"negativos a los equipos responsables de cada transacción para implementar "
            f"acciones preventivas antes del próximo período de medición."
        )
 
    return conclusions
 
 
def _build_excel_report(df: pd.DataFrame, cr, conclusions: list, alerts: list) -> bytes:
    """Construye un reporte Excel con múltiples hojas."""
    output = BytesIO()
    try:
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
 
            # Hoja 1: Resumen
            resumen_data = {
                "Métrica": [
                    "Total comentarios", "Calificación promedio",
                    "% Positivos (4-5)", "% Negativos (1-2)", "Clusters identificados"
                ],
                "Valor": [
                    len(df),
                    round(df["respuesta_num"].mean(), 3) if "respuesta_num" in df.columns else "-",
                    f"{(df['respuesta_num'] >= 4).sum() / len(df) * 100:.1f}%" if "respuesta_num" in df.columns else "-",
                    f"{(df['respuesta_num'] <= 2).sum() / len(df) * 100:.1f}%" if "respuesta_num" in df.columns else "-",
                    df["cluster"].nunique() if "cluster" in df.columns else "-",
                ]
            }
            pd.DataFrame(resumen_data).to_excel(writer, sheet_name="Resumen", index=False)
 
            # Hoja 2: Clusters
            if cr and cr.cluster_summary is not None:
                cr.cluster_summary.to_excel(writer, sheet_name="Clusters", index=False)
 
            # Hoja 3: Comentarios clusterizados
            cols = [c for c in ["fecha", "canal", "modulo", "segmentocliente",
                                  "respuesta_num", "satisfaccion", "cluster",
                                  "cluster_label", "comentario"] if c in df.columns]
            df[cols].to_excel(writer, sheet_name="Comentarios", index=False)
 
            # Hoja 4: Conclusiones
            conclusiones_df = pd.DataFrame({
                "N°": range(1, len(conclusions) + 1),
                "Conclusión": conclusions,
            })
            conclusiones_df.to_excel(writer, sheet_name="Conclusiones", index=False)
 
            # Hoja 5: Alertas
            if alerts:
                alertas_df = pd.DataFrame(alerts)
                alertas_df.to_excel(writer, sheet_name="Alertas", index=False)
 
    except Exception as e:
        st.warning(f"Error generando Excel: {e}. Revisa que openpyxl esté instalado.")
 
    return output.getvalue()