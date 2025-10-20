# -----------------------------------------------------------------------------
# Importaciones necesarias
# -----------------------------------------------------------------------------
import os
import requests
import base64
import mysql.connector
import json
from flask import Flask, request, render_template, jsonify, session
from dotenv import load_dotenv

# Carga las variables de entorno desde el archivo .env al inicio de la aplicación
load_dotenv()

# -----------------------------------------------------------------------------
# Configuración de la aplicación Flask
# -----------------------------------------------------------------------------
app = Flask(__name__)
# Lee la clave secreta desde las variables de entorno para mayor seguridad
app.secret_key = os.getenv("FLASK_SECRET_KEY")

# -----------------------------------------------------------------------------
# Credenciales y configuración leídas desde el entorno (archivo .env)
# -----------------------------------------------------------------------------
# Credenciales de PayPal
PAYPAL_CLIENT_ID = os.getenv("PAYPAL_CLIENT_ID")
PAYPAL_SECRET = os.getenv("PAYPAL_SECRET")
PAYPAL_API_BASE = "https://api-m.sandbox.paypal.com"

# Configuración de la Base de Datos
MYSQL_HOST = os.getenv("MYSQL_HOST")
MYSQL_PORT = os.getenv("MYSQL_PORT")
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
MYSQL_DB = os.getenv("MYSQL_DB")

# -----------------------------------------------------------------------------
# Funciones de utilidad (PayPal y Base de Datos)
# -----------------------------------------------------------------------------

def obtener_token_paypal():
    """Obtiene un token de autenticación de la API de PayPal."""
    url = f"{PAYPAL_API_BASE}/v1/oauth2/token"
    auth = (PAYPAL_CLIENT_ID, PAYPAL_SECRET)
    headers = {"Accept": "application/json", "Accept-Language": "en_US"}
    data = {"grant_type": "client_credentials"}
    try:
        response = requests.post(url, headers=headers, data=data, auth=auth)
        response.raise_for_status()
        return response.json()["access_token"]
    except requests.exceptions.RequestException as e:
        print(f"Error al obtener token de PayPal: {e}")
        return None

def get_db_connection():
    """Establece y retorna una conexión con la base de datos MySQL."""
    try:
        return mysql.connector.connect(
            host=MYSQL_HOST,
            port=MYSQL_PORT,
            user=MYSQL_USER,
            password=MYSQL_PASSWORD,
            database=MYSQL_DB
        )
    except mysql.connector.Error as err:
        print(f"Error al conectar con la base de datos: {err}")
        return None

# -----------------------------------------------------------------------------
# Rutas de la aplicación (Frontend)
# -----------------------------------------------------------------------------

@app.route('/')
def auto_suscripcion():
    nombre = request.args.get("nombre")
    apellido = request.args.get("apellido")
    correo = request.args.get("correo")

    if not all([nombre, apellido, correo]):
        return render_template("formulario.html")

    conn = None
    try:
        conn = get_db_connection()
        if conn and has_active_subscription(conn, correo):
            return render_template("suscripcion_activa.html", correo=correo)
    except Exception as e:
        return f"⚠️ Error al verificar suscripción: {str(e)}"
    finally:
        if conn and conn.is_connected():
            conn.close()

    return render_template("auto_suscripcion.html", nombre=nombre, apellido=apellido, correo=correo)

@app.route('/suscripcion_exitosa')
def suscripcion_exitosa():
    subscription_id = request.args.get("subscription_id")
    correo_codificado = request.args.get("correo_formulario")

    if not subscription_id or not correo_codificado:
        return "❌ Faltan parámetros en la URL."

    try:
        correo_formulario = base64.urlsafe_b64decode(correo_codificado.encode()).decode()
    except Exception:
        correo_formulario = "Error al decodificar"

    token = obtener_token_paypal()
    if not token:
        return "❌ Error de autenticación con PayPal."

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    url = f"{PAYPAL_API_BASE}/v1/billing/subscriptions/{subscription_id}"
    r = requests.get(url, headers=headers, timeout=20)
    
    if r.status_code != 200:
        return "❌ Error al verificar la suscripción."

    datos = r.json()
    estado = datos.get("status")
    plan_id = datos.get("plan_id")
    correo_suscriptor = datos.get("subscriber", {}).get("email_address")
    
    amount_value = datos.get("billing_info", {}).get("last_payment", {}).get("amount", {}).get("value")

    coincide = (correo_formulario == correo_suscriptor)

    print("\n🟡 COMPROBACIÓN DE CORREO")
    print(f"📥 Correo ingresado en URL: {correo_formulario}")
    print(f"📤 Correo devuelto por PayPal: {correo_suscriptor}")
    print(f"✅ ¿Coinciden? {coincide}\n")

    try:
        upsert_subscription(subscription_id, plan_id, correo_formulario, correo_suscriptor, estado)
        save_payment(correo_suscriptor or correo_formulario, subscription_id, plan_id, estado, amount_value)
    except Exception as e:
        print(f"⚠️ Error guardando datos en DB: {e}")

    if estado == "ACTIVE":
        return render_template(
            "suscripcion_exitosa.html",
            correo=correo_suscriptor,
            subscription_id=subscription_id,
            correo_formulario=correo_formulario,
            coincide=coincide
        )
    else:
        return f"⚠️ Suscripción no está activa. Estado actual: {estado}"

