# Encurtador Público

Encurtador de URLs sem cadastro ou login, feito com Flask, SQLite, HTML, CSS e JavaScript puro.

## Rodar no VS Code

```bash
cd encurtador-publico
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

Acesse `http://127.0.0.1:5000`.

O projeto aceita apenas URLs HTTP/HTTPS, registra analytics, separa robôs, guarda somente hash do IP, permite expiração, limite de cliques, senha, tags, UTM, QR Code e exportação CSV. O banco local é ignorado pelo Git.

## Publicar no GitHub

```bash
git init
git add .
git commit -m "Cria encurtador público"
git branch -M main
git remote add origin https://github.com/SEU_USUARIO/encurtador-publico.git
git push -u origin main
```
