import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text

st.set_page_config(page_title="SENA - DCS Planta Biodiesel v3", layout="wide", page_icon="🏭")

db_url = "postgresql://neondb_owner:npg_udz9nIXhkof2@ep-cool-violet-anrumy76-pooler.c-6.us-east-1.aws.neon.tech/neondb?sslmode=require"
engine = create_engine(db_url)

def ejecutar_query(query, params=None):
    with engine.connect() as conn:
        result = conn.execute(text(query), params)
        conn.commit()
        return result

def init_db():
    ejecutar_query("""
    CREATE TABLE IF NOT EXISTS partida_global (
        id SERIAL PRIMARY KEY,
        fase_actual INTEGER DEFAULT 1,
        presupuesto_cop BIGINT DEFAULT 50000000,
        turno_cerrado BOOLEAN DEFAULT FALSE
    );
    CREATE TABLE IF NOT EXISTS ordenes_trabajo (
        id SERIAL PRIMARY KEY,
        fase INTEGER,
        area_solicitante VARCHAR(100),
        problema VARCHAR(255),
        item_solicitado VARCHAR(100),
        justificacion TEXT,
        estado VARCHAR(50) DEFAULT 'ABIERTA',
        costo_compra BIGINT DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS inventario_robusto (
        id SERIAL PRIMARY KEY,
        categoria VARCHAR(50),
        item VARCHAR(100),
        proveedor VARCHAR(100),
        precio_ref BIGINT,
        cantidad INTEGER
    );
    """)
    if ejecutar_query("SELECT count(*) FROM partida_global").fetchone()[0] == 0:
        ejecutar_query("INSERT INTO partida_global (fase_actual) VALUES (1)")
        
        # INVENTARIO ROBUSTO (10 Items mezclados, algunos en 0 para forzar compras)
        ejecutar_query("""
        INSERT INTO inventario_robusto (categoria, item, proveedor, precio_ref, cantidad) VALUES
        ('Químico', 'Catalizador NaOH (25kg)', 'Químicos del Valle', 180000, 1),
        ('Químico', 'Neutralizante KOH', 'Químicos del Valle', 210000, 0),
        ('Químico', 'Antiespumante Industrial', 'Dow Chemical Col', 550000, 2),
        ('Químico', 'Metanol Industrial (100L)', 'Petroquímica SAS', 450000, 0),
        ('Repuesto', 'Rodamiento SKF 6205', 'Rodamientos SKF Oficial', 245000, 0),
        ('Repuesto', 'Transmisor PT100', 'Endress+Hauser', 1250000, 1),
        ('Repuesto', 'Posicionador Neumático', 'Festo Colombia', 890000, 0),
        ('Repuesto', 'Impulsor Centrífugo', 'Bombas y Sellos SAS', 650000, 0),
        ('Repuesto', 'Sello Mecánico 2"', 'Sellos y Válvulas Col', 150000, 3),
        ('Servicio', 'Mantenimiento Externo', 'Contratistas Unidos', 1500000, 0); 
        """)

init_db()

# Cargar estado global
estado_juego = ejecutar_query("SELECT fase_actual, presupuesto_cop, turno_cerrado FROM partida_global WHERE id = 1").fetchone()
fase_actual = estado_juego[0]
presupuesto = estado_juego[1]
turno_cerrado = estado_juego[2]

# BASES DE DATOS DE ESCENARIOS (5 POR ÁREA)
ESCENARIOS_PROD = {
    1: {"falla": "Temperatura del reactor subió a 85°C (Peligro de evaporación).", "req": "Ninguno (Ajustar Válvula Agua)"},
    2: {"falla": "Reacción incompleta. Glicerina libre al 15%.", "req": "Catalizador NaOH (25kg)"},
    3: {"falla": "Tanque de lavado con pH 4.5 (Muy ácido). Corrosión inminente.", "req": "Neutralizante KOH"},
    4: {"falla": "Exceso de espuma en el decantador bloqueando los sensores.", "req": "Antiespumante Industrial"},
    5: {"falla": "Baja conversión por falta de alcohol en la mezcla.", "req": "Metanol Industrial (100L)"}
}

