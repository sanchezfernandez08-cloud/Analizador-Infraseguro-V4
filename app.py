"""
============================================================
CALCULADORA DE VALOR DE RECONSTRUCCIÓN — SEGUROS CHILE
Conforme DFL 251, DS 1055 y CCom art. 553
============================================================
Para ejecutar localmente:
    pip install streamlit pandas
    streamlit run app.py

Para publicar en Streamlit Community Cloud:
    1. Suba este archivo y requirements.txt a un repositorio GitHub
    2. Vaya a share.streamlit.io y conecte el repo
    3. Seleccione app.py como archivo principal
============================================================
"""

import streamlit as st
import pandas as pd
from datetime import date

# ─────────────────────────────────────────────────────────
# TABLAS DE PARÁMETROS
# ─────────────────────────────────────────────────────────
VUB = {
    ("Casa",       "Albañilería", "Básico"): 18,
    ("Casa",       "Albañilería", "Medio"):  22,
    ("Casa",       "Albañilería", "Alto"):   28,
    ("Casa",       "Metalcon",    "Básico"): 17,
    ("Casa",       "Metalcon",    "Medio"):  21,
    ("Depto",      "Hormigón",    "Medio"):  26,
    ("Depto",      "Hormigón",    "Alto"):   32,
    ("Edificio",   "Hormigón",    "Medio"):  28,
    ("Edificio",   "Hormigón",    "Alto"):   35,
    ("Comunidad",  "Hormigón",    "Medio"):  27,
    ("Comunidad",  "Hormigón",    "Alto"):   34,
}

FACTOR_GEOGRAFICO = {
    "Metropolitana (RM y ciudades grandes)": 1.05,
    "Intermedia (ciudades medianas)":        1.00,
    "Aislada (zonas rurales o extremas)":    1.15,
}

SISTEMAS_POR_TIPO = {
    "Casa":      ["Albañilería", "Metalcon"],
    "Depto":     ["Hormigón"],
    "Edificio":  ["Hormigón"],
    "Comunidad": ["Hormigón"],
}

NIVELES_POR_TS = {
    ("Casa",      "Albañilería"): ["Básico", "Medio", "Alto"],
    ("Casa",      "Metalcon"):    ["Básico", "Medio"],
    ("Depto",     "Hormigón"):    ["Medio", "Alto"],
    ("Edificio",  "Hormigón"):    ["Medio", "Alto"],
    ("Comunidad", "Hormigón"):    ["Medio", "Alto"],
}

COSTOS_IND_DETALLE = {
    "Diseño del proyecto":       0.03,
    "Gastos generales de obra":  0.06,
    "Utilidad del contratista":  0.12,
    "Imprevistos":               0.10,
}
TASA_IND = sum(COSTOS_IND_DETALLE.values())   # 0.31
TASA_IVA = 0.19


# ─────────────────────────────────────────────────────────
# MOTOR DE CÁLCULO
# ─────────────────────────────────────────────────────────
def factor_normativo(anio: int) -> float:
    if anio < 1985:   return 1.15
    if anio <= 2000:  return 1.10
    if anio <= 2010:  return 1.05
    return 1.00


def factor_altura(pisos: int) -> float:
    if pisos <= 2:   return 1.00
    if pisos <= 5:   return 1.05
    if pisos <= 10:  return 1.10
    return 1.15


def calcular_componente(tipo, sistema, nivel, superficie,
                        zona_label, pisos, anio, aplica_iva):
    vub = VUB[(tipo, sistema, nivel)]
    fg  = FACTOR_GEOGRAFICO[zona_label]
    fn  = factor_normativo(anio)
    fa  = factor_altura(pisos)

    costo_directo = superficie * vub * fg * fn * fa
    ind_detalle   = {k: costo_directo * v for k, v in COSTOS_IND_DETALLE.items()}
    costos_ind    = sum(ind_detalle.values())
    subtotal      = costo_directo + costos_ind
    monto_iva     = subtotal * TASA_IVA if aplica_iva else 0.0
    valor_final   = subtotal + monto_iva

    return {
        "vub":                  vub,
        "fg":                   fg,
        "fn":                   fn,
        "fa":                   fa,
        "costo_directo":        costo_directo,
        "ind_detalle":          ind_detalle,
        "costos_ind":           costos_ind,
        "subtotal":             subtotal,
        "monto_iva":            monto_iva,
        "aplica_iva":           aplica_iva,
        "valor_reconstruccion": valor_final,
    }


def evaluar_poliza(monto, vr):
    if monto <= 0 or vr <= 0:
        return 0.0, False
    ratio = monto / vr
    return ratio, ratio < 1.0


def calc_indemnizacion(danio_uf, monto, vr):
    ratio, infraseguro = evaluar_poliza(monto, vr)
    return danio_uf * ratio if infraseguro else danio_uf


