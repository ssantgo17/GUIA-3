import os
from flask import Flask, redirect, url_for, session, render_template, request
from authlib.integrations.flask_client import OAuth
from dotenv import load_dotenv
import requests

# Cargar variables del .env
load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET")

# Variables Auth0
AUTH0_DOMAIN = os.environ.get("AUTH0_DOMAIN")
AUTH0_CLIENT_ID = os.environ.get("AUTH0_CLIENT_ID")
AUTH0_CLIENT_SECRET = os.environ.get("AUTH0_CLIENT_SECRET")
AUTH0_CALLBACK_URL = os.environ.get("AUTH0_CALLBACK_URL")

# Variables Management API
MGMT_CLIENT_ID = os.environ.get("MGMT_CLIENT_ID")
MGMT_CLIENT_SECRET = os.environ.get("MGMT_CLIENT_SECRET")

# Obtener token del Management API
def get_management_token():
    url = f"https://{AUTH0_DOMAIN}/oauth/token"
    payload = {
        "client_id": MGMT_CLIENT_ID,
        "client_secret": MGMT_CLIENT_SECRET,
        "audience": f"https://{AUTH0_DOMAIN}/api/v2/",
        "grant_type": "client_credentials"
    }
    response = requests.post(url, json=payload)
    data = response.json()

    # Debug opcional
    print("TOKEN MGMT:", data)

    return data.get("access_token")


# Configurar Auth0
oauth = OAuth(app)

auth0 = oauth.register(
    "auth0",
    client_id=AUTH0_CLIENT_ID,
    client_secret=AUTH0_CLIENT_SECRET,
    client_kwargs={"scope": "openid profile email"},
    server_metadata_url=f"https://{AUTH0_DOMAIN}/.well-known/openid-configuration",
)


@app.route("/")
def home():
    return "<a href='/login'>Iniciar sesión</a>"


@app.route("/login")
def login():
    return auth0.authorize_redirect(redirect_uri=AUTH0_CALLBACK_URL)


@app.route("/callback")
def callback():
    token = auth0.authorize_access_token()
    session["user"] = token["userinfo"]
    return redirect("/dashboard")


@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")

    user = session["user"]

    return f"""
    <h1>Bienvenido {user.get('name')}</h1>
    <p>Email: {user.get('email')}</p>
    <br>
    <a href='/profile'>Modificar mi perfil</a>
    <br><br>
    <a href='/logout'>Cerrar sesión</a>
    """


@app.route("/profile")
def profile():
    if "user" not in session:
        return redirect("/login")

    # Cargar metadata si existe
    metadata = session["user"].get("user_metadata", {})

    return render_template("profile.html", metadata=metadata)


@app.route("/update_profile", methods=["POST"])
def update_profile():
    if "user" not in session:
        return redirect("/login")

    # Obtener datos del form
    tipo_documento = request.form.get("tipo_documento")
    numero_documento = request.form.get("numero_documento")
    direccion = request.form.get("direccion")
    telefono = request.form.get("telefono")

    # ID del usuario en Auth0
    user_id = session["user"]["sub"]

    # Token del Management API
    mgmt_token = get_management_token()

    url = f"https://{AUTH0_DOMAIN}/api/v2/users/{user_id}"

    headers = {
        "Authorization": f"Bearer {mgmt_token}",
        "Content-Type": "application/json"
    }

    payload = {
        "user_metadata": {
            "tipo_documento": tipo_documento,
            "numero_documento": numero_documento,
            "direccion": direccion,
            "telefono": telefono
        }
    }

    response = requests.patch(url, json=payload, headers=headers)

    # Debug opcional
    print("Respuesta PATCH:", response.status_code, response.text)

    if response.status_code != 200:
        return f"Error al actualizar: {response.text}", 500

    # Actualizar la metadata en sesión
    session["user"]["user_metadata"] = payload["user_metadata"]

    return redirect("/profile")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(
        f"https://{AUTH0_DOMAIN}/v2/logout?"
        f"client_id={AUTH0_CLIENT_ID}&"
        f"returnTo=http://localhost:5000/"
    )


if __name__ == "__main__":
    app.run(debug=True)
