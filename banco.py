"""Persistência do encurtador público."""
import sqlite3
from pathlib import Path
CAMINHO_BANCO = Path(__file__).with_name("encurtador.db")
class BancoErro(Exception): pass
def conectar():
    conexao = sqlite3.connect(CAMINHO_BANCO); conexao.row_factory = sqlite3.Row; return conexao
def inicializar_banco():
    with conectar() as conexao: conexao.executescript("""CREATE TABLE IF NOT EXISTS links(id INTEGER PRIMARY KEY AUTOINCREMENT,codigo TEXT UNIQUE NOT NULL,destino TEXT NOT NULL,tags TEXT NOT NULL DEFAULT '',expira_em TEXT,limite_cliques INTEGER,senha_hash TEXT,ativo INTEGER NOT NULL DEFAULT 1,criado_em TEXT NOT NULL);CREATE TABLE IF NOT EXISTS cliques(id INTEGER PRIMARY KEY AUTOINCREMENT,link_id INTEGER NOT NULL REFERENCES links(id) ON DELETE CASCADE,criado_em TEXT NOT NULL,ip_hash TEXT NOT NULL,referencia TEXT NOT NULL,navegador TEXT NOT NULL,sistema TEXT NOT NULL,dispositivo TEXT NOT NULL,pais TEXT NOT NULL,e_robo INTEGER NOT NULL DEFAULT 0);CREATE INDEX IF NOT EXISTS idx_cliques_link ON cliques(link_id);""")
def codigo_disponivel(codigo):
    with conectar() as conexao: return conexao.execute("SELECT 1 FROM links WHERE codigo=?",(codigo,)).fetchone() is None
def criar_link(dados):
    try:
        with conectar() as conexao: conexao.execute("INSERT INTO links(codigo,destino,tags,expira_em,limite_cliques,senha_hash,criado_em) VALUES(?,?,?,?,?,?,datetime('now'))",(dados['codigo'],dados['destino'],dados['tags'],dados['expira_em'],dados['limite_cliques'],dados['senha_hash']))
    except sqlite3.IntegrityError: raise BancoErro("Esse código já está em uso.")
def listar_links(busca=""):
    with conectar() as conexao: return conexao.execute("SELECT l.*,COUNT(c.id) AS total_cliques FROM links l LEFT JOIN cliques c ON c.link_id=l.id WHERE l.codigo LIKE ? OR l.destino LIKE ? OR l.tags LIKE ? GROUP BY l.id ORDER BY l.id DESC",(f"%{busca}%",f"%{busca}%",f"%{busca}%")).fetchall()
def buscar_link(link_id):
    with conectar() as conexao: return conexao.execute("SELECT l.*,COUNT(c.id) AS total_cliques FROM links l LEFT JOIN cliques c ON c.link_id=l.id WHERE l.id=? GROUP BY l.id",(link_id,)).fetchone()
def buscar_link_por_codigo(codigo):
    with conectar() as conexao: return conexao.execute("SELECT l.*,COUNT(c.id) AS total_cliques FROM links l LEFT JOIN cliques c ON c.link_id=l.id WHERE l.codigo=? GROUP BY l.id",(codigo,)).fetchone()
def editar_link(link_id,dados):
    with conectar() as conexao: conexao.execute("UPDATE links SET destino=?,tags=?,expira_em=?,limite_cliques=?,senha_hash=? WHERE id=?",(dados['destino'],dados['tags'],dados['expira_em'],dados['limite_cliques'],dados['senha_hash'],link_id))
def alternar_link(link_id):
    with conectar() as conexao: conexao.execute("UPDATE links SET ativo=1-ativo WHERE id=?",(link_id,))
def excluir_link(link_id):
    with conectar() as conexao: conexao.execute("DELETE FROM links WHERE id=?",(link_id,))