# ─────────────────────────────────────────────────────────
# GENERADOR DE INFORME TXT
# ─────────────────────────────────────────────────────────
def bloque_txt(etiqueta, comp, monto, danio_pct):
    r  = comp["resultado"]
    vr = r["valor_reconstruccion"]
    ratio, infraseguro = evaluar_poliza(monto, vr)
    danio  = vr * (danio_pct / 100)
    indemn = calc_indemnizacion(danio, monto, vr)

    lns = [
        f"  [{etiqueta}]",
        f"    Tipo / Sistema / Nivel : {comp['tipo']} / {comp['sistema']} / {comp['nivel']}",
        f"    Superficie             : {comp['superficie']:,.0f} m²",
        f"    VUB                    : {r['vub']} UF/m²",
        f"    Factor geográfico      : {r['fg']:.2f}",
        f"    Factor normativo       : {r['fn']:.2f}",
        f"    Factor altura          : {r['fa']:.2f}",
        f"    Costo directo          : {r['costo_directo']:>12,.0f} UF",
        f"    Costos indirectos 31%  : {r['costos_ind']:>12,.0f} UF",
        f"      Diseño (3%)          : {r['ind_detalle']['Diseño del proyecto']:>12,.0f} UF",
        f"      Gtos. generales (6%) : {r['ind_detalle']['Gastos generales de obra']:>12,.0f} UF",
        f"      Utilidad (12%)       : {r['ind_detalle']['Utilidad del contratista']:>12,.0f} UF",
        f"      Imprevistos (10%)    : {r['ind_detalle']['Imprevistos']:>12,.0f} UF",
        f"    Subtotal s/IVA         : {r['subtotal']:>12,.0f} UF",
        (f"    IVA 19%                : {r['monto_iva']:>12,.0f} UF"
         if r['aplica_iva'] else
         f"    IVA 19%                :      no aplica"),
        f"    VALOR RECONSTRUCCIÓN   : {vr:>12,.0f} UF",
        (f"    Monto asegurado        : {monto:>12,.0f} UF"
         if monto > 0 else
         f"    Monto asegurado        :    No indicado"),
        (f"    Cobertura              : {ratio*100:>11.1f} %"
         if monto > 0 else
         f"    Cobertura              :            —"),
        f"    Infraseguro            : {'SÍ ⚠' if infraseguro else 'NO ✓'}",
    ]
    if infraseguro:
        lns.append(f"    Brecha sin cubrir      : {vr - monto:>12,.0f} UF")
    lns += [
        f"    Daño simulado ({danio_pct:.0f}%)     : {danio:>12,.0f} UF",
        (f"    Indemnización real     : {indemn:>12,.0f} UF"
         if monto > 0 else
         f"    Indemnización real     :    Ver valor de rec."),
    ]
    if infraseguro:
        lns.append(f"    Pérdida no cubierta    : {danio - indemn:>12,.0f} UF")
    return "\n".join(lns)


def generar_informe_txt(caso):
    modo = caso["modo"]
    hoy  = date.today().strftime("%d/%m/%Y")
    sep  = "=" * 62
    sep2 = "─" * 62
    lns  = [
        "INFORME DE VALOR DE RECONSTRUCCIÓN",
        "Conforme DFL 251, DS 1055 y Código de Comercio art. 553",
        sep,
        f"  Nombre / Referencia : {caso['nombre']}",
        f"  Dirección           : {caso['direccion']}",
        f"  Zona geográfica     : {caso.get('zona', '—')}",
        f"  Número de pisos     : {caso.get('pisos', '—')}",
        f"  Año de construcción : {caso.get('anio', '—')}",
        f"  Fecha de cálculo    : {hoy}",
        sep,
    ]

    if modo == "simple":
        lns.append("\nCÁLCULO ÚNICO (inmueble completo)\n")
        lns.append(bloque_txt(
            "Inmueble completo",
            caso["componentes"]["total"],
            caso["montos"]["total"],
            caso["danio_pct"],
        ))

    elif modo == "comunidad":
        lns.append("\nCÁLCULO DESGLOSADO — COMUNIDAD / CONDOMINIO\n")
        lns.append(bloque_txt(
            "Bienes comunes",
            caso["componentes"]["comun"],
            caso["montos"]["comun"],
            caso["danio_pct"],
        ))
        lns.append("")
        for i, (comp, monto) in enumerate(
            zip(caso["componentes"]["unidades"], caso["montos"]["unidades"]), 1
        ):
            etiq = comp.get("etiqueta") or f"Unidad {i}"
            lns.append(bloque_txt(etiq, comp, monto, caso["danio_pct"]))
            lns.append("")

        vr_t = caso["total_vr"]
        m_t  = caso["total_monto"]
        ratio_t, inf_t = evaluar_poliza(m_t, vr_t)
        danio_t  = vr_t * (caso["danio_pct"] / 100)
        indemn_t = calc_indemnizacion(danio_t, m_t, vr_t)
        lns += [
            sep2,
            "CONSOLIDADO COMUNIDAD",
            f"  Valor reconstrucción total  : {vr_t:>12,.0f} UF",
            (f"  Monto asegurado total       : {m_t:>12,.0f} UF"
             if m_t > 0 else
             f"  Monto asegurado total       :    No indicado"),
            (f"  Cobertura global            : {ratio_t*100:>11.1f} %"
             if m_t > 0 else
             f"  Cobertura global            :            —"),
            f"  Infraseguro global          : {'SÍ ⚠' if inf_t else 'NO ✓'}",
            (f"  Indemnización global ({caso['danio_pct']:.0f}%)  : {indemn_t:>12,.0f} UF"
             if m_t > 0 else ""),
        ]

    lns += [
        "",
        sep2,
        "Nota: Este informe es referencial. Los valores deben verificarse",
        "con un tasador habilitado y confrontarse con la póliza vigente.",
    ]
    return "\n".join(lns)


