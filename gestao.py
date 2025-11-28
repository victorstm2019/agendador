# from flask import Blueprint, request, jsonify
# from configuracao import abrir_conexao

# bp_gestao = Blueprint("gestao", __name__)

# # =========================================================
# # HISTÓRICO DE ENVIOS
# # =========================================================
# @bp_gestao.route("/historico", methods=["POST"])
# def historico():
#     dados = request.json

#     data_ini = dados.get("data_ini")
#     data_fim = dados.get("data_fim")
#     cod_cliente = dados.get("cod_cliente", "")
#     nome_cliente = dados.get("nome_cliente", "")
#     cpf_cliente = dados.get("cpf_cliente", "")
#     status = dados.get("status", "")

#     conn = abrir_conexao()
#     cur = conn.cursor()

#     sql = """
#         SELECT id, data_envio, cliente, cpf, mensagem, status
#         FROM historico_envios
#         WHERE 1 = 1
#     """

#     params = {}

#     # FILTROS
#     if data_ini:
#         sql += " AND data_envio >= :data_ini"
#         params["data_ini"] = data_ini

#     if data_fim:
#         sql += " AND data_envio <= :data_fim"
#         params["data_fim"] = data_fim + " 23:59:59"

#     if cod_cliente:
#         sql += " AND cod_cliente LIKE :cod_cliente"
#         params["cod_cliente"] = f"%{cod_cliente}%"

#     if nome_cliente:
#         sql += " AND cliente LIKE :cliente"
#         params["cliente"] = f"%{nome_cliente}%"

#     if cpf_cliente:
#         sql += " AND cpf LIKE :cpf"
#         params["cpf"] = f"%{cpf_cliente}%"

#     if status:
#         sql += " AND status = :status"
#         params["status"] = status

#     sql += " ORDER BY data_envio DESC"

#     cur.execute(sql, params)
#     rows = cur.fetchall()

#     colnames = [d[0] for d in cur.description]
#     data = [dict(zip(colnames, r)) for r in rows]

#     cur.close()
#     conn.close()

#     return jsonify({"success": True, "data": data})


# # =========================================================
# # LISTA NEGATIVA - LISTAR
# # =========================================================
# @bp_gestao.route("/lista_negativa", methods=["GET"])
# def lista_negativa():
#     conn = abrir_conexao()
#     cur = conn.cursor()

#     cur.execute("""
#         SELECT id, cod_cliente, parcela
#         FROM lista_negativa
#         ORDER BY id DESC
#     """)

#     rows = cur.fetchall()
#     colnames = [d[0] for d in cur.description]
#     data = [dict(zip(colnames, r)) for r in rows]

#     cur.close()
#     conn.close()

#     return jsonify({"success": True, "data": data})


# # =========================================================
# # LISTA NEGATIVA - ADICIONAR
# # =========================================================
# @bp_gestao.route("/lista_negativa/adicionar", methods=["POST"])
# def adicionar_negativa():
#     dados = request.json

#     cod = dados.get("cod_cliente")
#     parcela = dados.get("parcela")

#     if not cod:
#         return jsonify({"success": False, "message": "Código do cliente obrigatório!"})

#     conn = abrir_conexao()
#     cur = conn.cursor()

#     cur.execute("""
#         INSERT INTO lista_negativa (cod_cliente, parcela)
#         VALUES (:cod_cliente, :parcela)
#     """, {
#         "cod_cliente": cod,
#         "parcela": parcela
#     })

#     conn.commit()
#     cur.close()
#     conn.close()

#     return jsonify({"success": True, "message": "Adicionado à lista negativa."})


# # =========================================================
# # LISTA NEGATIVA - REMOVER
# # =========================================================
# @bp_gestao.route("/lista_negativa/remover", methods=["POST"])
# def remover_negativa():
#     dados = request.json
#     _id = dados.get("id")

#     conn = abrir_conexao()
#     cur = conn.cursor()

#     cur.execute("DELETE FROM lista_negativa WHERE id = :id", {"id": _id})

#     conn.commit()
#     cur.close()
#     conn.close()

#     return jsonify({"success": True, "message": "Removido da lista negativa."})


# # =========================================================
# # CRIAR TABELAS SE NÃO EXISTEM
# # =========================================================
# def criar_tabelas_gestao():
#     conn = abrir_conexao()
#     cur = conn.cursor()

