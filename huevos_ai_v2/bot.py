"""
Huevos AI — Bot WhatsApp
Comandos de voz natural para registrar ventas, pedidos, gastos y producción
"""

import re
from database import (
    registrar_venta, get_ventas_hoy, get_ventas_semana, get_deudas,
    marcar_pagado, registrar_pedido, get_pedidos_pendientes,
    entregar_pedido, entregar_pedido_cliente, registrar_gasto,
    get_gastos_semana, registrar_produccion, get_produccion_semana,
    get_estadisticas_semana, get_clientes,
    get_precios, get_precio, actualizar_precio, get_historial_precios
)


def parse_command(body: str) -> tuple:
    """Parsea mensaje y retorna (comando, parámetros)"""
    b = body.strip().lower()

    # ── VENTA ─────────────────────────────────────────────────────────────────
    # "venta juan 3 canastas 8000 pagó"
    # "venta pedro 50 huevos 300 debe"
    # "vendí a maría 2 canastas a 9000 pagado"
    m = re.search(
        r"ven(?:ta|d[íi]|dido)\s+(?:a\s+)?([a-záéíóúñ\s]+?)\s+"
        r"(\d+(?:\.\d+)?)\s+(canasta[s]?|huevo[s]?|cubeta[s]?)\s+"
        r"(?:a\s+)?(?:\$\s*)?(\d+(?:[\.,]\d+)?)"
        r"(?:\s+(pag[oó]|pagado|pag[oó]|deb[eé]|fiado|no\s+pag[oó]))?",
        b
    )
    if m:
        cliente  = m.group(1).strip().title()
        cantidad = float(m.group(2))
        tipo_raw = m.group(3)
        precio   = float(m.group(4).replace(",", "").replace(".", ""))
        pago_str = (m.group(5) or "").lower()
        pagado   = "pag" in pago_str and "no" not in pago_str
        tipo     = "canasta" if "canasta" in tipo_raw or "cubeta" in tipo_raw else "sueltos"
        return "venta", {"cliente": cliente, "tipo": tipo, "cantidad": cantidad,
                         "precio": precio, "pagado": pagado}

    # ── PEDIDO ────────────────────────────────────────────────────────────────
    # "pedido juan 5 canastas" / "pedido de pedro 100 huevos a 300"
    m = re.search(
        r"pedido\s+(?:de\s+)?([a-záéíóúñ\s]+?)\s+"
        r"(\d+(?:\.\d+)?)\s+(canasta[s]?|huevo[s]?|cubeta[s]?)"
        r"(?:\s+(?:a\s+)?(?:\$\s*)?(\d+(?:[\.,]\d+)?))?",
        b
    )
    if m:
        cliente  = m.group(1).strip().title()
        cantidad = float(m.group(2))
        tipo_raw = m.group(3)
        precio   = float(m.group(4).replace(",","")) if m.group(4) else None
        tipo     = "canasta" if "canasta" in tipo_raw or "cubeta" in tipo_raw else "sueltos"
        return "pedido", {"cliente": cliente, "tipo": tipo,
                          "cantidad": cantidad, "precio": precio}

    # ── ENTREGAR PEDIDO ───────────────────────────────────────────────────────
    # "entregué a juan" / "entregado pedro" / "entregar #3"
    m = re.search(r"entreg(?:ué|ado|ar|ué)\s+(?:a\s+|#)?([a-záéíóúñ\s\d]+)", b)
    if m:
        val = m.group(1).strip()
        if val.isdigit():
            return "entregar_id", {"id": int(val)}
        return "entregar_cliente", {"cliente": val.title()}

    # ── PAGO DE DEUDA ─────────────────────────────────────────────────────────
    # "pagó juan" / "juan pagó" / "cobré a pedro"
    m = re.search(r"(?:pag[oó]|cobr[eé](?:\s+a)?)\s+([a-záéíóúñ\s]+)", b)
    if m:
        return "pago", {"cliente": m.group(1).strip().title()}
    m = re.search(r"([a-záéíóúñ\s]+)\s+pag[oó]", b)
    if m:
        return "pago", {"cliente": m.group(1).strip().title()}

    # ── GASTO ─────────────────────────────────────────────────────────────────
    # "gasto concentrado 45000" / "gasté 20000 en transporte"
    m = re.search(
        r"(?:gasto|gast[eé])\s+(?:en\s+)?([a-záéíóúñ\s]+?)\s+(?:\$\s*)?(\d+(?:[\.,]\d+)?)"
        r"|(?:gasto|gast[eé])\s+(?:\$\s*)?(\d+(?:[\.,]\d+)?)\s+(?:en\s+)?([a-záéíóúñ\s]+)",
        b
    )
    if m:
        if m.group(1):
            concepto = m.group(1).strip()
            monto    = float(m.group(2).replace(",",""))
        else:
            monto    = float(m.group(3).replace(",",""))
            concepto = m.group(4).strip()
        cat = _categorizar_gasto(concepto)
        return "gasto", {"concepto": concepto, "monto": monto, "categoria": cat}

    # ── PRODUCCIÓN ────────────────────────────────────────────────────────────
    # "hoy 850 huevos" / "producción 900" / "recolecté 750 huevos"
    m = re.search(
        r"(?:hoy|producci[oó]n|recolect[eé]|recog[íi])\s+(\d+)\s*(?:huevos?)?|"
        r"(\d+)\s+huevos?\s+(?:hoy|recolectados?|del\s+d[íi]a)",
        b
    )
    if m:
        huevos = int(m.group(1) or m.group(2))
        return "produccion", {"huevos": huevos}

    # ── PRECIOS ───────────────────────────────────────────────────────────────
    # "precio canasta 9000" / "cambia precio cubeta 14000" / "precio huevo 350"
    m = re.search(
        r"(?:cambia[r]?\s+)?precio\s+(canasta|cubeta|huevo)\s+(?:\$\s*)?(\d+(?:[\.,]\d+)?)",
        b
    )
    if m:
        producto = m.group(1)
        precio   = float(m.group(2).replace(",","").replace(".",""))
        return "cambiar_precio", {"producto": producto, "precio": precio}

    if any(x in b for x in ["precio actual", "precios", "cuanto vale",
                              "ver precios", "historial precio"]):
        if "historial" in b:
            prod = None
            for p in ["canasta","cubeta","huevo"]:
                if p in b:
                    prod = p
                    break
            return "historial_precios", {"producto": prod}
        return "ver_precios", {}

    # ── CONSULTAS ─────────────────────────────────────────────────────────────
    if any(x in b for x in ["ventas hoy", "qué vendí", "que vendi", "resumen hoy"]):
        return "ver_ventas_hoy", {}

    if any(x in b for x in ["semana", "estadistica", "estadística", "resumen semana"]):
        return "estadisticas", {}

    if any(x in b for x in ["pendiente", "pedidos", "por entregar"]):
        return "ver_pendientes", {}

    if any(x in b for x in ["deuda", "debe", "cobrar", "fiado"]):
        return "ver_deudas", {}

    if any(x in b for x in ["gasto", "gastos semana", "cuánto gasté"]):
        return "ver_gastos", {}

    if any(x in b for x in ["cliente", "clientes"]):
        return "ver_clientes", {}

    if any(x in b for x in ["produccion", "producción", "huevos semana"]):
        return "ver_produccion", {}

    if any(x in b for x in ["ayuda", "help", "comandos", "menu", "menú"]):
        return "ayuda", {}

    return "desconocido", {}