# ─────────────────────────────────────────────────────────
# HELPERS UI
# ─────────────────────────────────────────────────────────
def ui_formulario_componente(key_prefix, zona_label, pisos, anio, aplica_iva,
                              label_tipo="Tipo de inmueble",
                              default_tipo="Comunidad",
                              etiqueta_editable=False,
                              etiqueta_default=""):
    etiqueta = ""
    if etiqueta_editable:
        etiqueta = st.text_input(
            "Nombre de esta unidad", value=etiqueta_default,
            key=f"{key_prefix}_etiqueta",
            placeholder="Ej: Depto 501, Local 1, Bodega B",
        )

    tipos_disp  = list(SISTEMAS_POR_TIPO.keys())
    idx_default = tipos_disp.index(default_tipo) if default_tipo in tipos_disp else 0
    tipo        = st.selectbox(label_tipo, tipos_disp, index=idx_default, key=f"{key_prefix}_tipo")

    sistemas_disp = SISTEMAS_POR_TIPO.get(tipo, [])
    sistema       = st.selectbox("Sistema constructivo", sistemas_disp, key=f"{key_prefix}_sistema")

    niveles_disp = NIVELES_POR_TS.get((tipo, sistema), [])
    nivel        = st.selectbox(
        "Nivel de terminaciones", niveles_disp,
        key=f"{key_prefix}_nivel",
        help="Básico = sin lujos · Medio = estándar · Alto = premium",
    )

    superficie = st.number_input(
        "Superficie (m²)", min_value=1, max_value=500_000,
        value=None, placeholder="Ej: 3500",
        key=f"{key_prefix}_sup",
        help="Superficie neta de este componente",
    )

    monto = st.number_input(
        "Monto asegurado en póliza (UF)", min_value=0,
        value=None, placeholder="0",
        key=f"{key_prefix}_monto",
        help="Ingrese 0 si este componente no tiene seguro propio",
    )

    return dict(
        etiqueta=etiqueta, tipo=tipo, sistema=sistema, nivel=nivel,
        superficie=superficie, monto=monto,
        zona_label=zona_label, pisos=pisos, anio=anio, aplica_iva=aplica_iva,
    )


def ui_resultado_componente(label, comp_data, danio_pct, expanded=True):
    r     = comp_data["resultado"]
    vr    = r["valor_reconstruccion"]
    monto = comp_data.get("monto") or 0
    ratio, infraseguro = evaluar_poliza(monto, vr)
    danio  = vr * (danio_pct / 100)
    indemn = calc_indemnizacion(danio, monto, vr)

    with st.expander(f"📦 {label} — {vr:,.0f} UF", expanded=expanded):
        if monto <= 0:
            st.info("ℹ️ Sin monto asegurado registrado para este componente.")
        elif infraseguro:
            st.warning(
                f"⚠️ **Infrasegurado.** Cobertura: **{ratio*100:.1f}%**. "
                f"Brecha: **{vr - monto:,.0f} UF**."
            )
        else:
            st.success(f"✅ Cobertura adecuada ({ratio*100:.1f}%)")

        c1, c2, c3 = st.columns(3)
        c1.metric("Valor de reconstrucción", f"{vr:,.0f} UF")
        c2.metric("Monto asegurado",          f"{monto:,.0f} UF" if monto > 0 else "No indicado")
        c3.metric("Cobertura",
                  f"{ratio*100:.1f}%" if monto > 0 else "—",
                  delta=f"{(ratio-1)*100:.1f}%" if monto > 0 else None,
                  delta_color="normal" if not infraseguro else "inverse")

        st.markdown("**Desglose completo del cálculo**")
        st.markdown(f"""
| # | Concepto | Valor |
|---|----------|-------|
| 1 | Valor Unitario Base — {comp_data['tipo']} · {comp_data['sistema']} · {comp_data['nivel']} | **{r['vub']} UF/m²** |
| 2 | × Factor geográfico | {r['fg']:.2f} |
| 3 | × Factor normativo (año {comp_data['anio']}) | {r['fn']:.2f} |
| 4 | × Factor altura ({comp_data['pisos']} pisos) | {r['fa']:.2f} |
| 5 | **Costo directo** ({comp_data['superficie']:,.0f} m²) | **{r['costo_directo']:,.0f} UF** |
| 6a | + Diseño del proyecto (3%) | {r['ind_detalle']['Diseño del proyecto']:,.0f} UF |
| 6b | + Gastos generales de obra (6%) | {r['ind_detalle']['Gastos generales de obra']:,.0f} UF |
| 6c | + Utilidad del contratista (12%) | {r['ind_detalle']['Utilidad del contratista']:,.0f} UF |
| 6d | + Imprevistos (10%) | {r['ind_detalle']['Imprevistos']:,.0f} UF |
| 7 | **Subtotal sin IVA** | **{r['subtotal']:,.0f} UF** |
| 8 | + IVA 19% | {r['monto_iva']:,.0f} UF |
| ✓ | **VALOR DE RECONSTRUCCIÓN** | **{vr:,.0f} UF** |
""")

        if monto > 0:
            st.progress(min(ratio, 1.0), text=f"Cobertura actual: {ratio*100:.1f}%")

        st.markdown(f"**Simulación de siniestro — daño del {danio_pct}%**")
        s1, s2, s3 = st.columns(3)
        s1.metric("Daño estimado",     f"{danio:,.0f} UF")
        s2.metric("Indemnización real", f"{indemn:,.0f} UF" if monto > 0 else "—")
        if infraseguro:
            s3.metric("Pérdida no cubierta", f"{danio - indemn:,.0f} UF", delta_color="inverse")
            st.warning(
                f"**Regla proporcional (Art. 553 CCom):** recibiría **{indemn:,.0f} UF** "
                f"en vez de **{danio:,.0f} UF**. "
                f"Diferencia no cubierta: **{danio - indemn:,.0f} UF**."
            )