ESCENARIOS_MANT = {
    1: {"falla": "Bomba L2 con vibración radial de 14.5 mm/s y ruido metálico.", "req": "Rodamiento SKF 6205"},
    2: {"falla": "SCADA marca -50°C en el reactor (Lazo abierto).", "req": "Transmisor PT100"},
    3: {"falla": "Válvula de vapor no responde al comando del PLC (0-100%).", "req": "Posicionador Neumático"},
    4: {"falla": "Bomba de trasiego hace ruido a 'piedras' y pierde presión de descarga.", "req": "Impulsor Centrífugo"},
    5: {"falla": "Charco de biodiesel debajo del eje de la bomba L3.", "req": "Sello Mecánico 2\""}
}

# ==========================================
# REPORTES FINALES (SUSTENTACIÓN)
# ==========================================
def mostrar_reporte(rol):
    st.markdown("<h2 style='text-align: center; color: #ff4b4b;'>🛑 PLANTA DETENIDA: AUDITORÍA DE TURNO</h2>", unsafe_allow_html=True)
    st.info("Prepare su sustentación verbal basándose en los registros de su área.")
    
    if rol in ["Producción", "Mantenimiento"]:
        st.subheader(f"📝 Libro de Novedades y Justificaciones: {rol}")
        df_reporte = pd.read_sql(f"SELECT fase, problema, item_solicitado, justificacion FROM ordenes_trabajo WHERE area_solicitante = '{rol}'", engine)
        st.table(df_reporte)
    
    elif rol == "Logística":
        st.subheader("📦 Reporte de Abastecimiento y Compras")
        df_log = pd.read_sql("SELECT fase, area_solicitante, item_solicitado, estado, costo_compra FROM ordenes_trabajo", engine)
        st.dataframe(df_log)
        
    elif rol == "Finanzas (Instructor)":
        st.subheader("💰 Balance General Financiero")
        gastos = pd.read_sql("SELECT SUM(costo_compra) FROM ordenes_trabajo WHERE estado IN ('CERRADA', 'DESPACHADA', 'PAGADA')", engine).iloc[0,0] or 0
        st.write(f"- **Presupuesto Inicial:** $50,000,000 COP")
        st.write(f"- **Total Invertido en el Turno:** ${gastos:,.0f} COP")
        st.write(f"- **Caja Final:** ${presupuesto:,.0f} COP")
        st.write("Exija a los técnicos que lean su columna de 'Justificación'. Si no tiene sentido técnico, repruebe su competencia.")