@app.route('/suscripcion_cancelada')
def suscripcion_cancelada():
    return render_template("suscripcion_cancelada.html")

# -----------------------------------------------------------------------------
# Rutas de la API (Backend)
# -----------------------------------------------------------------------------

@app.route('/api/suscripciones/iniciar', methods=['POST'])
def iniciar_suscripcion():
    datos = request.get_json()
    nombre = datos.get("nombre")
    apellido = datos.get("apellido")
    correo = datos.get("correo")

    conn = None
    try:
        conn = get_db_connection()
        if conn and has_active_subscription(conn, correo):
            return jsonify({"error": "YA_ACTIVA", "mensaje": "Tu cuenta ya tiene una suscripción activa."}), 409
    except Exception as e:
        return jsonify({"error": f"Error al validar suscripción existente: {str(e)}"}), 500
    finally:
        if conn and conn.is_connected():
            conn.close()

    try:
        url_microservicio = f"http://localhost:8086/api/v1/user/email/{correo}"
        respuesta = requests.get(url_microservicio, timeout=10)
        if respuesta.status_code != 200:
            return jsonify({"error": "El correo no está registrado en la plataforma"}), 400
        
        datos_usuario = respuesta.json()
        print("✅ Usuario validado:", datos_usuario)
        session['usuario_id'] = datos_usuario.get('id')
        session['correo'] = datos_usuario.get('email')
    except Exception as e:
        return jsonify({"error": f"Error al validar el correo: {str(e)}"}), 500

    token = obtener_token_paypal()
    if not token:
        return jsonify({"error": "Error al autenticar con PayPal"}), 500

    product_id = os.getenv("PRODUCT_ID", "PROD-5K711938RF214542G") # Usa un valor por defecto si no está en .env
    plan_id = create_paypal_plan(token, product_id)
    if not plan_id:
        return jsonify({"error": "Error al crear el plan en PayPal"}), 500

    subscription_data = create_paypal_subscription(token, plan_id, nombre, apellido, correo)
    if not subscription_data or "url_aprobacion" not in subscription_data:
        return jsonify({"error": "Error al crear la suscripción en PayPal"}), 500

    try:
        upsert_subscription(
            subscription_id=subscription_data["id"],
            plan_id=plan_id,
            user_email=correo,
            subscriber_email=None,
            status="APPROVAL_PENDING"
        )
    except Exception as e:
        print(f"⚠️ No se pudo pre-registrar la suscripción en DB: {e}")

    return jsonify({"mensaje": "Redirigiendo a PayPal", "url_aprobacion": subscription_data["url_aprobacion"]})

# -----------------------------------------------------------------------------
# Rutas de Webhook
# -----------------------------------------------------------------------------

@app.route('/webhooks/paypal', methods=['POST'])
def paypal_webhook():
    event = request.get_json(force=True, silent=True) or {}
    event_id = event.get("id")
    event_type = event.get("event_type")
    resource = event.get("resource", {})
    subscription_id = resource.get("id") or resource.get("subscription_id")

    print(f"📩 Webhook recibido: {event_type} | sub_id={subscription_id}")

    try:
        save_webhook_event(event)
        
        if event_type in ["BILLING.SUBSCRIPTION.CREATED", "BILLING.SUBSCRIPTION.ACTIVATED"]:
            plan_id = resource.get("plan_id")
            subscriber_email = resource.get("subscriber", {}).get("email_address")
            status = "ACTIVE" if event_type == "BILLING.SUBSCRIPTION.ACTIVATED" else "APPROVAL_PENDING"
            upsert_subscription(subscription_id, plan_id, subscriber_email or "", subscriber_email, status)
    except Exception as e:
        print(f"⚠️ Error procesando webhook: {e}")

    return "OK", 200

# -----------------------------------------------------------------------------
# Rutas de Depuración
# -----------------------------------------------------------------------------

@app.route('/debug/payments')
def debug_payments():
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor(dictionary=True) as cur:
            cur.execute("SELECT * FROM subscription_payments ORDER BY id DESC LIMIT 10")
            rows = cur.fetchall()
        return jsonify({"ok": True, "rows": rows})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500
    finally:
        if conn and conn.is_connected():
            conn.close()

@app.route('/debug/webhooks')
def debug_webhooks():
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor(dictionary=True) as cur:
            cur.execute("SELECT id, event_id, event_type, resource_id, received_at FROM webhook_events ORDER BY id DESC LIMIT 20")
            rows = cur.fetchall()
        return jsonify(rows)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if conn and conn.is_connected():
            conn.close()

# -----------------------------------------------------------------------------
# Funciones Auxiliares de PayPal
# -----------------------------------------------------------------------------

