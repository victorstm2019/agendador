import pyodbc
import os
import json
import hashlib

# usamos o mesmo arquivo de config
CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")


# ============================================================
# Normaliza configuração para lidar com ambos formatos:
# - antigo: server, database, username, password
# - novo: db: { server, database, username, password }
# ============================================================
def normalizar_config(cfg):
    if not isinstance(cfg, dict):
        return {}

    # novo formato
    if "db" in cfg and isinstance(cfg["db"], dict):
        db = cfg["db"]
        return {
            "server": db.get("server", ""),
            "database": db.get("database", ""),
            "username": db.get("username", ""),
            "password": db.get("password", "")
        }

    # formato antigo
    return {
        "server": cfg.get("server", ""),
        "database": cfg.get("database", ""),
        "username": cfg.get("username", ""),
        "password": cfg.get("password", "")
    }


# ============================================================
# Carregar configuração do config.json
# ============================================================
def carregar_config():
    if not os.path.exists(CONFIG_FILE):
        return {
            "server": "localhost\\SQLEXPRESS",
            "database": "AgendadorDB",
            "username": "sa",
            "password": "",
        }

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        raw = json.load(f)
        return normalizar_config(raw)


# ============================================================
# Hash seguro para senhas
# ============================================================
def hash_senha(senha: str):
    return hashlib.sha256(senha.encode("utf-8")).hexdigest()


# ============================================================
# Abrir conexão no banco MASTER
# ============================================================
def abrir_conexao_master():
    cfg = carregar_config()
    conn_str = (
        "DRIVER={ODBC Driver 17 for SQL Server};"
        f"SERVER={cfg['server']};"
        "DATABASE=master;"
        f"UID={cfg['username']};"
        f"PWD={cfg['password']};"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str)


# ============================================================
# Abrir conexão no banco AgendadorDB (CORREÇÃO DE ENCODING)
# ============================================================
def abrir_conexao():
    cfg = carregar_config()
    
    # É CRÍTICO IMPORTAR PYODBC AQUI PARA USAR SUAS CONSTANTES
    import pyodbc 
    
    conn_str = (
        "DRIVER={ODBC Driver 17 for SQL Server};"
        f"SERVER={cfg['server']};"
        f"DATABASE={cfg['database']};"
        f"UID={cfg['username']};"
        f"PWD={cfg['password']};"
        "TrustServerCertificate=yes;"
    )
    
    conn = pyodbc.connect(conn_str)

    # 🛑 CORREÇÃO CRÍTICA: Codificação e Converters para SQL Server 🛑
    try:
        # CORREÇÃO PARA O ERRO 0XED: Decodifica dados de string do banco como latin-1
        conn.setdecoding(pyodbc.SQL_WCHAR, encoding='latin-1')
        conn.setdecoding(pyodbc.SQL_CHAR, encoding='latin-1')
        
        # Mantém encoding para o que o Python envia para o DB (geralmente UTF-8 é seguro para input)
        conn.setencoding(encoding='utf-8')
        
        # Garante que tipos MONEY/DECIMAL sejam convertidos para string
        # from pyodbc import SQL_MONEY, SQL_DECIMAL
        def handle_money_to_string(value):
            return str(value) if value is not None else None
        
        # conn.set_output_converter(SQL_MONEY, handle_money_to_string)
        # conn.set_output_converter(SQL_DECIMAL, handle_money_to_string)
    except Exception as conv_e:
        # Em caso de erro na configuração (e.g., driver muito antigo), apenas loga e continua
        print(f"Alerta: Falha ao configurar PyODBC converters/encoding: {conv_e}")
        
    return conn


# ============================================================
# Criar banco de dados AgendadorDB
# ============================================================
def criar_banco():
    cfg = carregar_config()
    conn = abrir_conexao_master()
    try:
        cur = conn.cursor()
        cur.execute(f"""
        IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = '{cfg['database']}')
        BEGIN
            CREATE DATABASE {cfg['database']};
        END
        """)
        conn.commit()
    finally:
        conn.close()


