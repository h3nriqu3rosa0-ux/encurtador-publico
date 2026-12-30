"""Encurtador público simples, pronto para publicar no GitHub."""

import csv
import hashlib
import io
import os
import re
import secrets
from datetime import datetime, timezone
from urllib.parse import urlparse

from flask import Flask, flash, jsonify, make_response, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import banco

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("CHAVE_SECRETA", "troque-esta-chave")
app.config["IP_SALT"] = os.environ.get("SALT_IP", "troque-este-salt")
banco.inicializar_banco()


def agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def token_csrf():
    return "publico-csrf"


app.jinja_env.globals["token_csrf"] = token_csrf


@app.template_filter("data_br")
def data_br(valor):
    try:
        return datetime.fromisoformat(valor.replace("Z", "+00:00")).astimezone().strftime("%d/%m/%Y %H:%M")
    except (ValueError, AttributeError):
        return valor or ""


def validar_csrf(form):
    if form.get("csrf_token") != token_csrf():
        raise ValueError("Formulário inválido. Recarregue a página.")


def url_valida(url):
    partes = urlparse((url or "").strip())
    return partes.scheme in {"http", "https"} and bool(partes.netloc)


def gerar_codigo():
    while True:
        codigo = secrets.token_urlsafe(5).replace("-", "").replace("_", "")[:7]
        if banco.codigo_disponivel(codigo):
            return codigo


def dados_do_formulario(form):
    destino = form.get("destino", "").strip()
    if not url_valida(destino):
        raise ValueError("Use uma URL que comece com http:// ou https://.")
    codigo = form.get("codigo", "").strip().lower() or gerar_codigo()
    if not re.fullmatch(r"[a-z0-9_-]{3,32}", codigo):
        raise ValueError("O código deve ter de 3 a 32 caracteres.")
    limite = form.get("limite_cliques", "").strip()
    if limite:
        try:
            limite = int(limite)
            if limite < 1: raise ValueError
        except ValueError:
            raise ValueError("O limite de cliques deve ser positivo.")
    else:
        limite = None
    expiracao = form.get("expira_em", "").strip() or None
    senha = form.get("senha", "")
    return {"destino": destino, "codigo": codigo, "tags": form.get("tags", "").strip(), "expira_em": expiracao, "limite_cliques": limite, "senha_hash": generate_password_hash(senha) if senha else None}


def caracteristicas_visitante():
    agente = request.headers.get("User-Agent", "").lower()
    ip = request.remote_addr or "desconhecido"
    bot = any(palavra in agente for palavra in ("bot", "crawler", "spider", "headless"))
    navegador = next((nome for nome, termo in (("Edge", "edg/"), ("Chrome", "chrome/"), ("Firefox", "firefox/"), ("Safari", "safari/")) if termo in agente), "Outro")
    sistema = next((nome for nome, termo in (("Windows", "windows"), ("Android", "android"), ("iOS", "iphone"), ("macOS", "mac os"), ("Linux", "linux")) if termo in agente), "Outro")
    dispositivo = "Celular" if any(item in agente for item in ("mobile", "android", "iphone")) else "Computador"
    ip_hash = hashlib.sha256((app.config["IP_SALT"] + ip).encode()).hexdigest()
    return {"ip_hash": ip_hash, "referencia": request.referrer or "Direto", "navegador": navegador, "sistema": sistema, "dispositivo": dispositivo, "pais": "Desconhecido", "e_robo": bot}


@app.route("/")
def dashboard():
    periodo = request.args.get("periodo", "30")
    periodo = periodo if periodo in {"7", "30", "90"} else "30"
    return render_template("dashboard.html", resumo=banco.resumo(int(periodo)), periodo=periodo)


@app.get("/links")
def links():
    return render_template("links.html", links=banco.listar_links(request.args.get("busca", "").strip()))


@app.route("/links/novo", methods=["GET", "POST"])
def novo_link():
    if request.method == "POST":
        try:
            validar_csrf(request.form)
            dados = dados_do_formulario(request.form)
            banco.criar_link(dados)
            flash("Link criado.", "sucesso")
            return redirect(url_for("links"))
        except (ValueError, banco.BancoErro) as erro:
            flash(str(erro), "erro")
    return render_template("form_link.html", link=None, titulo="Novo link")