# ─────────────────────────────────────────────────────────
# CONFIGURACIÓN PÁGINA
# ─────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Seguro de Reconstrucción — Chile",
    page_icon="🏢",
    layout="centered",
    initial_sidebar_state="collapsed",
)
st.markdown("""
<style>
    .stApp { max-width: 820px; margin: auto; }
    .block-container { padding-top: 2rem; padding-bottom: 3rem; }
    div[data-testid="stMetricValue"] { font-size: 1.35rem; }
    h1 { font-size: 1.6rem !important; }
    h2 { font-size: 1.2rem !important; }
    h3 { font-size: 1rem !important; }
</style>
""", unsafe_allow_html=True)

st.title("🏢 Calculadora de Valor de Reconstrucción")
st.caption("Seguros de inmuebles en Chile · DFL 251 · DS 1055 · CCom art. 553")

tab_calc, tab_casos, tab_como = st.tabs(["📐 Calcular", "📋 Mis casos", "ℹ️ ¿Cómo funciona?"])


# ══════════════════════════════════════════════════════════
# PESTAÑA: CALCULAR
# ══════════════════════════════════════════════════════════
with tab_calc:

    # ── IDENTIFICACIÓN ──
    st.subheader("Identificación de la propiedad")
    col_n, col_d = st.columns(2)
    with col_n:
        nombre    = st.text_input("Nombre o referencia",
                                  placeholder="Ej: Edificio Torres del Parque")
    with col_d:
        direccion = st.text_input("Dirección",
                                  placeholder="Calle, número, comuna, región")

    # ── DATOS GENERALES (compartidos) ──
    st.subheader("Datos generales del inmueble")
    cg1, cg2, cg3, cg4 = st.columns(4)
    with cg1:
        zona = st.selectbox(
            "Zona geográfica",
            [""] + list(FACTOR_GEOGRAFICO.keys()),
            format_func=lambda x: "Seleccionar..." if x == "" else x,
        )
    with cg2:
        pisos = st.number_input("N° de pisos", min_value=1, max_value=100,
                                value=None, placeholder="Ej: 12")
    with cg3:
        anio = st.number_input("Año de construcción", min_value=1900, max_value=2025,
                               value=None, placeholder="Ej: 2005")
    with cg4:
        aplica_iva = st.checkbox("IVA (19%)", value=True,
                                 help="En la mayoría de obras de construcción en Chile, corresponde.")

    danio_pct = st.slider("Porcentaje de daño a simular (%)", 1, 100, 50,
                          help="Porcentaje del inmueble dañado en el siniestro hipotético.")

    # ── MODO DE CÁLCULO ──
    st.subheader("Modo de cálculo")
    modo = st.radio(
        "¿Cómo desea calcular?",
        [
            "🏠 Inmueble completo (un solo cálculo)",
            "🏢 Comunidad / Condominio (bienes comunes + unidades separadas)",
        ],
        index=0,
        help=(
            "**Inmueble completo**: para casas, edificios o cuando la póliza cubre todo en bloque.\n\n"
            "**Comunidad / Condominio**: separa bienes comunes (estructura, áreas comunes) "
            "de las unidades privadas (deptos, locales, bodegas)."
        ),
    )
    modo_key = "simple" if "completo" in modo else "comunidad"
    datos_general_ok = bool(zona and pisos and anio)

    st.divider()

    # ══════════════════════════════
    # MODO SIMPLE
    # ══════════════════════════════
    if modo_key == "simple":
        st.markdown("#### Datos del inmueble")
        if datos_general_ok:
            datos_simple = ui_formulario_componente(
                "simple", zona, pisos, anio, aplica_iva,
                label_tipo="Tipo de inmueble",
                default_tipo="Edificio",
            )
        else:
            st.info("Complete primero la zona geográfica, número de pisos y año de construcción.")
            datos_simple = None

        if st.button("Calcular valor de reconstrucción", type="primary",
                     use_container_width=True, key="btn_simple"):
            errores = []
            if not zona:  errores.append("Seleccione la zona geográfica.")
            if not pisos: errores.append("Ingrese el número de pisos.")
            if not anio:  errores.append("Ingrese el año de construcción.")
            if datos_simple:
                if not datos_simple["superficie"]:
                    errores.append("Ingrese la superficie en m².")
                if datos_simple["monto"] is None:
                    errores.append("Ingrese el monto asegurado (puede ser 0).")
            else:
                errores.append("Complete los datos del inmueble.")
            for e in errores:
                st.error(f"⚠️ {e}")

            if not errores:
                r = calcular_componente(
                    datos_simple["tipo"], datos_simple["sistema"], datos_simple["nivel"],
                    datos_simple["superficie"], zona, pisos, anio, aplica_iva,
                )
                comp_full = {**datos_simple, "resultado": r}
                ui_resultado_componente("Inmueble completo", comp_full, danio_pct, expanded=True)

                caso = dict(
                    nombre=nombre or "Sin nombre", direccion=direccion or "Sin dirección",
                    zona=zona, pisos=pisos, anio=anio, danio_pct=danio_pct,
                    modo="simple",
                    componentes={"total": comp_full},
                    montos={"total": datos_simple["monto"] or 0},
                    total_vr=r["valor_reconstruccion"],
                    total_monto=datos_simple["monto"] or 0,
                )
                _c1, _c2 = st.columns(2)
                with _c1:
                    if st.button("💾 Guardar este caso", use_container_width=True, key="grd_simple"):
                        if "casos" not in st.session_state:
                            st.session_state.casos = []
                        st.session_state.casos.append(caso)
                        st.success("Caso guardado en 'Mis casos'.")
                with _c2:
                    st.download_button(
                        "📄 Descargar informe",
                        data=generar_informe_txt(caso).encode("utf-8"),
                        file_name=f"informe_{(nombre or 'inmueble').replace(' ','_').lower()}.txt",
                        mime="text/plain",
                        use_container_width=True,
                        key="dl_simple",
                    )

    # ══════════════════════════════
    # MODO COMUNIDAD
    # ══════════════════════════════
    else:
        # ── BIENES COMUNES ──
        st.markdown("#### Bienes comunes")
        st.caption(
            "Estructura del edificio, subterráneos, ascensores, piscina, sala de eventos, "
            "estacionamientos comunes, jardines y toda área que no pertenece a una unidad privada."
        )
        if datos_general_ok:
            datos_comun = ui_formulario_componente(
                "comun", zona, pisos, anio, aplica_iva,
                label_tipo="Tipo (bienes comunes)",
                default_tipo="Comunidad",
            )
        else:
            st.info("Complete primero la zona geográfica, número de pisos y año de construcción.")
            datos_comun = None

        st.divider()

        # ── UNIDADES PRIVADAS ──
        st.markdown("#### Unidades privadas")
        st.caption(
            "Cada departamento, local comercial, bodega u oficina con su propio asegurado o póliza. "
            "Puede agregar tantas unidades como necesite."
        )

        if "n_unidades" not in st.session_state:
            st.session_state.n_unidades = 1

        col_add, col_rem = st.columns(2)
        with col_add:
            if st.button("➕ Agregar unidad", use_container_width=True):
                st.session_state.n_unidades += 1
        with col_rem:
            if st.button("➖ Quitar última", use_container_width=True,
                         disabled=st.session_state.n_unidades <= 1):
                st.session_state.n_unidades -= 1

        datos_unidades = []
        if datos_general_ok:
            for i in range(st.session_state.n_unidades):
                with st.expander(f"Unidad {i + 1}", expanded=(i == 0)):
                    du = ui_formulario_componente(
                        f"uni_{i}", zona, pisos, anio, aplica_iva,
                        label_tipo="Tipo de unidad",
                        default_tipo="Depto",
                        etiqueta_editable=True,
                        etiqueta_default=f"Departamento {i + 1}",
                    )
                    datos_unidades.append(du)
        else:
            st.info("Complete los datos generales para habilitar el formulario de unidades.")

        st.divider()

        if st.button("Calcular valor de reconstrucción (comunidad)",
                     type="primary", use_container_width=True, key="btn_com"):
            errores = []
            if not zona:  errores.append("Seleccione la zona geográfica.")
            if not pisos: errores.append("Ingrese el número de pisos.")
            if not anio:  errores.append("Ingrese el año de construcción.")
            if datos_comun:
                if not datos_comun["superficie"]:
                    errores.append("Ingrese la superficie de bienes comunes.")
                if datos_comun["monto"] is None:
                    errores.append("Ingrese el monto asegurado de bienes comunes (puede ser 0).")
            else:
                errores.append("Complete los datos de bienes comunes.")
            for i, du in enumerate(datos_unidades, 1):
                if not du["superficie"]:
                    errores.append(f"Ingrese la superficie de la unidad {i}.")
                if du["monto"] is None:
                    errores.append(f"Ingrese el monto asegurado de la unidad {i} (puede ser 0).")
            for e in errores:
                st.error(f"⚠️ {e}")

            if not errores:
                # Calcular cada componente
                r_comun = calcular_componente(
                    datos_comun["tipo"], datos_comun["sistema"], datos_comun["nivel"],
                    datos_comun["superficie"], zona, pisos, anio, aplica_iva,
                )
                comp_comun = {**datos_comun, "resultado": r_comun}

                comps_uni = []
                for du in datos_unidades:
                    r_u = calcular_componente(
                        du["tipo"], du["sistema"], du["nivel"],
                        du["superficie"], zona, pisos, anio, aplica_iva,
                    )
                    comps_uni.append({**du, "resultado": r_u})

                # Totales consolidados
                vr_comun = r_comun["valor_reconstruccion"]
                vr_unis  = sum(c["resultado"]["valor_reconstruccion"] for c in comps_uni)
                vr_total = vr_comun + vr_unis
                m_comun  = datos_comun["monto"] or 0
                m_unis   = sum(du["monto"] or 0 for du in datos_unidades)
                m_total  = m_comun + m_unis

                ratio_tot, infra_tot = evaluar_poliza(m_total, vr_total)
                danio_tot  = vr_total * (danio_pct / 100)
                indemn_tot = calc_indemnizacion(danio_tot, m_total, vr_total)

                st.divider()
                st.subheader("Resultados")

                # ── Resumen consolidado ──
                st.markdown("##### Resumen consolidado de la comunidad")
                if m_total <= 0:
                    st.info("ℹ️ No se ingresó monto asegurado total.")
                elif infra_tot:
                    st.warning(
                        f"⚠️ **La comunidad está infrasegurada en su conjunto.** "
                        f"Cobertura global: **{ratio_tot*100:.1f}%**. "
                        f"Brecha total: **{vr_total - m_total:,.0f} UF**."
                    )
                else:
                    st.success(f"✅ Cobertura global adecuada ({ratio_tot*100:.1f}%)")

                t1, t2, t3, t4 = st.columns(4)
                t1.metric("Valor total comunidad", f"{vr_total:,.0f} UF")
                t2.metric("Bienes comunes",         f"{vr_comun:,.0f} UF")
                t3.metric("Suma unidades privadas",  f"{vr_unis:,.0f} UF")
                t4.metric("Cobertura global",
                          f"{ratio_tot*100:.1f}%" if m_total > 0 else "—",
                          delta=f"{(ratio_tot-1)*100:.1f}%" if m_total > 0 else None,
                          delta_color="normal" if not infra_tot else "inverse")

                if m_total > 0:
                    st.progress(min(ratio_tot, 1.0),
                                text=f"Cobertura global: {ratio_tot*100:.1f}%")

                with st.expander(f"🔥 Simulación consolidada — daño del {danio_pct}%"):
                    sc1, sc2, sc3 = st.columns(3)
                    sc1.metric("Daño total estimado", f"{danio_tot:,.0f} UF")
                    sc2.metric("Indemnización global",
                               f"{indemn_tot:,.0f} UF" if m_total > 0 else "—")
                    if infra_tot:
                        sc3.metric("Pérdida no cubierta",
                                   f"{danio_tot - indemn_tot:,.0f} UF",
                                   delta_color="inverse")
                        st.warning(
                            f"**Regla proporcional (Art. 553 CCom):** la comunidad recibiría "
                            f"**{indemn_tot:,.0f} UF** en vez de **{danio_tot:,.0f} UF**. "
                            f"Pérdida no cubierta: **{danio_tot - indemn_tot:,.0f} UF**."
                        )

                # ── Tabla comparativa ──
                st.divider()
                st.markdown("##### Comparación por componente")
                filas = []
                for etiq, cu in [("Bienes comunes", comp_comun)] + [
                    (c.get("etiqueta") or f"Unidad {j}", c)
                    for j, c in enumerate(comps_uni, 1)
                ]:
                    vr_c = cu["resultado"]["valor_reconstruccion"]
                    m_c  = cu.get("monto") or 0
                    r_c, inf_c = evaluar_poliza(m_c, vr_c)
                    filas.append({
                        "Componente":     etiq,
                        "Superficie m²":  f"{cu['superficie']:,.0f}",
                        "Tipo / Nivel":   f"{cu['tipo']} / {cu['nivel']}",
                        "VR (UF)":        f"{vr_c:,.0f}",
                        "Asegurado (UF)": f"{m_c:,.0f}" if m_c > 0 else "—",
                        "Cobertura":      f"{r_c*100:.1f}%" if m_c > 0 else "—",
                        "Estado":         "⚠️ Infraseguro" if inf_c else ("✅ OK" if m_c > 0 else "ℹ️ Sin seguro"),
                    })
                filas.append({
                    "Componente":     "TOTAL COMUNIDAD",
                    "Superficie m²":  f"{(datos_comun['superficie'] or 0) + sum(du['superficie'] or 0 for du in datos_unidades):,.0f}",
                    "Tipo / Nivel":   "—",
                    "VR (UF)":        f"{vr_total:,.0f}",
                    "Asegurado (UF)": f"{m_total:,.0f}" if m_total > 0 else "—",
                    "Cobertura":      f"{ratio_tot*100:.1f}%" if m_total > 0 else "—",
                    "Estado":         "⚠️ Infraseguro" if infra_tot else ("✅ OK" if m_total > 0 else "ℹ️ Sin seguro"),
                })
                st.dataframe(pd.DataFrame(filas), use_container_width=True, hide_index=True)

                # ── Detalle por componente ──
                st.divider()
                st.markdown("##### Detalle completo por componente")
                ui_resultado_componente("Bienes comunes", comp_comun, danio_pct, expanded=True)
                for i, cu in enumerate(comps_uni, 1):
                    lbl = cu.get("etiqueta") or f"Unidad {i}"
                    ui_resultado_componente(lbl, cu, danio_pct, expanded=(i == 1))

                # ── Guardar / Exportar ──
                caso = dict(
                    nombre=nombre or "Sin nombre", direccion=direccion or "Sin dirección",
                    zona=zona, pisos=pisos, anio=anio, danio_pct=danio_pct,
                    modo="comunidad",
                    componentes={"comun": comp_comun, "unidades": comps_uni},
                    montos={"comun": m_comun, "unidades": [du["monto"] or 0 for du in datos_unidades]},
                    total_vr=vr_total, total_monto=m_total,
                )
                _c1, _c2 = st.columns(2)
                with _c1:
                    if st.button("💾 Guardar este caso", use_container_width=True, key="grd_com"):
                        if "casos" not in st.session_state:
                            st.session_state.casos = []
                        st.session_state.casos.append(caso)
                        st.success("Caso guardado en 'Mis casos'.")
                with _c2:
                    st.download_button(
                        "📄 Descargar informe",
                        data=generar_informe_txt(caso).encode("utf-8"),
                        file_name=f"informe_{(nombre or 'comunidad').replace(' ','_').lower()}.txt",
                        mime="text/plain",
                        use_container_width=True,
                        key="dl_com",
                    )


