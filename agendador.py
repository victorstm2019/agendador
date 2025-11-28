# agendador.py (versão SQL-backed — use no lugar do atual)
import os
import json
import hashlib
import secrets
import threading
from datetime import datetime, timedelta
from uuid import uuid4

from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
from functools import wraps
import jwt
import datetime as _dt

import db_manager
import pyodbc

# módulos novos
import configuracao
import queryedados

# Config
BASE_DIR = os.path.dirname(__file__)
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

DEFAULT_ADMIN_PASS = "hiperadm"
_SESSION_TTL = timedelta(hours=2)
_MAX_TENTATIVAS = 5

app = Flask(__name__, template_folder="templates")
CORS(app)
app.config["SECRET_KEY"] = os.environ.get("AGENDADOR_SECRET", secrets.token_hex(32))

# Helpers hashing
def _sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def _verify_hash_from_db(stored, password):
    if stored is None:
        return False
    if isinstance(stored, (bytes, bytearray)):
        return hashlib.sha256(password.encode("utf-8")).digest() == stored
    if isinstance(stored, str):
        s = stored.strip()
        if len(s) == 64 and all(c in "0123456789abcdefABCDEF" for c in s):
            return _sha256_hex(password).lower() == s.lower()
        return _sha256_hex(password).lower() == s.lower()
    return False

# JWT decorator
def token_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        token = None
        if "Authorization" in request.headers:
            token = request.headers["Authorization"].replace("Bearer ", "")
        if not token:
            return jsonify({"success": False, "message": "Token ausente"}), 401
        try:
            payload = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
            request.user = payload.get("user")
        except Exception:
            return jsonify({"success": False, "message": "Token inválido"}), 401
        return f(*args, **kwargs)
    return wrapper

# -------------------------
# Startup: inicializar DB se possível
# -------------------------
try:
    db_manager.inicializar_banco()
except Exception:
    pass

# -------------------------
# Serve frontend
# -------------------------
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/<path:html>")
def paginas(html):
    # serve any template under templates/
    return render_template(html)

@app.route("/static/<path:filename>")
def static_files(filename):
    return send_from_directory(os.path.join(BASE_DIR, "static"), filename)

# -------------------------
# Admin login (uses admin table)
# -------------------------
@app.route("/api/admin/login", methods=["POST"])
def api_admin_login():
    data = request.get_json() or {}
    password = data.get("password", "")
    try:
        conn = db_manager.abrir_conexao()
        cur = conn.cursor()
        cur.execute("SELECT id, senha_hash, tentativas, bloqueado FROM admin WHERE id = 1")
        row = cur.fetchone()
        if row:
            admin_id = row[0]
            stored = row[1]
            attempts = row[2] or 0
            locked = bool(row[3])
            if locked:
                return jsonify({"success": False, "message": "Conta de administrador bloqueada."}), 403
            if _verify_hash_from_db(stored, password):
                try:
                    cur.execute("UPDATE admin SET tentativas = 0 WHERE id = ?", (admin_id,))
                    conn.commit()
                except Exception:
                    pass
                token = jwt.encode({"user": "admin", "exp": _dt.datetime.utcnow() + _dt.timedelta(hours=12)}, app.config["SECRET_KEY"], algorithm="HS256")
                if isinstance(token, bytes):
                    token = token.decode()
                return jsonify({"success": True, "token": token})
            else:
                attempts += 1
                locked_flag = 1 if attempts >= _MAX_TENTATIVAS else 0
                try:
                    cur.execute("UPDATE admin SET tentativas = ?, bloqueado = ? WHERE id = ?", (attempts, locked_flag, admin_id))
                    conn.commit()
                except Exception:
                    pass
                remaining = max(0, _MAX_TENTATIVAS - attempts)
                if locked_flag:
                    return jsonify({"success": False, "message": "Conta de administrador bloqueada após tentativas."}), 401
                return jsonify({"success": False, "message": f"Senha incorreta. Tentativas restantes: {remaining}"}), 401
    except Exception:
        # fallback to local config file admin password
        cfg = configuracao.carregar_local_config()
        admin_pass = cfg.get("admin_password", DEFAULT_ADMIN_PASS)
        if password == admin_pass:
            token = jwt.encode({"user": "admin", "exp": _dt.datetime.utcnow() + _dt.timedelta(hours=12)}, app.config["SECRET_KEY"], algorithm="HS256")
            if isinstance(token, bytes):
                token = token.decode()
            return jsonify({"success": True, "token": token, "offline": True})
        return jsonify({"success": False, "message": "Senha incorreta."}), 401