def _categorizar_gasto(concepto: str) -> str:
    c = concepto.lower()
    if any(x in c for x in ["concentrado", "alimento", "vitamina", "vacuna", "medicamento"]):
        return "insumos"
    if any(x in c for x in ["transporte", "gasolina", "flete", "envío"]):
        return "transporte"
    if any(x in c for x in ["empleado", "trabajador", "jornal", "sueldo", "pago personal"]):
        return "personal"
    return "general"


# ─── FORMATEAR RESPUESTAS ─────────────────────────────────────────────────────

def handle_command(cmd: str, params: dict) -> str:
    try:
        if cmd == "venta":
            # Si no se dio precio, usar precio por defecto
            precio = params.get("precio")
            if not precio or precio == 0:
                precio = get_precio(params["tipo"]) or get_precio("canasta") or 8000
            v = registrar_venta(
                params["cliente"], params["tipo"],
                params["cantidad"], precio, params["pagado"]
            )
            unidad = "canastas" if v["tipo"] == "canasta" else "huevos"
            estado = "✅ Pagado" if v["pagado"] else "⏳ Queda debiendo"
            return (
                f"✅ *Venta registrada*\n"
                f"━━━━━━━━━━━━━━━\n"
                f"👤 Cliente: {v['cliente']}\n"
                f"📦 {v['cantidad']:.0f} {unidad} × ${v['precio_unit']:,.0f}\n"
                f"💰 Total: *${v['total']:,.0f}*\n"
                f"💳 Pago: {estado}"
            )

        elif cmd == "pedido":
            p = registrar_pedido(
                params["cliente"], params["tipo"],
                params["cantidad"], params["precio"]
            )
            unidad = "canastas" if p["tipo"] == "canasta" else "huevos"
            precio_txt = f" × ${params['precio']:,.0f}" if params.get("precio") else ""
            return (
                f"📋 *Pedido registrado*\n"
                f"━━━━━━━━━━━━━━━\n"
                f"👤 Cliente: {p['cliente']}\n"
                f"📦 {params['cantidad']:.0f} {unidad}{precio_txt}\n"
                f"⏳ Estado: *PENDIENTE*\n\n"
                f"Cuando lo entregues escribe:\n"
                f"_entregué a {p['cliente']}_"
            )

        elif cmd == "entregar_cliente":
            n = entregar_pedido_cliente(params["cliente"])
            if n > 0:
                return (
                    f"🚚 *Pedido entregado*\n"
                    f"✅ {n} pedido(s) de *{params['cliente']}* marcados como entregados."
                )
            return f"⚠️ No encontré pedidos pendientes de *{params['cliente']}*."

        elif cmd == "entregar_id":
            ok = entregar_pedido(params["id"])
            if ok:
                return f"🚚 Pedido #{params['id']} marcado como *entregado* ✅"
            return f"⚠️ No encontré el pedido #{params['id']} o ya fue entregado."

        elif cmd == "pago":
            n = marcar_pagado(params["cliente"])
            if n > 0:
                return f"💳 ¡Listo! *{params['cliente']}* pagó su deuda ✅\n{n} venta(s) marcadas como pagadas."
            return f"⚠️ No encontré deudas pendientes de *{params['cliente']}*."

        elif cmd == "gasto":
            g = registrar_gasto(params["concepto"], params["monto"], params["categoria"])
            return (
                f"💸 *Gasto registrado*\n"
                f"━━━━━━━━━━━━━━━\n"
                f"📝 {g['concepto'].title()}\n"
                f"💰 ${g['monto']:,.0f}\n"
                f"🏷️ Categoría: {g['categoria']}"
            )

        elif cmd == "produccion":
            p = registrar_produccion(params["huevos"])
            return (
                f"🥚 *Producción registrada*\n"
                f"━━━━━━━━━━━━━━━\n"
                f"📅 Hoy: *{p['huevos']:,} huevos*\n"
                f"🧺 = {p['canastas']} canastas completas\n"
                f"  + {p['huevos'] % 30} huevos sueltos"
            )

        elif cmd == "ver_ventas_hoy":
            ventas = get_ventas_hoy()
            if not ventas:
                return "📊 Aún no hay ventas registradas hoy."
            total = sum(v["total"] for v in ventas)
            cobrado = sum(v["total"] for v in ventas if v["pagado"])
            lines = [f"📊 *Ventas de hoy — {len(ventas)} venta(s)*\n━━━━━━━━━━━━━━━"]
            for v in ventas:
                unidad = "canastas" if v["tipo"] == "canasta" else "huevos"
                estado = "✅" if v["pagado"] else "⏳"
                lines.append(f"{estado} {v['cliente_nombre']}: {v['cantidad']:.0f} {unidad} → ${v['total']:,.0f}")
            lines.append(f"━━━━━━━━━━━━━━━")
            lines.append(f"💰 Total: *${total:,.0f}*")
            lines.append(f"✅ Cobrado: ${cobrado:,.0f} | ⏳ Por cobrar: ${total-cobrado:,.0f}")
            return "\n".join(lines)

        elif cmd == "estadisticas":
            return _formato_estadisticas()

        elif cmd == "ver_pendientes":
            return _formato_pendientes()

        elif cmd == "ver_deudas":
            return _formato_deudas()

        elif cmd == "ver_gastos":
            gastos = get_gastos_semana()
            if not gastos:
                return "💸 No hay gastos registrados esta semana."
            total = sum(g["monto"] for g in gastos)
            lines = [f"💸 *Gastos esta semana*\n━━━━━━━━━━━━━━━"]
            for g in gastos:
                lines.append(f"• {g['concepto'].title()}: ${g['monto']:,.0f} ({g['fecha']})")
            lines.append(f"━━━━━━━━━━━━━━━\nTotal: *${total:,.0f}*")
            return "\n".join(lines)

        elif cmd == "ver_clientes":
            clientes = get_clientes()
            if not clientes:
                return "👥 Aún no hay clientes registrados."
            lines = [f"👥 *Clientes registrados*\n━━━━━━━━━━━━━━━"]
            for c in clientes[:15]:
                debe = f" ⏳ debe ${c['debe']:,.0f}" if c.get("debe") else ""
                lines.append(f"• {c['nombre']}: {c['num_compras'] or 0} compras{debe}")
            return "\n".join(lines)

        elif cmd == "ver_produccion":
            prod = get_produccion_semana()
            if not prod:
                return "🥚 No hay producción registrada esta semana."
            total = sum(p["huevos_recolectados"] for p in prod)
            lines = [f"🥚 *Producción esta semana*\n━━━━━━━━━━━━━━━"]
            for p in prod:
                lines.append(f"• {p['fecha']}: {p['huevos_recolectados']:,} huevos ({p['canastas_llenas']} canastas)")
            lines.append(f"━━━━━━━━━━━━━━━\nTotal: *{total:,} huevos*")
            return "\n".join(lines)

        elif cmd == "cambiar_precio":
            h = actualizar_precio(params["producto"], params["precio"])
            ant = f"\nAntes: ${h['precio_anterior']:,.0f}" if h["precio_anterior"] else ""
            prod_title = params["producto"].title()
            precio_nuevo = params["precio"]
            return (
                f"💲 *Precio actualizado*\n"
                f"━━━━━━━━━━━━━━━\n"
                f"📦 Producto: {prod_title}\n"
                f"✅ Nuevo precio: *${precio_nuevo:,.0f}*{ant}\n\n"
                f"Todas las ventas siguientes usarán este precio."
            )

        elif cmd == "ver_precios":
            return _formato_precios()

        elif cmd == "historial_precios":
            return _formato_historial_precios(params.get("producto"))

        elif cmd == "ayuda":
            return _menu_ayuda()

        else:
            return _menu_ayuda()

    except Exception as e:
        return f"❌ Error: {str(e)}\n\nEscribe *ayuda* para ver los comandos disponibles."