# ============================================================
# Criar tabelas necessárias
# ============================================================
def criar_tabelas():
    conn = abrir_conexao()
    try:
        cur = conn.cursor()

        # TABELA ADMIN
        cur.execute("""
        IF NOT EXISTS (SELECT * FROM sys.objects WHERE name='admin' AND type='U')
        BEGIN
            CREATE TABLE admin (
                id INT IDENTITY(1,1) PRIMARY KEY,
                senha_hash VARCHAR(200) NOT NULL,
                tentativas INT NOT NULL DEFAULT 0,
                bloqueado BIT NOT NULL DEFAULT 0
            );

            -- Senha padrão 'hiperadm'
            INSERT INTO admin (senha_hash) 
            SELECT HASHBYTES('SHA2_256','hiperadm') 
            WHERE NOT EXISTS (SELECT 1 FROM admin);
        END
        """)

        # CONFIG
        cur.execute("""
        IF NOT EXISTS (SELECT * FROM sys.objects WHERE name='config' AND type='U')
        BEGIN
            CREATE TABLE config (
                id INT IDENTITY(1,1) PRIMARY KEY,
                allow_multi_users BIT NOT NULL DEFAULT 0
            );

            INSERT INTO config (allow_multi_users) 
            SELECT 0 
            WHERE NOT EXISTS (SELECT 1 FROM config);
        END
        """)

        # USERS
        cur.execute("""
        IF NOT EXISTS (SELECT * FROM sys.objects WHERE name='users' AND type='U')
        BEGIN
            CREATE TABLE users (
                id INT IDENTITY(1,1) PRIMARY KEY,
                username VARCHAR(120) NOT NULL UNIQUE,
                senha_hash VARCHAR(200),
                tentativas INT NOT NULL DEFAULT 0,
                bloqueado BIT NOT NULL DEFAULT 0,
                first_access BIT NOT NULL DEFAULT 1 -- Campo para forçar troca de senha no 1º acesso
            );
        END
        """)

        # HISTÓRICO ENVIOS
        cur.execute("""
        IF NOT EXISTS (SELECT * FROM sys.objects WHERE name='historico_envios' AND type='U')
        BEGIN
            CREATE TABLE historico_envios (
                id BIGINT IDENTITY(1,1) PRIMARY KEY,
                usuario VARCHAR(120) NOT NULL,
                destino VARCHAR(200) NOT NULL,
                mensagem NVARCHAR(MAX) NOT NULL,
                data_envio DATETIME NOT NULL DEFAULT GETDATE(),
                status VARCHAR(50) NOT NULL
            );
        END
        """)

        # LOGS
        cur.execute("""
        IF NOT EXISTS (SELECT * FROM sys.objects WHERE name='logs' AND type='U')
        BEGIN
            CREATE TABLE logs (
                id BIGINT IDENTITY(1,1) PRIMARY KEY,
                acao VARCHAR(200) NOT NULL,
                usuario VARCHAR(120),
                detalhes NVARCHAR(MAX),
                data_log DATETIME NOT NULL DEFAULT GETDATE()
            );
        END
        """)

        # QUERIES SALVAS
        cur.execute("""
        IF NOT EXISTS (SELECT * FROM sys.objects WHERE name='queries_salvas' AND type='U')
        BEGIN
            CREATE TABLE queries_salvas (
                id INT IDENTITY(1,1) PRIMARY KEY,
                nome VARCHAR(120) NOT NULL UNIQUE,
                sql_text NVARCHAR(MAX) NOT NULL
            );
        END
        """)

        # ÍNDICES
        cur.execute("""
        IF NOT EXISTS(SELECT * FROM sys.indexes WHERE name='idx_envios_data' AND object_id = OBJECT_ID('historico_envios'))
            CREATE INDEX idx_envios_data ON historico_envios(data_envio);
        """)

        cur.execute("""
        IF NOT EXISTS(SELECT * FROM sys.indexes WHERE name='idx_logs_data' AND object_id = OBJECT_ID('logs'))
            CREATE INDEX idx_logs_data ON logs(data_log);
        """)

        conn.commit()

    finally:
        conn.close()


# ============================================================
# Inicialização completa
# ============================================================
def inicializar_banco():
    criar_banco()
    criar_tabelas()

    