#     # Tabela histórico
#     cur.execute("""
#         IF NOT EXISTS (
#             SELECT * FROM sysobjects WHERE name='historico_envios' AND xtype='U'
#         )
#         CREATE TABLE historico_envios (
#             id INT IDENTITY(1,1) PRIMARY KEY,
#             data_envio DATETIME NOT NULL,
#             cod_cliente VARCHAR(50),
#             cliente VARCHAR(200),
#             cpf VARCHAR(20),
#             mensagem VARCHAR(MAX),
#             status VARCHAR(20)
#         )
#     """)

#     # Tabela lista negativa
#     cur.execute("""
#         IF NOT EXISTS (
#             SELECT * FROM sysobjects WHERE name='lista_negativa' AND xtype='U'
#         )
#         CREATE TABLE lista_negativa (
#             id INT IDENTITY(1,1) PRIMARY KEY,
#             cod_cliente VARCHAR(50) NOT NULL,
#             parcela VARCHAR(20) NULL
#         )
#     """)

#     conn.commit()
#     cur.close()
#     conn.close()



from flask import Blueprint, request, jsonify
# CORREÇÃO: Importar de db_manager
from db_manager import abrir_conexao

bp_gestao = Blueprint("gestao", __name__)

# =========================================================
# HISTÓRICO DE ENVIOS
# =========================================================
@bp_gestao.route("/historico", methods=["POST"])
def historico():
    dados = request.json or {}

    data_ini = dados.get("data_ini")
    data_fim = dados.get("data_fim")
    cod_cliente = dados.get("cod_cliente", "")
    nome_cliente = dados.get("nome_cliente", "")
    cpf_cliente = dados.get("cpf_cliente", "")
    status = dados.get("status", "")

    conn = abrir_conexao()
    cur = conn.cursor()

    sql = """
        SELECT id, data_envio, cliente, cpf, mensagem, status, cod_cliente, destino
        FROM historico_envios
        WHERE 1 = 1
    """

    params = []

    if data_ini:
        sql += " AND data_envio >= ?"
        params.append(data_ini)

    if data_fim:
        sql += " AND data_envio <= ?"
        params.append(data_fim + " 23:59:59")

    if cod_cliente:
        sql += " AND cod_cliente LIKE ?"
        params.append(f"%{cod_cliente}%")

    if nome_cliente:
        sql += " AND cliente LIKE ?"
        params.append(f"%{nome_cliente}%")

    if cpf_cliente:
        sql += " AND cpf LIKE ?"
        params.append(f"%{cpf_cliente}%")

    if status:
        sql += " AND status = ?"
        params.append(status)

    sql += " ORDER BY data_envio DESC"

    cur.execute(sql, params)
    rows = cur.fetchall()

    colnames = [d[0] for d in cur.description]
    data = [dict(zip(colnames, r)) for r in rows]

    cur.close()
    conn.close()

    return jsonify({"success": True, "data": data})

# =========================================================
# LISTA NEGATIVA - LISTAR
# =========================================================
@bp_gestao.route("/lista_negativa", methods=["GET"])
def lista_negativa():
    conn = abrir_conexao()
    cur = conn.cursor()

    cur.execute("""
        SELECT id, cod_cliente, parcela
        FROM lista_negativa
        ORDER BY id DESC
    """)

    rows = cur.fetchall()
    colnames = [d[0] for d in cur.description]
    data = [dict(zip(colnames, r)) for r in rows]

    cur.close()
    conn.close()

    return jsonify({"success": True, "data": data})

# =========================================================
# LISTA NEGATIVA - ADICIONAR
# =========================================================
@bp_gestao.route("/lista_negativa/adicionar", methods=["POST"])
def adicionar_negativa():
    dados = request.json or {}
    cod = dados.get("cod_cliente")
    parcela = dados.get("parcela")

    if not cod:
        return jsonify({"success": False, "message": "Código do cliente obrigatório!"})

    conn = abrir_conexao()
    cur = conn.cursor()

    # O pyodbc usa '?' para placeholders, não ':nome'
    cur.execute("""
        INSERT INTO lista_negativa (cod_cliente, parcela)
        VALUES (?, ?)
    """, (cod, parcela))

    conn.commit()
    cur.close()
    conn.close()

    return jsonify({"success": True, "message": "Adicionado à lista negativa."})

# =========================================================
# LISTA NEGATIVA - REMOVER
# =========================================================
@bp_gestao.route("/lista_negativa/remover", methods=["POST"])
def remover_negativa():
    dados = request.json or {}
    _id = dados.get("id")

    conn = abrir_conexao()
    cur = conn.cursor()

    cur.execute("DELETE FROM lista_negativa WHERE id = ?", (_id,))

    conn.commit()
    cur.close()
    conn.close()

    return jsonify({"success": True, "message": "Removido da lista negativa."})