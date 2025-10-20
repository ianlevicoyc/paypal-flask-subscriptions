Sistema de Suscripciones con PayPal, Flask y MySQL

Este proyecto es una aplicación web full-stack desarrollada en Python con Flask, que demuestra la integración completa con la API de PayPal para gestionar suscripciones, la persistencia de datos en una base de datos MySQL y la gestión de eventos en tiempo real a través de webhooks.

✨ Características Principales

Integración Completa con API de PayPal: Se comunica de forma segura con la API REST de PayPal para obtener tokens de autenticación, crear planes de facturación dinámicos y procesar suscripciones de principio a fin.

Backend Robusto con Flask: Maneja toda la lógica de negocio, incluyendo el flujo de creación, la verificación de suscripciones existentes, y las páginas de éxito y cancelación.

Persistencia en Base de Datos MySQL: Almacena y gestiona el estado de las suscripciones, los detalles de los pagos y los eventos de webhooks en una base de datos relacional, con un esquema bien definido.

Gestión de Eventos con Webhooks: Implementa un endpoint dedicado para recibir, procesar y almacenar notificaciones en tiempo real desde PayPal, como BILLING.SUBSCRIPTION.CREATED y BILLING.SUBSCRIPTION.ACTIVATED, asegurando la sincronización de datos.

Seguridad y Buenas Prácticas: Protege las credenciales sensibles (API keys, contraseñas de base de datos) utilizando variables de entorno, evitando exponerlas en el código fuente.

Frontend Interactivo: Incluye plantillas HTML que guían al usuario a través del proceso de suscripción, proporcionando feedback visual claro en cada paso.

🚀 Tecnologías Utilizadas

🔧 Cómo Empezar

Sigue estos pasos para ejecutar el proyecto en tu máquina local.

Prerrequisitos

Python 3.x

Un servidor de MySQL en ejecución.

Una cuenta de desarrollador de PayPal Sandbox para obtener credenciales de API.

Instalación

Clona el repositorio:

git clone [https://github.com/tu-usuario/paypal-flask-subscriptions.git](https://github.com/tu-usuario/paypal-flask-subscriptions.git)
cd paypal-flask-subscriptions


Crea y activa un entorno virtual:

python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate


Instala las dependencias:

pip install -r requirements.txt


Configura la Base de Datos:

Abre tu cliente de MySQL (como MySQL Workbench, DBeaver, etc.).

Ejecuta los comandos del archivo scripts.sql para crear la base de datos y las tablas necesarias.

Configura tus credenciales (¡Paso clave!):

Crea un archivo llamado .env en la raíz del proyecto (junto a app.py).

Añade tus credenciales de PayPal Sandbox, los datos de tu base de datos y una clave secreta para Flask, siguiendo este formato:

# Credenciales de PayPal Sandbox
PAYPAL_CLIENT_ID=TU_CLIENT_ID_DE_PAYPAL_SANDBOX
PAYPAL_SECRET=TU_SECRET_DE_PAYPAL_SANDBOX
PRODUCT_ID=TU_ID_DE_PRODUCTO_EN_PAYPAL

# Configuración de la Base de Datos
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=tu_usuario_de_mysql
MYSQL_PASSWORD=tu_contraseña_de_mysql
MYSQL_DB=subs

# Clave secreta para Flask
FLASK_SECRET_KEY=genera_una_clave_larga_y_aleatoria_aqui


Ejecuta la aplicación:

python app.py


La aplicación estará corriendo en http://127.0.0.1:5000.