def _formato_estadisticas() -> str:
    e = get_estadisticas_semana()
    v = e["ventas"]
    g = e["gastos"]
    p = e["produccion"]
    ganancia = e["ganancia_neta"]
    emoji = "📈" if ganancia >= 0 else "📉"
    return (
        f"📊 *Resumen de la semana*\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"🥚 *PRODUCCIÓN*\n"
        f"  {p['total_huevos']:,} huevos recolectados\n"
        f"  {p['total_canastas']} canastas llenas\n"
        f"  {p['dias']} días registrados\n\n"
        f"🧺 *VENTAS*\n"
        f"  {v['num_ventas']} ventas realizadas\n"
        f"  {v['canastas']:.0f} canastas vendidas\n"
        f"  {v['huevos_sueltos']:.0f} huevos sueltos\n"
        f"  💰 Ingresos: *${v['ingresos_total']:,.0f}*\n"
        f"  ✅ Cobrado: ${v['cobrado']:,.0f}\n"
        f"  ⏳ Por cobrar: ${v['por_cobrar']:,.0f}\n\n"
        f"💸 *GASTOS*\n"
        f"  {g['num']} gastos registrados\n"
        f"  Total: ${g['total']:,.0f}\n\n"
        f"📋 Pedidos pendientes: {e['pedidos_pendientes']}\n\n"
        f"{emoji} *GANANCIA NETA: ${ganancia:,.0f}*\n"
        f"💲 *PRECIOS*\n"
        "• _precio canasta 9000_ — cambia precio canasta\n"
        "• _precio cubeta 13000_ — cambia precio cubeta\n"
        "• _precio huevo 350_ — cambia precio huevo suelto\n"
        "• _precios_ — ver precios actuales\n"
        "• _historial precio canasta_ — ver cambios\n"
        "━━━━━━━━━━━━━━━━━━"
    )