def registrar_clique(link_id,dados):
    with conectar() as conexao: conexao.execute("INSERT INTO cliques(link_id,criado_em,ip_hash,referencia,navegador,sistema,dispositivo,pais,e_robo) VALUES(?,datetime('now'),?,?,?,?,?,?)",(link_id,dados['ip_hash'],dados['referencia'],dados['navegador'],dados['sistema'],dados['dispositivo'],dados['pais'],int(dados['e_robo'])))
def resumo(periodo):
    with conectar() as conexao:
        total=conexao.execute("SELECT COUNT(*) total,COUNT(DISTINCT CASE WHEN e_robo=0 THEN ip_hash END) unicos FROM cliques WHERE criado_em>=datetime('now',?)",(f'-{periodo} days',)).fetchone(); dias=conexao.execute("SELECT date(criado_em) dia,COUNT(*) total FROM cliques WHERE e_robo=0 AND criado_em>=datetime('now',?) GROUP BY date(criado_em) ORDER BY dia",(f'-{periodo} days',)).fetchall(); dispositivos=conexao.execute("SELECT dispositivo nome,COUNT(*) total FROM cliques WHERE e_robo=0 GROUP BY dispositivo ORDER BY total DESC",()).fetchall(); navegadores=conexao.execute("SELECT navegador nome,COUNT(*) total FROM cliques WHERE e_robo=0 GROUP BY navegador ORDER BY total DESC",()).fetchall(); sistemas=conexao.execute("SELECT sistema nome,COUNT(*) total FROM cliques WHERE e_robo=0 GROUP BY sistema ORDER BY total DESC",()).fetchall(); referencias=conexao.execute("SELECT referencia nome,COUNT(*) total FROM cliques WHERE e_robo=0 GROUP BY referencia ORDER BY total DESC LIMIT 10",()).fetchall(); links=conexao.execute("SELECT l.codigo,l.destino,COUNT(c.id) total FROM links l LEFT JOIN cliques c ON c.link_id=l.id GROUP BY l.id ORDER BY total DESC LIMIT 10",()).fetchall()
    return {'total':total['total'],'unicos':total['unicos'],'por_dia':[dict(x) for x in dias],'dispositivos':[dict(x) for x in dispositivos],'navegadores':[dict(x) for x in navegadores],'sistemas':[dict(x) for x in sistemas],'referencias':[dict(x) for x in referencias],'links':[dict(x) for x in links]}
def resumo_link(link_id):
    with conectar() as conexao:
        total=conexao.execute("SELECT COUNT(*) total,COUNT(DISTINCT CASE WHEN e_robo=0 THEN ip_hash END) unicos FROM cliques WHERE link_id=?",(link_id,)).fetchone(); dias=conexao.execute("SELECT date(criado_em) dia,COUNT(*) total FROM cliques WHERE link_id=? AND e_robo=0 GROUP BY date(criado_em) ORDER BY dia",(link_id,)).fetchall(); dispositivos=conexao.execute("SELECT dispositivo nome,COUNT(*) total FROM cliques WHERE link_id=? AND e_robo=0 GROUP BY dispositivo",(link_id,)).fetchall(); navegadores=conexao.execute("SELECT navegador nome,COUNT(*) total FROM cliques WHERE link_id=? AND e_robo=0 GROUP BY navegador",(link_id,)).fetchall(); sistemas=conexao.execute("SELECT sistema nome,COUNT(*) total FROM cliques WHERE link_id=? AND e_robo=0 GROUP BY sistema",(link_id,)).fetchall()
    return {'total':total['total'],'unicos':total['unicos'],'por_dia':[dict(x) for x in dias],'dispositivos':[dict(x) for x in dispositivos],'navegadores':[dict(x) for x in navegadores],'sistemas':[dict(x) for x in sistemas]}
def todos_os_cliques():
    with conectar() as conexao: return conexao.execute("SELECT c.*,l.codigo FROM cliques c JOIN links l ON l.id=c.link_id ORDER BY c.criado_em DESC").fetchall()