# ==========================================
# VISTAS OPERATIVAS
# ==========================================
def vista_tecnico(rol, escenarios):
    if turno_cerrado: return mostrar_reporte(rol)
    
    st.title(f"👨‍💻 SCADA: Terminal de {rol} (Fase {fase_actual}/5)")
    datos_fase = escenarios[fase_actual]
    
    st.error(f"🚨 EVENTO ACTUAL: {datos_fase['falla']}")
    st.write("Analice el evento, solicite lo necesario y justifique su decisión.")
    
    # Formulario de Análisis Obligatorio
    with st.form(f"form_{rol}_{fase_actual}"):
        item = st.selectbox("Elemento / Químico Requerido:", ["-- Seleccionar --"] + [v['req'] for k, v in escenarios.items() if v['req'] != "Ninguno (Ajustar Válvula Agua)"] + ["Ninguno (Ajuste en SCADA)"])
        
        # EL NÚCLEO DEL APRENDIZAJE: LA JUSTIFICACIÓN
        justificacion = st.text_area("✍️ Justificación Técnica (Obligatorio):", placeholder="Ej: Solicito este repuesto/químico porque la variable X indica que el principio físico/químico afectado es...")
        
        submit = st.form_submit_button("🚀 Registrar Acción y Enviar OT")
        
        if submit:
            if item == "-- Seleccionar --" or len(justificacion) < 15:
                st.warning("⚠️ Debes seleccionar un ítem y escribir una justificación técnica válida (mínimo 15 caracteres).")
            else:
                ejecutar_query("""
                INSERT INTO ordenes_trabajo (fase, area_solicitante, problema, item_solicitado, justificacion) 
                VALUES (:f, :a, :p, :i, :j)
                """, {"f": fase_actual, "a": rol, "p": datos_fase['falla'], "i": item, "j": justificacion})
                st.success("✅ Registro guardado en bitácora y enviado a ERP.")

    st.divider()
    st.subheader("Historial de mis Órdenes (Fase Actual)")
    df_mis_ots = pd.read_sql(f"SELECT item_solicitado, estado, justificacion FROM ordenes_trabajo WHERE area_solicitante = '{rol}' AND fase = {fase_actual}", engine)
    st.dataframe(df_mis_ots, use_container_width=True)
    
    if not df_mis_ots.empty and df_mis_ots.iloc[-1]['estado'] == 'DESPACHADA':
        st.info("📦 Logística despachó tu solicitud.")
        if st.button("🔧 Instalar / Dosificar y Cerrar OT"):
            ejecutar_query(f"UPDATE ordenes_trabajo SET estado = 'CERRADA' WHERE area_solicitante = '{rol}' AND fase = {fase_actual}")
            st.success("OT Cerrada. Espera a que el Instructor inicie la siguiente fase.")
            st.rerun()

def vista_logistica():
    if turno_cerrado: return mostrar_reporte("Logística")
    
    st.title("📦 ERP: Logística y Almacén")
    df_inv = pd.read_sql("SELECT categoria, item, proveedor, precio_ref, cantidad FROM inventario_robusto", engine)
    st.dataframe(df_inv, use_container_width=True)
    
    ots = pd.read_sql("SELECT id, area_solicitante, item_solicitado, justificacion FROM ordenes_trabajo WHERE estado = 'ABIERTA'", engine)
    if not ots.empty:
        ot = ots.iloc[0]
        st.warning(f"🚨 Solicitud de **{ot['area_solicitante']}**: {ot['item_solicitado']}")
        st.info(f"**Justificación del Técnico:** {ot['justificacion']}")
        
        if ot['item_solicitado'] == "Ninguno (Ajuste en SCADA)":
            if st.button("✅ Confirmar registro (Sin despacho físico)"):
                ejecutar_query("UPDATE ordenes_trabajo SET estado = 'CERRADA' WHERE id = :id", {"id": int(ot['id'])})
                st.rerun()
        else:
            datos_item = df_inv[df_inv['item'] == ot['item_solicitado']].iloc[0]
            if datos_item['cantidad'] > 0:
                if st.button("📦 DESPACHAR DESDE STOCK"):
                    ejecutar_query("UPDATE inventario_robusto SET cantidad = cantidad - 1 WHERE item = :i", {"i": ot['item_solicitado']})
                    ejecutar_query("UPDATE ordenes_trabajo SET estado = 'DESPACHADA' WHERE id = :id", {"id": int(ot['id'])})
                    st.rerun()
            else:
                st.error("⚠️ STOCK EN 0. Generar orden de compra.")
                prov = st.selectbox("Proveedor:", df_inv['proveedor'].tolist())
                precio = st.number_input("Precio ($ COP):", min_value=0, step=10000)
                if st.button("🛒 ENVIAR A FINANZAS"):
                    if prov == datos_item['proveedor'] and precio == datos_item['precio_ref']:
                        ejecutar_query("UPDATE ordenes_trabajo SET estado = 'PENDIENTE_PAGO', costo_compra = :c WHERE id = :id", {"c": precio, "id": int(ot['id'])})
                        st.rerun()
                    else:
                        st.error("❌ Datos incorrectos según maestro.")
    else:
        st.info("Bandeja limpia.")
        st.button("🔄 Refrescar Pantalla")

