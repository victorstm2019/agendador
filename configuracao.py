# import os
# import json
# import threading
# import pyodbc

# BASE_DIR = os.path.dirname(__file__)
# CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

# _lock = threading.Lock()


# def _normalizar_config(cfg):
#     """
#     Aceita tanto formato antigo:
#         { "server": "...", "database": "...", ... }

#     Quanto novo formato:
#         { "db": { "server": "...", ... } }

#     E retorna apenas:
#         { "server": "...", "database": "...", ... }
#     """
#     if not isinstance(cfg, dict):
#         return {}

#     # novo formato
#     if "db" in cfg and isinstance(cfg["db"], dict):
#         db = cfg["db"]
#         return {
#             "server": db.get("server", ""),
#             "database": db.get("database", ""),
#             "username": db.get("username", ""),
#             "password": db.get("password", ""),
#             "admin_password": cfg.get("admin_password", "hiperadm")
#         }

#     # formato antigo
#     return {
#         "server": cfg.get("server", ""),
#         "database": cfg.get("database", ""),
#         "username": cfg.get("username", ""),
#         "password": cfg.get("password", ""),
#         "admin_password": cfg.get("admin_password", "hiperadm")
#     }


# def carregar_local_config():
#     """Carrega config.json e normaliza estrutura independente do formato."""
#     with _lock:
#         if not os.path.exists(CONFIG_FILE):
#             # cria padrão
#             cfg = {
#                 "server": "localhost\\SQLEXPRESS",
#                 "database": "AgendadorDB",
#                 "username": "sa",
#                 "password": "",
#                 "admin_password": "hiperadm"
#             }
#             with open(CONFIG_FILE, "w", encoding="utf-8") as f:
#                 json.dump(cfg, f, indent=2, ensure_ascii=False)
#             return cfg

#         try:
#             with open(CONFIG_FILE, "r", encoding="utf-8") as f:
#                 cfg = json.load(f)
#                 return _normalizar_config(cfg)
#         except Exception:
#             return {
#                 "server": "localhost\\SQLEXPRESS",
#                 "database": "AgendadorDB",
#                 "username": "sa",
#                 "password": "",
#                 "admin_password": "hiperadm"
#             }


# def salvar_local_config(cfg: dict):
#     """
#     Salva sempre no formato novo:
#     {
#         "db": { server, database, username, password },
#         "admin_password": ...
#     }
#     """
#     cfg = cfg or {}

#     # carrega config atual (normalizada)
#     atual = carregar_local_config()

#     # monta nova estrutura persistida
#     persist = {
#         "db": {
#             "server": cfg.get("server", atual["server"]),
#             "database": cfg.get("database", atual["database"]),
#             "username": cfg.get("username", atual["username"]),
#             "password": cfg.get("password", atual["password"]),
#         },
#         "admin_password": cfg.get("admin_password", atual["admin_password"])
#     }

#     with _lock:
#         with open(CONFIG_FILE, "w", encoding="utf-8") as f:
#             json.dump(persist, f, indent=2, ensure_ascii=False)

#     return True


# def get_connection_string(cfg=None):
#     """Gera string de conexão usando cfg normalizado."""
#     cfg = cfg or carregar_local_config()
#     server = cfg["server"]
#     database = cfg["database"]
#     username = cfg["username"]
#     password = cfg["password"]

#     conn_str = (
#         f"Driver={{ODBC Driver 17 for SQL Server}};"
#         f"Server={server};Database={database};"
#     )

#     if username:
#         conn_str += f"UID={username};PWD={password};"
#     else:
#         conn_str += "Trusted_Connection=yes;"

#     return conn_str


# def testar_conexao_sqlserver(cfg=None, timeout=5):
#     """Testa a conexão usando o formato novo ou antigo."""
#     cfg = _normalizar_config(cfg or carregar_local_config())
#     conn_str = get_connection_string(cfg)

#     try:
#         conn = pyodbc.connect(conn_str, timeout=timeout)
#         conn.close()
#         return True, "Conexão bem-sucedida!"
#     except Exception as e:
#         return False, f"Erro: {e}"


import os
import json
import threading
import pyodbc

BASE_DIR = os.path.dirname(__file__)
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

_lock = threading.Lock()

def _normalizar_config(cfg):
    if not isinstance(cfg, dict):
        return {}
    if "db" in cfg and isinstance(cfg["db"], dict):
        db = cfg["db"]
        return {
            "server": db.get("server", ""),
            "database": db.get("database", ""),
            "username": db.get("username", ""),
            "password": db.get("password", ""),
            "admin_password": cfg.get("admin_password", "hiperadm")
        }
    return {
        "server": cfg.get("server", ""),
        "database": cfg.get("database", ""),
        "username": cfg.get("username", ""),
        "password": cfg.get("password", ""),
        "admin_password": cfg.get("admin_password", "hiperadm")
    }

def carregar_local_config():
    with _lock:
        if not os.path.exists(CONFIG_FILE):
            cfg = {
                "server": "localhost\\SQLEXPRESS",
                "database": "AgendadorDB",
                "username": "sa",
                "password": "",
                "admin_password": "hiperadm"
            }
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
            return cfg

        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                return _normalizar_config(cfg)
        except Exception:
            return {
                "server": "localhost\\SQLEXPRESS",
                "database": "AgendadorDB",
                "username": "sa",
                "password": "",
                "admin_password": "hiperadm"
            }

def salvar_local_config(cfg: dict):
    cfg = cfg or {}
    atual = carregar_local_config()
    persist = {
        "db": {
            "server": cfg.get("server", atual["server"]),
            "database": cfg.get("database", atual["database"]),
            "username": cfg.get("username", atual["username"]),
            "password": cfg.get("password", atual["password"]),
        },
        "admin_password": cfg.get("admin_password", atual["admin_password"])
    }
    with _lock:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(persist, f, indent=2, ensure_ascii=False)
    return True

def get_connection_string(cfg=None):
    cfg = cfg or carregar_local_config()
    server = cfg["server"]
    database = cfg["database"]
    username = cfg["username"]
    password = cfg["password"]
    
    conn_str = (
        f"Driver={{ODBC Driver 17 for SQL Server}};"
        f"Server={server};Database={database};"
        f"TrustServerCertificate=yes;"
    )
    if username:
        conn_str += f"UID={username};PWD={password};"
    else:
        conn_str += "Trusted_Connection=yes;"
    return conn_str

def testar_conexao_sqlserver(cfg=None, timeout=5):
    cfg = _normalizar_config(cfg or carregar_local_config())
    conn_str = get_connection_string(cfg)
    try:
        conn = pyodbc.connect(conn_str, timeout=timeout)
        conn.close()
        return True, "Conexão bem-sucedida!"
    except Exception as e:
        return False, f"Erro: {e}"