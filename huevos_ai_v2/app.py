"""
Huevos AI — Servidor principal
"""

from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS
from twilio.twiml.messaging_response import MessagingResponse
from dotenv import load_dotenv
import os

load_dotenv()

from database import init_db, get_estadisticas_semana, get_pedidos_pendientes, get_deudas
from bot import parse_command, handle_command

app = Flask(__name__)
CORS(app)
init_db()


@app.route("/")
def dashboard():
    try:
        stats = get_estadisticas_semana()
        pendientes = get_pedidos_pendientes()
        deudas = get_deudas()
    except Exception:
        stats = {"ventas":{},"gastos":{},"produccion":{},"ganancia_neta":0,"pedidos_pendientes":0}
        pendientes = []
        deudas = []
    return render_template_string(DASHBOARD, stats=stats,
                                  pendientes=pendientes, deudas=deudas)


@app.route("/whatsapp", methods=["POST"])
def whatsapp():
    body = request.form.get("Body", "").strip()
    resp = MessagingResponse()
    if not body:
        resp.message("👋 Hola! Escribe *ayuda* para ver los comandos.")
        return str(resp), 200, {"Content-Type": "text/xml"}
    cmd, params = parse_command(body)
    msg = handle_command(cmd, params)
    resp.message(msg)
    return str(resp), 200, {"Content-Type": "text/xml"}


@app.route("/health")
def health():
    return jsonify({"status": "online", "agent": "Huevos AI"})


@app.route("/api/stats")
def api_stats():
    return jsonify(get_estadisticas_semana())


@app.route("/api/pendientes")
def api_pendientes():
    return jsonify(get_pedidos_pendientes())