def vista_finanzas():
    if turno_cerrado: return mostrar_reporte("Finanzas (Instructor)")
    
    st.title("💰 ERP: Finanzas y Panel del Instructor")
    st.metric("Presupuesto Disponible (COP)", f"${presupuesto:,.0f}")
    
    compras = pd.read_sql("SELECT id, area_solicitante, item_solicitado, costo_compra, justificacion FROM ordenes_trabajo WHERE estado = 'PENDIENTE_PAGO'", engine)
    for _, row in compras.iterrows():
        st.warning(f"OT #{row['id']} - {row['item_solicitado']} por ${row['costo_compra']:,.0f}")
        st.write(f"*Justificación:* {row['justificacion']}")
        if st.button(f"💸 APROBAR PAGO (OT #{row['id']})"):
            ejecutar_query("UPDATE partida_global SET presupuesto_cop = presupuesto_cop - :c WHERE id = 1", {"c": int(row['costo_compra'])})
            ejecutar_query("UPDATE ordenes_trabajo SET estado = 'DESPACHADA' WHERE id = :id", {"id": int(row['id'])})
            st.rerun()

    st.divider()
    st.subheader("🛠️ CONTROL DE CLASE (Solo Instructor)")
    st.write(f"**FASE ACTUAL:** {fase_actual} de 5")
    
    ots_fase = pd.read_sql(f"SELECT area_solicitante, estado FROM ordenes_trabajo WHERE fase = {fase_actual}", engine)
    st.write("Estado de las áreas en esta fase:")
    st.dataframe(ots_fase)

    col1, col2 = st.columns(2)
    with col1:
        if fase_actual < 5:
            if st.button("⏭️ AVANZAR A LA SIGUIENTE FASE", type="primary"):
                ejecutar_query("UPDATE partida_global SET fase_actual = fase_actual + 1 WHERE id = 1")
                st.success(f"Planta avanzada a la Fase {fase_actual + 1}.")
                st.rerun()
        else:
            if st.button("🛑 FINALIZAR CLASE Y GENERAR REPORTES", type="primary"):
                ejecutar_query("UPDATE partida_global SET turno_cerrado = TRUE WHERE id = 1")
                st.rerun()
    with col2:
        if st.button("🗑️ REINICIAR TODO EL SIMULADOR"):
            ejecutar_query("TRUNCATE TABLE ordenes_trabajo RESTART IDENTITY;")
            ejecutar_query("UPDATE partida_global SET fase_actual = 1, presupuesto_cop = 50000000, turno_cerrado = FALSE WHERE id = 1;")
            ejecutar_query("UPDATE inventario_robusto SET cantidad = 0 WHERE item IN ('Neutralizante KOH', 'Metanol Industrial (100L)', 'Rodamiento SKF 6205', 'Posicionador Neumático', 'Impulsor Centrífugo');")
            ejecutar_query("UPDATE inventario_robusto SET cantidad = 1 WHERE item IN ('Catalizador NaOH (25kg)', 'Transmisor PT100');")
            ejecutar_query("UPDATE inventario_robusto SET cantidad = 2 WHERE item = 'Antiespumante Industrial';")
            ejecutar_query("UPDATE inventario_robusto SET cantidad = 3 WHERE item = 'Sello Mecánico 2\"';")
            st.success("✅ Datos reseteados.")

# --- NAVEGACIÓN ---
st.sidebar.title("🏢 Planta Biodiesel v3")
rol = st.sidebar.radio("Rol Operativo:", ["Inicio", "Producción", "Mantenimiento", "Logística", "Finanzas (Instructor)"])

if rol == "Producción": vista_tecnico("Producción", ESCENARIOS_PROD)
elif rol == "Mantenimiento": vista_tecnico("Mantenimiento", ESCENARIOS_MANT)
elif rol == "Logística": vista_logistica()
elif rol == "Finanzas (Instructor)": vista_finanzas()
else:
    st.header("Centro de Operaciones y Auditoría")
    st.write("Ingrese a su terminal. Deberá justificar cada decisión por escrito. El Instructor controlará el avance de las fases.")