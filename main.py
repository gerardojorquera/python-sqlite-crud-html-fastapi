import sqlite3
from fastapi import FastAPI, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
# 1. IMPORTA EL MIDDLEWARE DE SESIÓN
from starlette.middleware.sessions import SessionMiddleware 

app = FastAPI()
templates = Jinja2Templates(directory="templates") # Plantillas para renderizar HTML
DB_NAME = "usuarios.db"

# 2. ACTIVA EL MIDDLEWARE (Usa una clave secreta cualquiera)
app.add_middleware(SessionMiddleware, secret_key="mi_clave_secreta_super_segura")

# --- CONFIGURACIÓN E INICIALIZACIÓN DE LA BASE DE DATOS ---
def init_db():
    """Crea la tabla de usuarios si no existe al iniciar la app."""
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                username TEXT PRIMARY KEY,
                password TEXT NOT NULL,
                fullname TEXT NOT NULL,
                email TEXT NOT NULL
            )
        """)
        conn.commit()

# Ejecutamos la inicialización al cargar el script
init_db()

# --- UTILIDAD PARA MENSAJES FLASH ---
def flash(request: Request, message: str, category: str = "success"):
    """Guarda el mensaje de forma segura dentro de la sesión del navegador."""
    if "flash_messages" not in request.session:
        request.session["flash_messages"] = []
    request.session["flash_messages"].append({"message": message, "category": category})

def get_flashed_messages(request: Request):
    """Extrae los mensajes de la sesión y los borra para que no aparezcan dos veces."""
    messages = request.session.pop("flash_messages", [])
    return messages

# Registramos la nueva función global para Jinja2
templates.env.globals.update(get_flashed_messages=get_flashed_messages)
# --- RUTAS DE LA APLICACIÓN ---
"""
@app.get("/")
def read_root():
    return {"status": "Servidor corriendo exitosamente!!!"}
"""
# 1. Asignas ambos decoradores a la misma función de Python
@app.get("/")
@app.get("/listar-usuarios", response_class=HTMLResponse)
def mostrar_formulario(request: Request):
    # Ejemplo de datos que vendrían de tu base de datos o lista
    """
    lista_usuarios_db = [
        {"username": "juan99", "fullname": "Juan Pérez", "email": "juan@correo.com"},
        {"username": "maria_dev", "fullname": "María López", "email": "maria@correo.com"}
    ]
    """
    # Conexión a la base de datos SQLite para obtener los usuarios
        # 1. Leer los usuarios reales directamente desde SQLite
    with sqlite3.connect(DB_NAME) as conn:
        # Permite acceder a las columnas por su nombre en lugar de por índice numérico
        conn.row_factory = sqlite3.Row 
        cursor = conn.cursor()
        cursor.execute("SELECT username, fullname, email FROM usuarios")
        # Convertimos las filas de SQLite en una lista de diccionarios estándar para Jinja2
        lista_usuarios_db = [dict(row) for row in cursor.fetchall()]
        # Python calcula el tamaño de la lista de forma exacta
        total_usuarios = len(lista_usuarios_db)
    return templates.TemplateResponse(
        request, 
        "listar-usuarios.html", 
        {"usuarios": lista_usuarios_db, "total_usuarios": total_usuarios}  # <- Aquí inyectas los datos a Jinja2
    )

@app.get("/registrar-usuario", response_class=HTMLResponse)
def mostrar_formulario_registro(request: Request):
    # Pasamos usuario=None para indicarle a la plantilla que es un registro nuevo
    return templates.TemplateResponse(request, "registrar-usuario.html", {"usuario": None})

@app.get("/editar-usuario/{username}", response_class=HTMLResponse)
def mostrar_formulario_edicion(username: str, request: Request):
    """Busca al usuario en la BD y carga el mismo formulario precargado."""
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT username, fullname, email FROM usuarios WHERE username = ?", (username,))
        usuario = cursor.fetchone()
        
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
        
    # Pasamos los datos del usuario encontrado a la misma plantilla
    return templates.TemplateResponse(request, "registrar-usuario.html", {"usuario": dict(usuario)})

# --- RUTA POST UNIFICADA (PROCESAMIENTO INTELIGENTE) ---

@app.post("/guardar-usuario")
async def guardar_usuario(
    request: Request, # Añadimos el objeto request aquí para poder usar la función flash
    username: str = Form(...),
    fullname: str = Form(...),
    email: str = Form(...),
    password: str = Form(None)
):
    # Creamos una respuesta de redirección inicial
    response = RedirectResponse(url="/listar-usuarios", status_code=303)
    
    try:
        with sqlite3.connect(DB_NAME) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM usuarios WHERE username = ?", (username,))
            usuario_existe = cursor.fetchone()
            
            if usuario_existe:
                # MODO EDICIÓN
                cursor.execute(
                    "UPDATE usuarios SET fullname = ?, email = ? WHERE username = ?",
                    (fullname, email, username)
                )
                flash(request, f"Usuario '{username}' modificado correctamente", "success")
            else:
                # MODO REGISTRO
                if not password:
                    flash(request, "Se produjo un error: La contraseña es obligatoria para nuevos registros.", "danger")
                    return RedirectResponse(url="/registrar-usuario", status_code=303)
                    
                cursor.execute(
                    "INSERT INTO usuarios (username, password, fullname, email) VALUES (?, ?, ?, ?)",
                    (username, password, fullname, email)
                )
                flash(request, f"Usuario '{username}' registrado correctamente", "success")
                
            conn.commit()
    except Exception as e:
        # Captura cualquier fallo de base de datos (ej. pérdida de conexión, bloqueos)
        flash(request, "Se produjo un error durante la acción en la base de datos.", "danger")
        
    return response

@app.delete("/eliminar-usuario/{username}")
def eliminar_usuario(username: str, request: Request):
    try:
        with sqlite3.connect(DB_NAME) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM usuarios WHERE username = ?", (username,))
            conn.commit()
        # Nota: Como la eliminación usa Fetch (AJAX), guardamos el mensaje para la siguiente recarga
        flash(request, f"Usuario '{username}' eliminado correctamente", "success")
        return {"status": "ok"}
    except Exception:
        flash(request, f"Se produjo un error al intentar eliminar el usuario '{username}'.", "danger")
        return {"status": "error"}, 500

"""    
@app.post("/registrar-usuario")
async def registrar_usuario(
    username: str = Form(...),
    password: str = Form(...),
    fullname: str = Form(...),
    email: str = Form(...)
):
    try:
        with sqlite3.connect(DB_NAME) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO usuarios (username, password, fullname, email) VALUES (?, ?, ?, ?)",
                (username, password, fullname, email)
            )
            conn.commit()
    except sqlite3.IntegrityError:
        # Manejo simple por si el 'username' (PRIMARY KEY) ya existe en la base de datos
        return {"error": "El nombre de usuario ya está registrado."}

    # 3. En lugar de devolver un JSON, redirigimos al usuario al listado principal (código 303 See Other)
    return RedirectResponse(url="/listar-usuarios", status_code=303)
"""