"""
reports_formats.py
------------------
Exportador de reportes a PDF con formato profesional.
Incluye todas las secciones que se muestran en la UI de Reportes:
  - Encabezado y metricas
  - Estadisticas adicionales (canal, dias, transaccion/segmento)
  - Resumen del Analisis (Diagnostico, Impacto, Temas, Recomendaciones, Plan de Accion)
  - Tabla de categorizacion (top 10 con calificacion promedio)
  - Ejemplos de comentarios (top 10)

Autor: Practica Profesional PROTECCION
"""

import io
import re
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch, cm
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph,
        Spacer, PageBreak, HRFlowable,
    )
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


# ---------------------------------------------------------------------------
# Colores corporativos
# ---------------------------------------------------------------------------
_C_AZUL      = '#0066B3'
_C_AZUL_OSC  = '#003057'
_C_GRIS      = '#666666'
_C_GRIS_CLR  = '#F4F6FB'
_C_ROJO      = '#DC2626'
_C_AMARILLO  = '#D97706'
_C_VERDE     = '#16A34A'
_C_BORDE     = '#E5E7EB'


class ReportPDFExporter:
    """Exporta reportes ejecutivos a PDF."""

    def __init__(self):
        if not REPORTLAB_AVAILABLE:
            raise ImportError("reportlab no esta instalado. pip install reportlab")
        self.styles = getSampleStyleSheet()
        self._init_styles()

    # ── Estilos ──────────────────────────────────────────────────────────────

    def _init_styles(self):
        RL = lambda h: colors.HexColor(h)
        add = self.styles.add

        add(ParagraphStyle('RPTitulo',   parent=self.styles['Normal'],
            fontSize=20, textColor=RL(_C_AZUL_OSC), fontName='Helvetica-Bold',
            alignment=TA_CENTER, spaceAfter=4))
        add(ParagraphStyle('RPSubtitle', parent=self.styles['Normal'],
            fontSize=10, textColor=RL(_C_GRIS), alignment=TA_CENTER,
            fontName='Helvetica', spaceAfter=4))
        add(ParagraphStyle('RPSeccion',  parent=self.styles['Normal'],
            fontSize=13, textColor=RL(_C_AZUL), fontName='Helvetica-Bold',
            spaceBefore=14, spaceAfter=6))
        add(ParagraphStyle('RPSubsec',   parent=self.styles['Normal'],
            fontSize=11, textColor=RL(_C_AZUL), fontName='Helvetica-Bold',
            spaceBefore=10, spaceAfter=4))
        add(ParagraphStyle('RPBody',     parent=self.styles['Normal'],
            fontSize=9, leading=14, textColor=colors.HexColor('#333333'),
            spaceAfter=4, alignment=TA_JUSTIFY))
        add(ParagraphStyle('RPBullet',   parent=self.styles['Normal'],
            fontSize=9, leading=14, textColor=colors.HexColor('#333333'),
            leftIndent=12, spaceAfter=3))
        add(ParagraphStyle('RPCaption',  parent=self.styles['Normal'],
            fontSize=8, textColor=RL(_C_GRIS), alignment=TA_CENTER,
            fontName='Helvetica'))
        add(ParagraphStyle('RPComenta',  parent=self.styles['Normal'],
            fontSize=9, textColor=colors.HexColor('#333333'),
            leftIndent=10, spaceAfter=5, fontName='Helvetica'))
        add(ParagraphStyle('RPMetLbl',   parent=self.styles['Normal'],
            fontSize=8, textColor=RL(_C_GRIS), alignment=TA_CENTER))
        add(ParagraphStyle('RPMetVal',   parent=self.styles['Normal'],
            fontSize=16, textColor=RL(_C_AZUL), alignment=TA_CENTER,
            fontName='Helvetica-Bold'))
        add(ParagraphStyle('RPCatNom',   parent=self.styles['Normal'],
            fontSize=9, fontName='Helvetica-Bold',
            textColor=RL(_C_AZUL_OSC)))

    # ── Helpers internos ─────────────────────────────────────────────────────

    def _hr(self):
        return HRFlowable(width='100%', thickness=0.5,
                          color=colors.HexColor(_C_BORDE))

    def _bold_parens(self, text: str) -> str:
        """Pone en negrilla el contenido entre parentesis."""
        return re.sub(r'\(([^)]+)\)', r'<b>(\1)</b>', text)

    def _bold_labels(self, text: str) -> str:
        """Pone en negrilla el texto que precede a ':' en cada linea."""
        lines = text.split('\n')
        result = []
        for line in lines:
            if ':' in line:
                idx = line.index(':')
                label = line[:idx]
                rest  = line[idx:]  # incluye el ':'
                # Solo negrilla si el label es razonablemente corto (no una frase larga)
                if len(label.strip()) <= 60 and label.strip():
                    line = f"<b>{label}</b>{rest}"
            result.append(line)
        return '\n'.join(result)

    def _clean(self, html: str) -> str:
        """Quita etiquetas HTML y normaliza espacios."""
        t = re.sub(r'<br\s*/?>', '\n', html or '')
        t = re.sub(r'&nbsp;', ' ', t)
        t = re.sub(r'<[^>]+>', '', t)
        return t.strip()

    def _li_items(self, html: str) -> List[str]:
        """Extrae items de <li> y los devuelve limpios."""
        items = re.findall(r'<li>(.*?)</li>', html or '', re.DOTALL)
        if items:
            return ['- ' + self._clean(it) for it in items]
        # fallback: lineas del texto plano
        return [l.strip() for l in self._clean(html).split('\n') if l.strip()]

    def _blocks(self, html: str) -> List[str]:
        """Divide por <br/><br/> (bloques de seccion) y limpia cada uno."""
        partes = re.split(r'<br\s*/?>\s*<br\s*/?>', html or '')
        return [self._clean(p) for p in partes if self._clean(p)]

    def _sat(self, df, col_num='respuesta_num'):
        if col_num in df.columns and len(df) > 0:
            return ((df[col_num] - 1) * 25).mean()
        return 0.0

    def _metric_table(self, pairs: List[tuple], col_w=None) -> Table:
        """
        Crea una tabla de metricas tipo tarjeta.
        pairs = [(label, valor), ...]
        """
        n = len(pairs)
        w = col_w or (6.5 / n * inch)
        data = [
            [Paragraph(lbl, self.styles['RPMetLbl']) for lbl, _ in pairs],
            [Paragraph(str(val), self.styles['RPMetVal']) for _, val in pairs],
        ]
        t = Table(data, colWidths=[w] * n)
        t.setStyle(TableStyle([
            ('BACKGROUND',    (0, 0), (-1, 0), colors.HexColor(_C_GRIS_CLR)),
            ('ALIGN',         (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING',    (0, 0), (-1, 0),  10),
            ('BOTTOMPADDING', (0, 0), (-1, 0),  10),
            ('TOPPADDING',    (0, 1), (-1, 1),  14),
            ('BOTTOMPADDING', (0, 1), (-1, 1),  14),
            ('BOX',           (0, 0), (-1, -1), 0.5, colors.HexColor(_C_BORDE)),
            ('GRID',          (0, 0), (-1, -1), 0.5, colors.HexColor(_C_BORDE)),
        ]))
        return t

    def _df_table(self, df: pd.DataFrame, col_widths=None) -> Table:
        """Convierte un DataFrame a tabla ReportLab."""
        data = [list(df.columns)] + [list(row) for _, row in df.iterrows()]
        n = len(df.columns)
        w = col_widths or [(6.5 / n * inch)] * n
        t = Table(data, colWidths=w, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND',    (0, 0), (-1, 0),  colors.HexColor('#C9D945')),
            ('TEXTCOLOR',     (0, 0), (-1, 0),  colors.HexColor(_C_AZUL_OSC)),
            ('FONTNAME',      (0, 0), (-1, 0),  'Helvetica-Bold'),
            ('FONTSIZE',      (0, 0), (-1, -1), 8),
            ('ALIGN',         (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
            ('ROWBACKGROUNDS',(0, 1), (-1, -1), [colors.white, colors.HexColor(_C_GRIS_CLR)]),
            ('GRID',          (0, 0), (-1, -1), 0.4, colors.HexColor(_C_BORDE)),
            ('TOPPADDING',    (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING',   (0, 0), (-1, -1), 6),
            ('RIGHTPADDING',  (0, 0), (-1, -1), 6),
        ]))
        return t

    # ── Export principal ──────────────────────────────────────────────────────

    def _make_on_page(self, logo_path: str):
        """Retorna un callback onPage que dibuja el logo en cada página."""
        from reportlab.lib.units import cm
        from pathlib import Path

        logo_exists = Path(logo_path).exists()

        def on_page(canvas, doc):
            canvas.saveState()
            if logo_exists:
                try:
                    # Esquina superior derecha: x desde el borde derecho, y desde arriba
                    page_w, page_h = doc.pagesize
                    logo_w = 3.5 * cm
                    logo_h = 1.2 * cm
                    x = page_w - logo_w - 1.2 * cm
                    y = page_h - logo_h - 0.6 * cm
                    canvas.drawImage(
                        logo_path, x, y,
                        width=logo_w, height=logo_h,
                        preserveAspectRatio=True, mask='auto'
                    )
                except Exception:
                    pass  # Si falla el logo, el PDF se genera igual
            canvas.restoreState()

        return on_page

    def export_to_pdf(self, report_data: Dict) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer, pagesize=A4,
            rightMargin=1.8*cm, leftMargin=1.8*cm,
            topMargin=2*cm,     bottomMargin=2*cm,
        )

        story = []
        df_all      = report_data.get('df_all')
        filtro_tipo  = report_data.get('filtro_tipo')
        filtro_valor = report_data.get('filtro_valor')
        flags        = report_data.get('pdf_flags', {})
        metrics      = report_data['metrics']
        es_filtrado  = bool(filtro_tipo and filtro_valor)

        # ── 1. Encabezado ─────────────────────────────────────────────────────
        story.extend(self._seccion_encabezado(report_data))

        # ── 2. Metricas principales ───────────────────────────────────────────
        story.append(Paragraph("Datos Generales de las Encuestas", self.styles['RPSeccion']))
        story.extend(self._seccion_metricas(metrics, es_filtrado))
        story.append(Spacer(1, 0.2*inch))
        story.append(self._hr())

        # ── 3. Estadisticas adicionales ───────────────────────────────────────
        if df_all is not None and 'respuesta_num' in df_all.columns:
            story.extend(self._seccion_estadisticas(
                df_all, filtro_tipo, filtro_valor, flags, es_filtrado
            ))
            story.append(self._hr())

        # ── 4. Resumen del Analisis ───────────────────────────────────────────
        if report_data.get('summary'):
            story.append(PageBreak())
            story.extend(self._seccion_resumen(
                report_data['summary'], filtro_tipo, filtro_valor
            ))
            story.append(self._hr())

        # ── 5. Categorizacion ─────────────────────────────────────────────────
        from reportlab.platypus import KeepTogether
        cats_elements = (
            [Paragraph("Categorización de Encuestas con Comentarios",
                        self.styles['RPSeccion'])]
            + self._seccion_categorias(report_data['categories'])
            + [Spacer(1, 0.2*inch)]
        )
        story.append(KeepTogether(cats_elements))

        # ── 6. Ejemplos de comentarios ────────────────────────────────────────
        if report_data['categories']:
            story.append(PageBreak())
            story.extend(self._seccion_ejemplos(report_data['categories']))

        # ── 7. Pie de pagina ──────────────────────────────────────────────────
        story.append(Spacer(1, 0.4*inch))
        story.append(self._hr())
        story.append(Paragraph(
            f"Reporte generado el {report_data['fecha_generacion']} | PROTECCIÓN AFP",
            self.styles['RPCaption']
        ))

        on_page = self._make_on_page("app/assets/logoPDF.jpg")
        doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
        pdf = buffer.getvalue()
        buffer.close()
        return pdf

    # ── Secciones ─────────────────────────────────────────────────────────────

    def _seccion_encabezado(self, report_data: Dict) -> List:
        e = []
        metrics = report_data['metrics']
        e.append(Paragraph(
            f"Reporte Ejecutivo",
            self.styles['RPTitulo']
        ))
        e.append(Spacer(1, 0.15*inch))
        e.append(Paragraph(
            f"<b><font color='{_C_AZUL}'>{report_data['titulo']}</font></b>",
            self.styles['RPSubtitle']
        ))
        e.append(Paragraph(
            "Portal Afiliados - Canales Digitales",
            self.styles['RPSubtitle']
        ))
        e.append(Paragraph(metrics.periodo, self.styles['RPSubtitle']))
        filtro_txt = report_data['filtro_info']
        # Poner el label antes de los dos puntos en negrilla y con tilde
        if ':' in filtro_txt:
            idx = filtro_txt.index(':')
            label = filtro_txt[:idx].strip()
            valor = filtro_txt[idx+1:].strip()
            label_tildes = {
                'Modulo': 'Módulo', 'modulo': 'Módulo',
                'Segmento': 'Segmento', 'Canal': 'Canal',
            }.get(label, label)
            filtro_txt = f"<b>{label_tildes}:</b> {valor}"
        e.append(Paragraph(filtro_txt, self.styles['RPSubtitle']))
        e.append(Spacer(1, 0.15*inch))
        e.append(self._hr())
        e.append(Spacer(1, 0.1*inch))
        return e

    def _seccion_metricas(self, metrics, es_filtrado: bool) -> List:
        e = []
        if es_filtrado:
            pares = [
                ("Total Encuestas",         f"{metrics.total_encuestas:,}"),
                ("Con Comentarios",          f"{metrics.encuestas_con_comentarios:,}"),
                ("Satisfacción Promedio",    f"{metrics.satisfaccion_promedio:.2f}/100"),
                ("Satisfacción Total",       f"{metrics.satisfaccion_promedio_total:.2f}/100"),
                ("Peso en Total",            f"{metrics.peso_satisfaccion_total:.2f}%"),
            ]
        else:
            pares = [
                ("Total Encuestas",         f"{metrics.total_encuestas:,}"),
                ("Con Comentarios",          f"{metrics.encuestas_con_comentarios:,}"),
                ("Satisfacción Promedio",    f"{metrics.satisfaccion_promedio:.2f}/100"),
                ("Satisfacción PORTAL",      f"{metrics.satisfaccion_portal:.2f}/100"),
                ("Satisfacción APP",         f"{metrics.satisfaccion_app:.2f}/100"),
            ]
        e.append(self._metric_table(pares))
        return e

    def _seccion_estadisticas(self, df_all, filtro_tipo, filtro_valor,
                               flags: Dict, es_filtrado: bool) -> List:
        e = []

        # Filtrar df al subconjunto si hay filtro
        if es_filtrado and filtro_tipo in df_all.columns:
            df = df_all[df_all[filtro_tipo] == filtro_valor].copy()
        else:
            df = df_all.copy()

        total = len(df)
        if total == 0:
            return e

        e.append(Spacer(1, 0.15*inch))

        # ── Distribucion por Canal ────────────────────────────────────────────
        if filtro_tipo in (None, 'modulo', 'segmentocliente') and 'canal' in df.columns:
            e.append(Paragraph("Distribución por Canal", self.styles['RPSubsec']))
            df_p = df[df['canal'] == 'PORTAL']
            df_a = df[df['canal'] == 'APP']

            filas_canal = [
                ['Canal', 'Número de Encuestas', 'Peso en Satisfacción Total', 'Satisfacción Promedio'],
                [
                    'PORTAL',
                    f"{len(df_p):,}",
                    f"{len(df_p)/total*100:.2f}%",
                    f"{self._sat(df_p):.2f}/100",
                ],
                [
                    'APP',
                    f"{len(df_a):,}",
                    f"{len(df_a)/total*100:.2f}%",
                    f"{self._sat(df_a):.2f}/100",
                ],
            ]
            t = Table(filas_canal,
                      colWidths=[1.5*inch, 1.8*inch, 2*inch, 1.7*inch])
            t.setStyle(TableStyle([
                ('BACKGROUND',    (0, 0), (-1, 0),  colors.HexColor('#C9D945')),
                ('TEXTCOLOR',     (0, 0), (-1, 0),  colors.HexColor(_C_AZUL_OSC)),
                ('FONTNAME',      (0, 0), (-1, 0),  'Helvetica-Bold'),
                ('FONTSIZE',      (0, 0), (-1, -1), 8),
                ('ALIGN',         (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN',        (0, 0), (-1, -1), 'MIDDLE'),
                ('ROWBACKGROUNDS',(0, 1), (-1, -1), [colors.white, colors.HexColor(_C_GRIS_CLR)]),
                ('GRID',          (0, 0), (-1, -1), 0.4, colors.HexColor(_C_BORDE)),
                ('TOPPADDING',    (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ]))
            e.append(t)
            e.append(Spacer(1, 0.15*inch))

        elif filtro_tipo == 'canal':
            # Para Canal: distribucion por Transaccion y Segmento
            for col, lbl in [('modulo', 'Transacción'), ('segmentocliente', 'Segmento')]:
                if col not in df.columns:
                    continue
                e.append(Paragraph(f"Distribucion por {lbl}", self.styles['RPSubsec']))
                agg = df.groupby(col).agg(
                    n=('respuesta_num', 'count'),
                    sat=('respuesta_num', lambda x: ((x-1)*25).mean())
                ).reset_index().sort_values('n', ascending=False)
                rows = [['Nombre', 'Encuestas', '% del total', 'Satisfacción']]
                for _, r in agg.iterrows():
                    rows.append([
                        str(r[col])[:40],
                        f"{int(r['n']):,}",
                        f"{r['n']/total*100:.1f}%",
                        f"{r['sat']:.2f}/100"
                    ])
                t = Table(rows, colWidths=[3.5*inch, 1*inch, 1*inch, 1*inch], repeatRows=1)
                t.setStyle(TableStyle([
                    ('BACKGROUND',    (0,0),(-1,0),   colors.HexColor('#C9D945')),
                    ('TEXTCOLOR',     (0,0),(-1,0),   colors.HexColor(_C_AZUL_OSC)),
                    ('FONTNAME',      (0,0),(-1,0),   'Helvetica-Bold'),
                    ('FONTSIZE',      (0,0),(-1,-1),  8),
                    ('ALIGN',         (1,0),(-1,-1),  'CENTER'),
                    ('ROWBACKGROUNDS',(0,1),(-1,-1),  [colors.white, colors.HexColor(_C_GRIS_CLR)]),
                    ('GRID',          (0,0),(-1,-1),  0.4, colors.HexColor(_C_BORDE)),
                    ('TOPPADDING',    (0,0),(-1,-1),  5),
                    ('BOTTOMPADDING', (0,0),(-1,-1),  5),
                ]))
                e.append(t)
                e.append(Spacer(1, 0.15*inch))

        # ── Dias con mayor/menor satisfaccion ─────────────────────────────────
        if 'fecha' in df.columns:
            df['_fd'] = pd.to_datetime(df['fecha'], errors='coerce').dt.date
            nu = df['_fd'].dropna().nunique()
            if nu > 1:
                e.append(Paragraph(
                    "Días con Mayor y Menor Satisfacción",
                    self.styles['RPSubsec']
                ))

                def _mp(df_sub):
                    a = (df_sub.groupby('_fd')['respuesta_num']
                         .apply(lambda x: ((x-1)*25).mean())
                         .reset_index())
                    a.columns = ['f', 's']
                    a = a.dropna()
                    if len(a) == 0:
                        return '-', 0, '-', 0
                    return (
                        a.loc[a.s.idxmax(), 'f'].strftime('%d/%m/%Y'),
                        a.s.max(),
                        a.loc[a.s.idxmin(), 'f'].strftime('%d/%m/%Y'),
                        a.s.min(),
                    )

                filas_dias = [['Dimensión', 'Mayor Satisfacción', 'Menor Satisfacción']]
                m_t, sm_t, p_t, sp_t = _mp(df)
                filas_dias.append(['Total',
                    f"{m_t} ({sm_t:.2f}/100)", f"{p_t} ({sp_t:.2f}/100)"])
                if 'canal' in df.columns:
                    for cn in ['PORTAL', 'APP']:
                        df_c = df[df['canal'] == cn]
                        m, sm, p, sp = _mp(df_c)
                        if m != '-':
                            filas_dias.append([cn,
                                f"{m} ({sm:.2f}/100)", f"{p} ({sp:.2f}/100)"])
                t = Table(filas_dias, colWidths=[1.5*inch, 2.5*inch, 2.5*inch])
                t.setStyle(TableStyle([
                    ('BACKGROUND',    (0,0),(-1,0),  colors.HexColor('#C9D945')),
                    ('TEXTCOLOR',     (0,0),(-1,0),  colors.HexColor(_C_AZUL_OSC)),
                    ('FONTNAME',      (0,0),(-1,0),  'Helvetica-Bold'),
                    ('FONTSIZE',      (0,0),(-1,-1), 8),
                    ('ALIGN',         (0,0),(-1,-1), 'CENTER'),
                    ('ROWBACKGROUNDS',(0,1),(-1,-1), [colors.white, colors.HexColor(_C_GRIS_CLR)]),
                    ('GRID',          (0,0),(-1,-1), 0.4, colors.HexColor(_C_BORDE)),
                    ('TOPPADDING',    (0,0),(-1,-1), 5),
                    ('BOTTOMPADDING',(0,0),(-1,-1),  5),
                ]))
                e.append(t)
                e.append(Spacer(1, 0.1*inch))

                # Tabla completa x dia (solo si toggle activo)
                if flags.get('show_tabla_dias'):
                    e.append(Paragraph(
                        "Tabla de Satisfacción Total x Día",
                        self.styles['RPSubsec']
                    ))
                    daily = []
                    for fecha in sorted(df['_fd'].dropna().unique()):
                        dd = df[df['_fd'] == fecha]
                        dp = dd[dd['canal'] == 'PORTAL'] if 'canal' in dd.columns else dd.iloc[0:0]
                        da = dd[dd['canal'] == 'APP']    if 'canal' in dd.columns else dd.iloc[0:0]
                        daily.append({
                            'Fecha':                 str(fecha.strftime('%d/%m/%Y') if hasattr(fecha, 'strftime') else fecha),
                            'Satisfacción PORTAL':   f"{self._sat(dp):.2f}/100",
                            'Satisfacción APP':      f"{self._sat(da):.2f}/100",
                            'Satisfacción Total':    f"{self._sat(dd):.2f}/100",
                        })
                    if daily:
                        df_daily = pd.DataFrame(daily)
                        e.append(self._df_table(
                            df_daily,
                            col_widths=[1.5*inch, 1.5*inch, 1.5*inch, 2*inch]
                        ))
                        e.append(Spacer(1, 0.1*inch))

        # ── Mayor/Menor por Transaccion y Segmento ────────────────────────────
        dims_map = {
            None:              [('modulo','Transacción'), ('segmentocliente','Segmento')],
            'modulo':          [('segmentocliente','Segmento'), ('canal','Canal')],
            'segmentocliente': [('modulo','Transacción'), ('canal','Canal')],
            'canal':           [('modulo','Transacción'), ('segmentocliente','Segmento')],
        }
        dims = dims_map.get(filtro_tipo, [])

        flag_key_map = {
            'modulo':          'show_tabla_transaccion',
            'segmentocliente': 'show_tabla_segmento',
        }

        for col_dim, label_dim in dims:
            if col_dim not in df.columns:
                continue
            agg = (df.groupby(col_dim)
                   .agg(sat=('respuesta_num', lambda x: ((x-1)*25).mean()),
                        n=('respuesta_num', 'count'))
                   .reset_index())
            agg = agg[agg['n'] >= 5]
            if len(agg) < 2:
                continue

            mejor = agg.loc[agg.sat.idxmax()]
            peor  = agg.loc[agg.sat.idxmin()]

            e.append(Paragraph(
                f"Mayor y Menor Satisfacción por {label_dim}",
                self.styles['RPSubsec']
            ))
            filas_rk = [
                ['', 'Nombre', 'Satisfacción', 'Encuestas'],
                ['Mayor', str(mejor[col_dim])[:40], f"{mejor.sat:.2f}/100", f"{int(mejor.n):,}"],
                ['Menor', str(peor[col_dim])[:40],  f"{peor.sat:.2f}/100",  f"{int(peor.n):,}"],
            ]
            t = Table(filas_rk, colWidths=[0.8*inch, 3.5*inch, 1.2*inch, 1*inch])
            t.setStyle(TableStyle([
                ('BACKGROUND',    (0,0),(-1,0),  colors.HexColor('#C9D945')),
                ('TEXTCOLOR',     (0,0),(-1,0),  colors.HexColor(_C_AZUL_OSC)),
                ('FONTNAME',      (0,0),(-1,0),  'Helvetica-Bold'),
                ('FONTSIZE',      (0,0),(-1,-1), 8),
                ('ALIGN',         (0,0),(-1,-1), 'CENTER'),
                ('ALIGN',         (1,1),(1,-1),  'LEFT'),
                ('TEXTCOLOR',     (0,1),(0,1),   colors.HexColor(_C_VERDE)),
                ('TEXTCOLOR',     (0,2),(0,2),   colors.HexColor(_C_ROJO)),
                ('FONTNAME',      (0,1),(0,-1),  'Helvetica-Bold'),
                ('ROWBACKGROUNDS',(0,1),(-1,-1), [colors.white, colors.HexColor(_C_GRIS_CLR)]),
                ('GRID',          (0,0),(-1,-1), 0.4, colors.HexColor(_C_BORDE)),
                ('TOPPADDING',    (0,0),(-1,-1), 5),
                ('BOTTOMPADDING',(0,0),(-1,-1),  5),
            ]))
            e.append(t)
            e.append(Spacer(1, 0.1*inch))

            # Tabla de resumen (solo si toggle activo)
            flag_key = flag_key_map.get(col_dim)
            # Para reporte general los flags usan claves sin sufijo
            show_tabla = flags.get(f'show_tabla_{col_dim}', False) or \
                         (flag_key and flags.get(flag_key, False))
            if show_tabla:
                e.append(Paragraph(
                    f"Tabla de Resumen por {label_dim}",
                    self.styles['RPSubsec']
                ))
                agg2 = (df.groupby(col_dim)
                        .agg(total=('respuesta_num','count'),
                             con_com=('comentario', lambda x: x.notna().sum()
                                      if 'comentario' in df.columns else 0),
                             sat=('respuesta_num', lambda x: ((x-1)*25).mean()))
                        .reset_index()
                        .rename(columns={
                            col_dim: label_dim,
                            'total': 'Total Encuestas',
                            'con_com': 'Con Comentarios',
                            'sat': 'Satisfacción Promedio',
                        })
                        .sort_values('Satisfacción Promedio', ascending=False))
                agg2['Satisfacción Promedio'] = agg2['Satisfacción Promedio'].map('{:.2f}/100'.format)
                agg2['Total Encuestas']       = agg2['Total Encuestas'].map('{:,}'.format)
                agg2['Con Comentarios']       = agg2['Con Comentarios'].map('{:,}'.format)
                e.append(self._df_table(
                    agg2,
                    col_widths=[2.8*inch, 1.2*inch, 1.2*inch, 1.3*inch]
                ))
                e.append(Spacer(1, 0.1*inch))

        e.append(Spacer(1, 0.1*inch))
        return e

    def _seccion_resumen(self, summary, filtro_tipo, filtro_valor) -> List:
        e = []
        e.append(Paragraph("Resumen del Análisis", self.styles['RPSeccion']))

        # Diagnostico
        e.append(Paragraph("Diagnóstico General", self.styles['RPSubsec']))
        for linea in self._li_items(summary.diagnostico):
            e.append(Paragraph(self._bold_labels(linea), self.styles['RPBullet']))
        e.append(Spacer(1, 0.12*inch))

        # Impacto
        e.append(Paragraph("Análisis de Impacto", self.styles['RPSubsec']))
        for linea in self._li_items(summary.impacto):
            e.append(Paragraph(self._bold_labels(linea), self.styles['RPBullet']))
        e.append(Spacer(1, 0.12*inch))

        # Temas
        e.append(Paragraph("Temas Más Comentados", self.styles['RPSubsec']))
        for bloque in self._blocks(summary.temas):
            for linea in bloque.split('\n'):
                linea = linea.strip()
                if not linea:
                    continue
                e.append(Paragraph(self._bold_labels(linea), self.styles['RPBullet']))
            e.append(Spacer(1, 0.06*inch))
        e.append(Spacer(1, 0.1*inch))

        # Conclusiones
        if summary.has_recommendations() or summary.has_user_story():
            e.append(Paragraph("Conclusiones", self.styles['RPSeccion']))

            if summary.has_recommendations():
                e.append(Paragraph("Recomendaciones", self.styles['RPSubsec']))
                for bloque in self._blocks(summary.recomendaciones):
                    for linea in bloque.split('\n'):
                        linea = linea.strip()
                        if not linea:
                            continue
                        linea = self._bold_parens(self._bold_labels(linea))
                        e.append(Paragraph(linea, self.styles['RPBullet']))
                    e.append(Spacer(1, 0.06*inch))
                e.append(Spacer(1, 0.1*inch))

            # Plan de Accion (solo para filtro por Transaccion)
            if summary.has_user_story() and filtro_tipo == 'modulo' and filtro_valor:
                e.append(Paragraph("Plan de Acción", self.styles['RPSubsec']))
                # Limpiar el texto de historia_usuario para el PDF
                hu_plain = self._clean(summary.historia_usuario)
                for linea in hu_plain.split('\n'):
                    linea = linea.strip()
                    if not linea:
                        continue
                    e.append(Paragraph(self._bold_labels(linea), self.styles['RPBullet']))
                e.append(Spacer(1, 0.1*inch))

        return e

    def _seccion_categorias(self, categories: List) -> List:
        e = []
        if not categories:
            e.append(Paragraph("No se encontraron categorias con comentarios.",
                                self.styles['RPBody']))
            return e

        top10 = categories[:10]
        data = [['Categorización', 'Peso', 'Comentarios', 'Calificación']]
        for cat in top10:
            cal = getattr(cat, 'calificacion_promedio', 0)
            data.append([
                str(cat.nombre)[:55],
                f"{cat.peso_segmento:.2f}/100",
                str(cat.total_comentarios),
                f"{cal:.2f}/5" if cal > 0 else '-',
            ])

        t = Table(data,
                  colWidths=[3.4*inch, 1*inch, 1*inch, 1.1*inch],
                  repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND',    (0,0),(-1,0),  colors.HexColor('#C9D945')),
            ('TEXTCOLOR',     (0,0),(-1,0),  colors.HexColor(_C_AZUL_OSC)),
            ('FONTNAME',      (0,0),(-1,0),  'Helvetica-Bold'),
            ('FONTSIZE',      (0,0),(-1,-1), 8),
            ('ALIGN',         (1,0),(-1,-1), 'CENTER'),
            ('ALIGN',         (0,1),(0,-1),  'LEFT'),
            ('ROWBACKGROUNDS',(0,1),(-1,-1), [colors.white, colors.HexColor(_C_GRIS_CLR)]),
            ('GRID',          (0,0),(-1,-1), 0.4, colors.HexColor(_C_BORDE)),
            ('TOPPADDING',    (0,0),(-1,-1), 5),
            ('BOTTOMPADDING',(0,0),(-1,-1),  5),
            ('LEFTPADDING',   (0,0),(0,-1),  6),
        ]))
        e.append(t)
        return e

    def _seccion_ejemplos(self, categories: List) -> List:
        e = []
        e.append(Paragraph("Ejemplos de Comentarios por Categoría",
                            self.styles['RPSeccion']))

        top10 = categories[:10]
        for cat in top10:
            if not cat.ejemplos:
                continue
            e.append(Spacer(1, 0.12*inch))
            e.append(Paragraph(
                f"<b>{cat.nombre.upper()}</b>",
                self.styles['RPCatNom']
            ))
            e.append(Spacer(1, 0.05*inch))
            for ej in cat.ejemplos:
                e.append(Paragraph(f'<i>"{ej}"</i>', self.styles['RPComenta']))
        return e


# ── Funciones de acceso rapido ─────────────────────────────────────────────

def export_report_to_pdf(report_data: Dict) -> bytes:
    if not REPORTLAB_AVAILABLE:
        raise ImportError("reportlab no esta instalado. pip install reportlab")
    return ReportPDFExporter().export_to_pdf(report_data)


def check_pdf_export_available() -> bool:
    return REPORTLAB_AVAILABLE