# ══════════════════════════════════════════════════════════
# PESTAÑA: MIS CASOS
# ══════════════════════════════════════════════════════════
with tab_casos:
    casos = st.session_state.get("casos", [])
    if not casos:
        st.info("Aún no tiene casos guardados. Calcule una propiedad y presione 'Guardar este caso'.")
    else:
        st.caption(f"{len(casos)} caso{'s' if len(casos) > 1 else ''} guardado{'s' if len(casos) > 1 else ''}")
        for i, c in enumerate(casos):
            vr_c = c["total_vr"]
            m_c  = c["total_monto"]
            r_c, inf_c = evaluar_poliza(m_c, vr_c)
            estado   = "⚠️ Infraseguro" if inf_c else ("✅ Cubierto" if m_c > 0 else "ℹ️ Sin seguro")
            modo_lbl = "Comunidad" if c["modo"] == "comunidad" else "Completo"
            with st.expander(f"{estado}  |  {c['nombre']}  —  {vr_c:,.0f} UF  [{modo_lbl}]"):
                cc1, cc2, cc3 = st.columns(3)
                cc1.metric("Valor de reconstrucción", f"{vr_c:,.0f} UF")
                cc2.metric("Monto asegurado",          f"{m_c:,.0f} UF" if m_c > 0 else "No indicado")
                cc3.metric("Cobertura",                f"{r_c*100:.1f}%" if m_c > 0 else "—")
                st.caption(f"{c['zona']} · {c['pisos']} pisos · año {c['anio']}")
                st.download_button(
                    "📄 Descargar informe",
                    data=generar_informe_txt(c).encode("utf-8"),
                    file_name=f"informe_{c['nombre'].replace(' ','_').lower()}.txt",
                    mime="text/plain",
                    key=f"dl_caso_{i}",
                )
        if st.button("🗑️ Limpiar todos los casos"):
            st.session_state.casos = []
            st.rerun()