@app.route("/links/<int:link_id>/editar", methods=["GET", "POST"])
def editar_link(link_id):
    link = banco.buscar_link(link_id)
    if not link: return render_template("erro.html", titulo="Link não encontrado", mensagem="Este link não existe."), 404
    if request.method == "POST":
        try:
            validar_csrf(request.form)
            dados = dados_do_formulario(request.form); banco.editar_link(link_id, dados); flash("Link atualizado.", "sucesso"); return redirect(url_for("links"))
        except (ValueError, banco.BancoErro) as erro: flash(str(erro), "erro")
    return render_template("form_link.html", link=link, titulo="Editar link")


@app.post("/links/<int:link_id>/alternar")
def alternar_link(link_id):
    validar_csrf(request.form); banco.alternar_link(link_id); return redirect(url_for("links"))


@app.post("/links/<int:link_id>/excluir")
def excluir_link(link_id):
    validar_csrf(request.form); banco.excluir_link(link_id); flash("Link excluído.", "sucesso"); return redirect(url_for("links"))


@app.get("/links/<int:link_id>/qr")
def qr_link(link_id):
    link = banco.buscar_link(link_id)
    if not link: return "", 404
    try:
        import qrcode
        imagem = qrcode.make(request.host_url.rstrip("/") + "/l/" + link["codigo"]); saida = io.BytesIO(); imagem.save(saida, format="PNG"); resposta = make_response(saida.getvalue()); resposta.headers["Content-Type"] = "image/png"; resposta.headers["Content-Disposition"] = f"attachment; filename={link['codigo']}.png"; return resposta
    except ImportError: return "Instale qrcode[pil].", 501


@app.get("/links/<int:link_id>/analytics")
def analytics_link(link_id):
    link = banco.buscar_link(link_id)
    if not link: return render_template("erro.html", titulo="Link não encontrado", mensagem="Este link não existe."), 404
    return render_template("analytics.html", link=link, resumo=banco.resumo_link(link_id))


@app.get("/exportar.csv")
def exportar_csv():
    saida = io.StringIO(); escritor = csv.writer(saida); escritor.writerow(["Data", "Código", "Referência", "Navegador", "Sistema", "Dispositivo", "País", "Robô"])
    for linha in banco.todos_os_cliques(): escritor.writerow([linha["criado_em"], linha["codigo"], linha["referencia"], linha["navegador"], linha["sistema"], linha["dispositivo"], linha["pais"], "sim" if linha["e_robo"] else "não"])
    resposta = make_response("\ufeff" + saida.getvalue()); resposta.headers["Content-Type"] = "text/csv; charset=utf-8"; resposta.headers["Content-Disposition"] = "attachment; filename=cliques.csv"; return resposta


@app.route("/l/<codigo>", methods=["GET", "POST"])
def redirecionar(codigo):
    link = banco.buscar_link_por_codigo(codigo)
    if not link: return render_template("erro.html", titulo="Link não encontrado", mensagem="O endereço não existe."), 404
    if not link["ativo"]: return render_template("erro.html", titulo="Link desativado", mensagem="Este link foi desativado."), 410
    if link["expira_em"] and link["expira_em"] < datetime.now().date().isoformat(): return render_template("erro.html", titulo="Link expirado", mensagem="A validade terminou."), 410
    if link["limite_cliques"] and link["total_cliques"] >= link["limite_cliques"]: return render_template("erro.html", titulo="Limite atingido", mensagem="O limite de cliques foi alcançado."), 410
    if link["senha_hash"]:
        if request.method == "POST" and check_password_hash(link["senha_hash"], request.form.get("senha", "")):
            banco.registrar_clique(link["id"], caracteristicas_visitante()); return redirect(link["destino"])
        if request.method == "POST": flash("Senha incorreta.", "erro")
        return render_template("senha_link.html", link=link)
    banco.registrar_clique(link["id"], caracteristicas_visitante()); return redirect(link["destino"])


@app.get("/api/links")
def api_links():
    return jsonify([dict(item) for item in banco.listar_links("")])


if __name__ == "__main__": app.run(debug=True)