# -------------------------
# User login (users table)
# -------------------------
@app.route("/api/user/login", methods=["POST"])
def api_user_login():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"success": False, "message": "username e password obrigatórios."}), 400
    try:
        conn = db_manager.abrir_conexao()
        cur = conn.cursor()
        cur.execute("SELECT id, senha_hash, tentativas, bloqueado, first_access FROM users WHERE username = ?", (username,))
        row = cur.fetchone()
        if not row:
            return jsonify({"success": False, "message": "Usuário não encontrado."}), 404
        user_id = row[0]
        stored = row[1]
        attempts = row[2] or 0
        locked = bool(row[3])
        first_access = bool(row[4]) if len(row) > 4 else False
        if locked:
            return jsonify({"success": False, "message": "Conta bloqueada. Peça ao admin."}), 403
        if first_access and (stored is None or stored == ""):
            return jsonify({"success": False, "first_access": True})
        if _verify_hash_from_db(stored, password):
            try:
                cur.execute("UPDATE users SET tentativas = 0 WHERE id = ?", (user_id,))
                conn.commit()
            except Exception:
                pass
            token = jwt.encode({"user": username, "exp": _dt.datetime.utcnow() + _dt.timedelta(hours=12)}, app.config["SECRET_KEY"], algorithm="HS256")
            if isinstance(token, bytes):
                token = token.decode()
            return jsonify({"success": True, "token": token})
        else:
            attempts += 1
            locked_flag = 1 if attempts >= _MAX_TENTATIVAS else 0
            try:
                cur.execute("UPDATE users SET tentativas = ?, bloqueado = ? WHERE id = ?", (attempts, locked_flag, user_id))
                conn.commit()
            except Exception:
                pass
            remaining = max(0, _MAX_TENTATIVAS - attempts)
            if locked_flag:
                return jsonify({"success": False, "message": "Conta bloqueada após tentativas. Peça ao administrador."}), 401
            return jsonify({"success": False, "message": f"Senha incorreta. Tentativas restantes: {remaining}"}), 401
    except Exception as e:
        return jsonify({"success": False, "message": f"Erro ao acessar DB: {e}"}), 500

# -------------------------
# SQLServer config endpoints (uses local config file to store connection params)
# -------------------------
@app.route("/api/sqlserver/test", methods=["POST"])
@token_required
def api_sqlserver_test():
    data = request.get_json() or {}
    ok, msg = configuracao.testar_conexao_sqlserver(data)
    status = 200 if ok else 400
    return jsonify({"success": ok, "message": msg}), status

@app.route("/api/sqlserver/config", methods=["POST"])
@token_required
def api_sqlserver_config():
    data = request.get_json() or {}
    # save local connection params to config.json; they are used by db_manager to open connection
    configuracao.salvar_local_config({
        "server": data.get("server",""),
        "database": data.get("database",""),
        "username": data.get("username",""),
        "password": data.get("password","")
    })
    return jsonify({"success": True, "config": configuracao.carregar_local_config().get("server")})

# -------------------------
# Query endpoints (uses queryedados)
# -------------------------
@app.route("/api/query/list", methods=["GET"])
@token_required
def api_query_list():
    queries = queryedados.listar_queries() or {}
    query_list = [{"name": name, "sql": sql} for name, sql in queries.items()]
    return jsonify({"success": True, "queries": query_list})

@app.route("/api/query/save", methods=["POST"])
@token_required
def api_query_save():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    sql = (data.get("sql") or "").strip()
    if not name or not sql:
        return jsonify({"success": False, "message": "Nome e SQL são obrigatórios"}), 400
    queryedados.salvar_query(name, sql)
    queries = queryedados.listar_queries() or {}
    return jsonify({"success": True, "message": "Query salva com sucesso!", "queries": [{"name": n, "sql": s} for n,s in queries.items()]})

@app.route("/api/query/delete", methods=["POST"])
@token_required
def api_query_delete():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"success": False, "message": "Nome da query é obrigatório"}), 400
    ok = queryedados.deletar_query(name)
    if ok:
        queries = queryedados.listar_queries() or {}
        return jsonify({"success": True, "message": "Query deletada com sucesso!", "queries": [{"name": n, "sql": s} for n,s in queries.items()]})
    return jsonify({"success": False, "message": "Query não encontrada"}), 404

@app.route("/api/query/execute", methods=["POST"])
@token_required
def api_query_execute():
    data = request.get_json() or {}
    sql = (data.get("sql") or "").strip()
    if not sql:
        return jsonify({"success": False, "message": "SQL obrigatório"}), 400
    try:
        cols, rows = queryedados.executar_query_sql(sql)
        return jsonify({"success": True, "columns": cols, "data": rows, "row_count": len(rows)})
    except pyodbc.Error as db_e:
        # Tratamento explícito de erro do PyODBC
        return jsonify({"success": False, "message": f"Erro de Banco de Dados: {str(db_e)}"}), 400
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 400

# -------------------------
# Start
# -------------------------
if __name__ == "__main__":
    print("Agendador iniciado. Abra http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)

    