# ══════════════════════════════════════════════════════════
# PESTAÑA: ¿CÓMO FUNCIONA?
# ══════════════════════════════════════════════════════════
with tab_como:
    st.subheader("¿Qué es el valor de reconstrucción?")
    st.markdown("""
Es el costo real de volver a construir su propiedad **desde cero**, si fuera destruida completamente.
Este es el monto que debe quedar cubierto en su póliza de seguros.

Si la póliza cubre **menos** de ese valor, usted tiene **infraseguro**: ante un siniestro,
la compañía pagará solo en proporción a la prima pagada.
""")

    st.subheader("¿Qué son los bienes comunes y las unidades privadas?")
    st.markdown("""
En una comunidad o condominio, el inmueble tiene dos partes con distintos propietarios y distintas pólizas:

| Componente | Qué incluye | ¿Quién asegura? |
|------------|-------------|-----------------|
| **Bienes comunes** | Estructura, subterráneos, ascensores, piscina, sala de eventos, jardines, pasillos, estacionamientos comunes | La **comunidad** (administración) |
| **Unidades privadas** | Cada departamento, local, bodega u oficina | Cada **propietario o arrendatario** |

Calcular ambos por separado permite detectar infraseguro en cada componente de la póliza.
""")

    st.subheader("Pasos del cálculo")
    pasos = [
        ("1. Valor Unitario Base (VUB)",
         "Costo en UF por m², según tipo de inmueble, sistema constructivo y nivel de terminaciones. "
         "Refleja cuánto cuesta construir un metro cuadrado en condiciones normales."),
        ("2. Factor geográfico",
         "Ajusta el costo por ubicación. La RM cuesta más que una ciudad intermedia; "
         "las zonas aisladas son más caras por transporte y disponibilidad de mano de obra."),
        ("3. Factor normativo",
         "Las propiedades antiguas deben cumplir nuevas normas sísmicas al reconstruirse. "
         "Un edificio de 1980 es más caro de reconstruir que uno del 2020."),
        ("4. Factor de altura",
         "Construir en altura requiere maquinaria especial y mayor complejidad estructural. "
         "A mayor número de pisos, mayor factor."),
        ("5. Costos indirectos (31%)",
         "Se suman al costo de obra: diseño del proyecto (3%), gastos generales de obra (6%), "
         "utilidad del contratista (12%) e imprevistos (10%). Total: 31% sobre el costo directo."),
        ("6. IVA (19%)",
         "Se aplica sobre el total si corresponde. En la mayoría de obras de construcción "
         "en Chile, el IVA aplica."),
    ]
    for titulo, desc in pasos:
        with st.expander(titulo):
            st.write(desc)

    st.subheader("Regla proporcional — Art. 553 del Código de Comercio")
    st.markdown("""
Si su propiedad está asegurada por **menos** de su valor real, la ley permite a la compañía
pagar solo en proporción. Ejemplo:

> Si asegura el **70%** del valor real, ante cualquier daño recibirá solo el **70%**
> de la indemnización, **aunque el daño sea parcial**.

**Por eso es fundamental calcular y asegurar el valor correcto.**
""")

    st.subheader("Tablas de referencia")

    with st.expander("Valores Unitarios Base (VUB)"):
        filas_vub = [
            {"Tipo": t, "Sistema": s, "Terminaciones": n, "VUB (UF/m²)": v}
            for (t, s, n), v in VUB.items()
        ]
        st.dataframe(pd.DataFrame(filas_vub), use_container_width=True, hide_index=True)

    with st.expander("Factores geográficos"):
        st.markdown("""
| Zona | Factor |
|------|--------|
| Metropolitana (RM y ciudades grandes) | 1.05 |
| Intermedia (ciudades medianas) | 1.00 |
| Aislada (zonas rurales o extremas) | 1.15 |
""")

    with st.expander("Factores normativos (año de construcción)"):
        st.markdown("""
| Período | Factor | Razón |
|---------|--------|-------|
| Antes de 1985 | 1.15 | Normas sísmicas anteriores al terremoto del 85 |
| 1985–2000 | 1.10 | Post-sismo, previo a NCh433 actualizada |
| 2001–2010 | 1.05 | Normas modernas, previo a actualización 2010 |
| Después de 2010 | 1.00 | Normas sísmicas vigentes actuales |
""")

    with st.expander("Factores de altura (número de pisos)"):
        st.markdown("""
| Pisos | Factor |
|-------|--------|
| 1–2 | 1.00 |
| 3–5 | 1.05 |
| 6–10 | 1.10 |
| 11 o más | 1.15 |
""")

    with st.expander("Desglose de costos indirectos (31%)"):
        st.markdown("""
| Ítem | Porcentaje | Concepto |
|------|-----------|----------|
| Diseño del proyecto | 3% | Honorarios de arquitecto e ingenieros |
| Gastos generales de obra | 6% | Administración, seguros de obra, bodegaje |
| Utilidad del contratista | 12% | Margen de la empresa constructora |
| Imprevistos | 10% | Contingencias y alzas de materiales |
| **Total** | **31%** | Sobre el costo directo de construcción |
""")

    st.divider()
    st.caption(
        "Este programa es referencial y no reemplaza la tasación de un profesional habilitado. "
        "Para mayor precisión, consulte a un tasador o corredor de seguros certificado."
    )