DASHBOARD = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Huevos AI — Dashboard</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,sans-serif;background:#faf8f0;color:#111;padding:1rem}
.header{background:#fff;border-radius:12px;padding:1.25rem;margin-bottom:1rem;border:1px solid #e8e0c8;display:flex;align-items:center;gap:12px}
.header h1{font-size:18px;font-weight:600}
.header p{font-size:12px;color:#888;margin-top:2px}
.logo{font-size:32px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:1rem}
.card{background:#fff;border-radius:10px;padding:1rem;border:1px solid #e8e0c8}
.card.green{border-left:4px solid #2d9e5f}
.card.red{border-left:4px solid #e05252}
.card.blue{border-left:4px solid #378ADD}
.card.yellow{border-left:4px solid #e0a020}
.label{font-size:11px;color:#888;margin-bottom:4px}
.val{font-size:22px;font-weight:700;color:#111}
.sub{font-size:11px;color:#aaa;margin-top:2px}
h2{font-size:14px;font-weight:600;margin-bottom:8px;color:#444}
.table{width:100%;border-collapse:collapse;font-size:12px;background:#fff;border-radius:10px;overflow:hidden;border:1px solid #e8e0c8;margin-bottom:1rem}
.table th{background:#f5f0e0;padding:8px 10px;text-align:left;font-weight:600;color:#555;font-size:11px}
.table td{padding:8px 10px;border-bottom:1px solid #f0ead8}
.table tr:last-child td{border-bottom:none}
.badge{display:inline-block;padding:2px 8px;border-radius:10px;font-size:10px;font-weight:600}
.badge-pend{background:#fff3cd;color:#856404}
.badge-debe{background:#fde8e8;color:#a32d2d}
.cmd-box{background:#fff;border:1px solid #e8e0c8;border-radius:10px;padding:1rem;margin-bottom:1rem}
.cmd-box h2{margin-bottom:10px}
.cmd-grid{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.cmd{background:#f5f0e0;border-radius:6px;padding:6px 10px;font-size:11px;font-family:monospace;color:#555}
.disc{font-size:10px;color:#aaa;margin-top:1rem;padding:8px;background:#f9f7f0;border-radius:6px}
</style>
</head>
<body>

<div class="header">
  <div class="logo">🐔</div>
  <div>
    <h1>Huevos AI — Dashboard</h1>
    <p>Gestión inteligente de tu negocio de huevos · Esta semana</p>
  </div>
</div>

<div class="grid">
  <div class="card green">
    <div class="label">Ingresos semana</div>
    <div class="val">${{ "{:,.0f}".format(stats.ventas.get("ingresos_total",0)) }}</div>
    <div class="sub">{{ stats.ventas.get("num_ventas",0) }} ventas</div>
  </div>
  <div class="card red">
    <div class="label">Gastos semana</div>
    <div class="val">${{ "{:,.0f}".format(stats.gastos.get("total",0)) }}</div>
    <div class="sub">{{ stats.gastos.get("num",0) }} gastos</div>
  </div>
  <div class="card blue">
    <div class="label">Ganancia neta</div>
    <div class="val">${{ "{:,.0f}".format(stats.ganancia_neta) }}</div>
    <div class="sub">Ingresos − gastos</div>
  </div>
  <div class="card yellow">
    <div class="label">Por cobrar</div>
    <div class="val">${{ "{:,.0f}".format(stats.ventas.get("por_cobrar",0)) }}</div>
    <div class="sub">Clientes deben</div>
  </div>
  <div class="card">
    <div class="label">Huevos recolectados</div>
    <div class="val">{{ "{:,}".format(stats.produccion.get("total_huevos",0)) }}</div>
    <div class="sub">{{ stats.produccion.get("total_canastas",0) }} canastas</div>
  </div>
  <div class="card">
    <div class="label">Pedidos pendientes</div>
    <div class="val">{{ stats.pedidos_pendientes }}</div>
    <div class="sub">Por entregar</div>
  </div>
</div>

{% if pendientes %}
<h2>📋 Pedidos pendientes</h2>
<table class="table">
  <thead><tr><th>#</th><th>Cliente</th><th>Pedido</th><th>Fecha</th><th>Estado</th></tr></thead>
  <tbody>
  {% for p in pendientes %}
  <tr>
    <td>{{ p.id }}</td>
    <td><b>{{ p.cliente_nombre }}</b></td>
    <td>{{ p.cantidad|int }} {{ "canastas" if p.tipo == "canasta" else "huevos" }}{% if p.total %} — ${{ "{:,.0f}".format(p.total) }}{% endif %}</td>
    <td>{{ p.fecha_pedido }}</td>
    <td><span class="badge badge-pend">⏳ Pendiente</span></td>
  </tr>
  {% endfor %}
  </tbody>
</table>
{% endif %}

{% if deudas %}
<h2>⏳ Clientes que deben</h2>
<table class="table">
  <thead><tr><th>Cliente</th><th>Monto</th><th>Compras</th></tr></thead>
  <tbody>
  {% for d in deudas %}
  <tr>
    <td><b>{{ d.cliente_nombre }}</b></td>
    <td><span class="badge badge-debe">${{ "{:,.0f}".format(d.total_debe) }}</span></td>
    <td>{{ d.num_ventas }}</td>
  </tr>
  {% endfor %}
  </tbody>
</table>
{% endif %}

<div class="cmd-box">
  <h2>📱 Comandos WhatsApp</h2>
  <div class="cmd-grid">
    <div class="cmd">venta Juan 3 canastas 8000 pagó</div>
    <div class="cmd">venta María 50 huevos 300 debe</div>
    <div class="cmd">pedido Pedro 5 canastas 8000</div>
    <div class="cmd">entregué a Pedro</div>
    <div class="cmd">pagó Juan</div>
    <div class="cmd">gasto concentrado 45000</div>
    <div class="cmd">hoy 850 huevos</div>
    <div class="cmd">semana → resumen completo</div>
  </div>
</div>

<div class="disc">Huevos AI · Los datos se guardan en la nube y persisten entre sesiones.</div>

<script>setTimeout(()=>location.reload(), 60000)</script>
</body>
</html>"""


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=False)