def _formato_pendientes() -> str:
    pedidos = get_pedidos_pendientes()
    if not pedidos:
        return "✅ No hay pedidos pendientes. ¡Todo entregado!"
    lines = [f"📋 *Pedidos pendientes — {len(pedidos)}*\n━━━━━━━━━━━━━━━"]
    for p in pedidos:
        unidad = "canastas" if p["tipo"] == "canasta" else "huevos"
        precio_txt = f" × ${p['precio_unit']:,.0f}" if p.get("precio_unit") else ""
        total_txt  = f" = ${p['total']:,.0f}" if p.get("total") else ""
        lines.append(
            f"#{p['id']} 👤 *{p['cliente_nombre']}*\n"
            f"   📦 {p['cantidad']:.0f} {unidad}{precio_txt}{total_txt}\n"
            f"   📅 Pedido: {p['fecha_pedido']}"
        )
    lines.append(f"\nPara entregar escribe:\n_entregué a [nombre]_")
    return "\n".join(lines)


def _formato_deudas() -> str:
    deudas = get_deudas()
    if not deudas:
        return "✅ ¡No hay deudas pendientes! Todo cobrado."
    total = sum(d["total_debe"] for d in deudas)
    lines = [f"⏳ *Clientes que deben*\n━━━━━━━━━━━━━━━"]
    for d in deudas:
        lines.append(f"👤 *{d['cliente_nombre']}*: ${d['total_debe']:,.0f} ({d['num_ventas']} compra(s))")
    lines.append(f"━━━━━━━━━━━━━━━\nTotal por cobrar: *${total:,.0f}*")
    lines.append(f"\nCuando paguen escribe:\n_pagó [nombre]_")
    return "\n".join(lines)


