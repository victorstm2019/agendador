# queryedados.py
from typing import Dict, Tuple, List, Any
import json
import pyodbc
from datetime import datetime, date, time # Importado time para cobrir tipos de hora puros
from decimal import Decimal 
from uuid import UUID 



# -----------------------
# UTIL: Função de serialização para JSON (Trata datas, decimais e outros)
# -----------------------
def _json_serial(obj):
    """JSON serializer for objects not serializable by default json code"""
    
    if obj is None:
        return None
        
    if isinstance(obj, (datetime, date, time, UUID)):
        # Trata datas, horas e UUIDs
        return obj.isoformat()
    
    if isinstance(obj, Decimal):
        # Trata Decimais/Valores monetários: converte para string
        return str(obj)
    
    if isinstance(obj, (bytes, bytearray)):
        # Trata dados binários: tenta decodificar para UTF-8
        try:
            return obj.decode('utf-8')
        except:
            return str(obj) # Fallback para string se decodificação falhar

    # Se o tipo chegar aqui, ele é desconhecido. 
    raise TypeError(f"Type {type(obj)} not serializable")

# -----------------------
# UTIL: converter fetchall -> lista de dicts (APLICA SERIALIZAÇÃO ROBUSTA)
# -----------------------
def _rows_to_dicts(cursor, rows):
    cols = [c[0] for c in cursor.description] if cursor.description else []
    
    # 1. Converte lista de tuplas em lista de dicts
    result = [dict(zip(cols, row)) for row in rows]
    
    final_result = []
    for row_dict in result:
        new_row = {}
        for k, v in row_dict.items():
            # 1. Tenta serialização nativa (str, int, float, bool, None)
            try:
                json.dumps(v)
                new_row[k] = v
            except TypeError:
                # 2. Se falhar, tenta serializador estendido (_json_serial)
                try:
                    new_row[k] = _json_serial(v)
                except TypeError:
                    # 🛑 FALLBACK FINAL: Converte para string se TUDO falhar
                    new_row[k] = str(v)
                    # print(f"Alerta: Tipo {type(v)} não tratado encontrado na coluna {k}. Conversão forçada para string.")

        final_result.append(new_row)
        
    return cols, final_result # Retorna colunas separadamente e as linhas

# -----------------------
# Listar queries salvas
# retorna dict {nome: sql}
# -----------------------
def listar_queries() -> Dict[str, str]:
    try:
        conn_str = configuracao.get_connection_string(configuracao.carregar_local_config())
        conn = pyodbc.connect(conn_str)
        try:
            conn.setdecoding(pyodbc.SQL_WCHAR, encoding='latin-1')
            conn.setdecoding(pyodbc.SQL_CHAR, encoding='latin-1')
            conn.setencoding(encoding='utf-8')
        except Exception:
            pass
        cur = conn.cursor()
        cur.execute("SELECT nome, sql_text FROM queries_salvas ORDER BY nome")
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return {r[0]: r[1] for r in rows} if rows else {}
    except Exception:
        # se tabela não existir ou erro, retorna vazio (chamar db_manager.inicializar_banco() no startup)
        return {}

# -----------------------
# Salvar / Atualizar query
# -----------------------
def salvar_query(nome: str, sql_texto: str) -> bool:
    conn_str = configuracao.get_connection_string(configuracao.carregar_local_config())
    conn = pyodbc.connect(conn_str)
    try:
        conn.setdecoding(pyodbc.SQL_WCHAR, encoding='latin-1')
        conn.setdecoding(pyodbc.SQL_CHAR, encoding='latin-1')
        conn.setencoding(encoding='utf-8')
    except Exception:
        pass
    try:
        cur = conn.cursor()
        # usar MERGE-like behavior: tentar UPDATE, se 0 rows então INSERT
        cur.execute("SELECT id FROM queries_salvas WHERE nome = ?", (nome,))
        row = cur.fetchone()
        if row:
            cur.execute("UPDATE queries_salvas SET sql_text = ? WHERE nome = ?", (sql_texto, nome))
        else:
            cur.execute("INSERT INTO queries_salvas (nome, sql_text) VALUES (?, ?)", (nome, sql_texto))
        conn.commit()
        cur.close()
        return True
    finally:
        conn.close()

# -----------------------
# Deletar query
# -----------------------
def deletar_query(nome: str) -> bool:
    conn_str = configuracao.get_connection_string(configuracao.carregar_local_config())
    conn = pyodbc.connect(conn_str)
    try:
        conn.setdecoding(pyodbc.SQL_WCHAR, encoding='latin-1')
        conn.setdecoding(pyodbc.SQL_CHAR, encoding='latin-1')
        conn.setencoding(encoding='utf-8')
    except Exception:
        pass
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM queries_salvas WHERE nome = ?", (nome,))
        affected = cur.rowcount
        conn.commit()
        cur.close()
        return affected > 0
    finally:
        conn.close()

# -----------------------
# Executar SQL raw (usado pela rota /api/query/execute)
# Retorna (columns, rows_as_list_of_dicts)
# -----------------------
import configuracao
def executar_query_sql(sql: str, params: list = None, timeout: int = 15):
    conn_str = configuracao.get_connection_string(configuracao.carregar_local_config())
    conn = pyodbc.connect(conn_str)
    try:
        conn.setdecoding(pyodbc.SQL_WCHAR, encoding='latin-1')
        conn.setdecoding(pyodbc.SQL_CHAR, encoding='latin-1')
        conn.setencoding(encoding='utf-8')
    except Exception:
        pass
    try:
        cur = conn.cursor()
        
        # Configurar timeout do comando
        try:
            # Tenta configurar o timeout do pyodbc (pode não funcionar em todos os drivers/DBs)
            cur.timeout = timeout
        except:
             pass
             
        # Executar a query
        if params:
            cur.execute(sql, params)
        else:
            cur.execute(sql)
            
        # 1. Tenta buscar resultados (se for SELECT)
        try:
            rows = cur.fetchall()
            
            # Aplica a serialização robusta
            cols, rows_as_dicts = _rows_to_dicts(cur, rows)
            
            return cols, rows_as_dicts
        
        except pyodbc.ProgrammingError as pe:
            # 2. Caso não haja resultados (INSERT, UPDATE, DELETE, CREATE)
            if 'No results were returned by the query' in str(pe):
                # Para comandos DML/DDL, retorna contagem de linhas afetadas ou sucesso
                return ["Status"], [{"Status": f"Comando executado com sucesso. Linhas afetadas: {cur.rowcount}"}]
            
            # Se a execução do comando em si deu erro (ex: sintaxe)
            raise pe # Re-lança se for outro erro de programação

    finally:
        if 'conn' in locals():
            conn.close()