def create_paypal_plan(token, product_id):
    url_plan = f"{PAYPAL_API_BASE}/v1/billing/plans"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    body = {
        "product_id": product_id,
        "name": "Plan Mensual Premium",
        "description": "Suscripción mensual al contenido premium",
        "status": "ACTIVE",
        "billing_cycles": [{
            "frequency": {"interval_unit": "MONTH", "interval_count": 1},
            "tenure_type": "REGULAR", "sequence": 1, "total_cycles": 0,
            "pricing_scheme": {"fixed_price": {"value": "9.99", "currency_code": "USD"}}
        }],
        "payment_preferences": {
            "auto_bill_outstanding": True,
            "setup_fee": {"value": "0", "currency_code": "USD"},
            "setup_fee_failure_action": "CONTINUE",
            "payment_failure_threshold": 1
        }
    }
    response = requests.post(url_plan, headers=headers, json=body, timeout=20)
    if response.status_code == 201:
        return response.json()["id"]
    print("❌ Error al crear plan:", response.text)
    return None

def create_paypal_subscription(token, plan_id, nombre, apellido, correo):
    url_subs = f"{PAYPAL_API_BASE}/v1/billing/subscriptions"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    correo_codificado = base64.urlsafe_b64encode(correo.encode()).decode()
    body_subs = {
        "plan_id": plan_id,
        "subscriber": {
            "name": {"given_name": nombre, "surname": apellido},
            "email_address": correo
        },
        "application_context": {
            "brand_name": "TuMarca", "user_action": "SUBSCRIBE_NOW",
            "return_url": f"http://localhost:5000/suscripcion_exitosa?correo_formulario={correo_codificado}",
            "cancel_url": "http://localhost:5000/suscripcion_cancelada"
        }
    }
    response = requests.post(url_subs, headers=headers, json=body_subs, timeout=20)
    if response.status_code == 201:
        data = response.json()
        approve_link = next((link['href'] for link in data['links'] if link['rel'] == 'approve'), data['links'][0]['href'] if data['links'] else None)
        return {"id": data['id'], "url_aprobacion": approve_link}
    print("❌ Error al crear suscripción:", response.text)
    return None

# -----------------------------------------------------------------------------
# Funciones de Base de Datos
# -----------------------------------------------------------------------------

def ensure_core_tables():
    conn = get_db_connection()
    if not conn: return
    with conn.cursor() as cur:
        # Tu DDL (Data Definition Language) para crear las tablas
        cur.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                subscription_id VARCHAR(120) NOT NULL UNIQUE,
                plan_id VARCHAR(120),
                user_email VARCHAR(150) NOT NULL,
                subscriber_email VARCHAR(150) NULL,
                status ENUM('ACTIVE','CANCELLED','SUSPENDED','APPROVAL_PENDING') NOT NULL DEFAULT 'APPROVAL_PENDING',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_user_email (user_email),
                INDEX idx_status (status)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS subscription_payments (
                id INT AUTO_INCREMENT PRIMARY KEY,
                subscription_id VARCHAR(120) NOT NULL,
                amount DECIMAL(10,2) NULL,
                currency CHAR(3) DEFAULT 'USD',
                status VARCHAR(50) NULL,
                paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_sub_payment (subscription_id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS webhook_events (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                event_id VARCHAR(64) NOT NULL UNIQUE,
                event_type VARCHAR(64) NOT NULL,
                resource_id VARCHAR(128) NULL,
                summary VARCHAR(255) NULL,
                payload JSON NOT NULL,
                received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    conn.commit()
    conn.close()

def has_active_subscription(connection, user_email: str) -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT 1 FROM subscriptions WHERE user_email=%s AND status='ACTIVE' LIMIT 1", (user_email,))
        return bool(cur.fetchone())

def upsert_subscription(subscription_id, plan_id, user_email, subscriber_email, status):
    conn = get_db_connection()
    if not conn: return
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO subscriptions (subscription_id, plan_id, user_email, subscriber_email, status)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                plan_id=VALUES(plan_id), user_email=VALUES(user_email),
                subscriber_email=VALUES(subscriber_email), status=VALUES(status)
        """, (subscription_id, plan_id, user_email, subscriber_email, status))
    conn.commit()
    conn.close()

def save_payment(email, subscription_id, plan_id, status, amount):
    conn = get_db_connection()
    if not conn: return
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO subscription_payments (subscription_id, amount, currency, status)
            VALUES (%s, %s, %s, %s)
        """, (subscription_id, amount, "USD", status))
    conn.commit()
    conn.close()

def save_webhook_event(event):
    conn = get_db_connection()
    if not conn: return
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO webhook_events (event_id, event_type, resource_id, summary, payload)
            VALUES (%s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE event_type=VALUES(event_type)
        """, (
            event.get("id"), event.get("event_type"), event.get("resource", {}).get("id"),
            event.get("summary"), json.dumps(event)
        ))
    conn.commit()
    conn.close()

# -----------------------------------------------------------------------------
# Punto de entrada de la aplicación
# -----------------------------------------------------------------------------
if __name__ == '__main__':
    # Creará las tablas al iniciar la app si no existen
    ensure_core_tables()
    app.run(host="127.0.0.1", port=5000, debug=True)