def _formato_precios() -> str:
    precios = get_precios()
    lines = ["💲 *Precios actuales*\n━━━━━━━━━━━━━━━"]
    emojis = {"canasta": "🧺", "cubeta": "🪣", "huevo": "🥚"}
    for prod, data in precios.items():
        e = emojis.get(prod, "📦")
        lines.append(f"{e} {prod.title()}: *${data['precio']:,.0f}* ({data['huevos']} huevos)")
    lines.append("\nPara cambiar escribe:\n_precio canasta 9500_")
    return "\n".join(lines)


def _formato_historial_precios(producto: str = None) -> str:
    hist = get_historial_precios(producto)
    if not hist:
        prod_txt = producto or "todos"
        return f"📋 No hay cambios de precio registrados para {prod_txt}."
    titulo = f"precio {producto}" if producto else "todos los productos"
    lines = [f"📋 *Historial de precios — {titulo}*\n━━━━━━━━━━━━━━━"]
    for h in hist:
        ant = f"${h['precio_anterior']:,.0f} → " if h["precio_anterior"] else ""
        lines.append(f"• {h['fecha']} | {h['producto'].title()}: {ant}*${h['precio_nuevo']:,.0f}*")
    return "\n".join(lines)


def _menu_ayuda() -> str:
    return (
        "🐔 *Huevos AI* — Comandos disponibles\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🧺 *REGISTRAR VENTA*\n"
        "_venta Juan 3 canastas 8000 pagó_\n"
        "_venta María 50 huevos 300 debe_\n\n"
        "📋 *REGISTRAR PEDIDO*\n"
        "_pedido Pedro 5 canastas 8000_\n\n"
        "🚚 *ENTREGAR PEDIDO*\n"
        "_entregué a Pedro_\n\n"
        "💳 *REGISTRAR PAGO*\n"
        "_pagó Juan_ o _cobré a María_\n\n"
        "💸 *REGISTRAR GASTO*\n"
        "_gasto concentrado 45000_\n\n"
        "🥚 *PRODUCCIÓN DEL DÍA*\n"
        "_hoy 850 huevos_\n\n"
        "📊 *CONSULTAS*\n"
        "• _ventas hoy_ — ventas de hoy\n"
        "• _semana_ — resumen semanal\n"
        "• _pendientes_ — pedidos por entregar\n"
        "• _deudas_ — quién debe\n"
        "• _gastos_ — gastos de la semana\n"
        "• _clientes_ — lista de clientes\n"
        "━━━━━━━━━━━━━━━━━━"
    )
