import unicodedata
import hmac
import json
import re
import os
import mimetypes
import secrets
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from functools import wraps
from pathlib import Path

import pymysql
from pymysql.cursors import DictCursor
from flask import Flask, render_template, request, redirect, url_for, session, flash, g, jsonify
from markupsafe import Markup
from werkzeug.security import check_password_hash, generate_password_hash

from usuarios_seed import USUARIOS_INICIAIS
from calendario import motivo_bloqueio, proximo_dia_util, ULTIMO_DIA_CALENDARIO
from seguranca import (DOMINIO, REGRAS_SENHA, ESPECIAIS, SENHA_PADRAO_SERVIDOR, senha_aluno, erros_senha, mensagem_erros,
                       normalizar_email, normalizar_telefone, mascarar_email, mascarar_telefone,
                       gerar_codigo, enviar_codigo)

BASE = Path(__file__).parent
VERSAO = "v2.7.0"
LIMITE_CRITICO = 0.5  

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", 3306)),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "charset": "utf8mb4",
    "cursorclass": DictCursor,
    "autocommit": True,
}
DB_NAME = os.getenv("DB_NAME", "atlas_if")

if os.getenv("DB_SSL") == "1":
    DB_CONFIG["ssl"] = {"ca": "/etc/ssl/certs/ca-certificates.crt"}

CURSOS = ["Técnico em Informática para Internet", "Técnico em Administração", "Técnico em Agropecuária",
          "Técnico em Mineração"]
SIGLAS_CURSO = {"Técnico em Informática para Internet": "INFO", "Técnico em Administração": "ADM",
                "Técnico em Agropecuária": "AGRO", "Técnico em Mineração": "MIN"}
TURMAS = ["1º ano", "2º ano", "3º ano"]
USUARIO_TESTE = "teste@ifpi.edu.br"
MATRICULA_TESTE = "2025120IIPI9999"
NASCIMENTO_TESTE = date(2009, 1, 1)

CATEGORIAS = ["Antisséptico", "Curativo", "Descartável", "Equipamento", "EPI", "Medicamento"]

MATERIAIS_INICIAIS = [
    ("Álcool 70%", "Antisséptico", "frascos 500ml", "Cirúrgica Piauí", 2, 10, "2025-06"),
    ("Luva Procedimento M", "EPI", "pares", "MedSupply", 5, 20, "2026-03"),
    ("Dipirona 500mg", "Medicamento", "caixas 20cp", "Farmácia Central", 3, 15, "2025-02"),
    ("Seringa 5ml", "Descartável", "un.", "MedSupply", 8, 30, "2027-01"),
    ("Gaze Estéril 7,5×7,5", "Curativo", "embalagens", "Cirúrgica Piauí", 24, 50, "2026-08"),
    ("Esparadrapo 4,5m", "Curativo", "rolos", "Cirúrgica Piauí", 6, 10, "2026-12"),
    ("Termômetro Digital", "Equipamento", "un.", "TechMed", 2, 3, None),
    ("Paracetamol 750mg", "Medicamento", "caixas 20cp", "Farmácia Central", 18, 15, "2025-09"),
    ("Soro Fisiológico 0,9%", "Medicamento", "frascos 250ml", "Farmácia Central", 12, 10, "2025-11"),
    ("Luva Procedimento G", "EPI", "pares", "MedSupply", 40, 20, "2026-03"),
    ("Atadura 10cm", "Curativo", "rolos", "Cirúrgica Piauí", 15, 20, "2027-06"),
    ("Oxímetro de pulso", "Equipamento", "un.", "TechMed", 1, 2, None),
]

try:
    TZ = ZoneInfo("America/Sao_Paulo")      
except Exception:                           
    TZ = timezone(timedelta(hours=-3))


def ip_da_rede():
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return None


def agora():
    return datetime.now(TZ).replace(tzinfo=None)


EXPEDIENTE = ((time(8, 0), time(12, 0)), (time(14, 0), time(18, 0)))
TEXTO_EXPEDIENTE = "das 8h às 12h e das 14h às 18h"


def no_expediente(h):
    return any(ini <= h < fim for ini, fim in EXPEDIENTE)


DURACAO_PADRAO = timedelta(minutes=30)


def horario_final(inicio, fim=None, informado=False):
    if informado and fim and inicio < fim <= inicio + timedelta(hours=4):
        return fim
    return inicio + DURACAO_PADRAO


def proximo_horario_expediente(dt):
    for ini, fim in EXPEDIENTE:
        if dt.time() < ini:
            return datetime.combine(dt.date(), ini)
        if ini <= dt.time() < fim:
            return dt
    return None


def escapar_like(t):
    return t.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if not unicodedata.combining(c))


def termos_busca(q):
    return [p for p in (q or "").split() if p][:5]


def where_palavras(colunas, q):
    partes, args = [], []
    for p in termos_busca(q):
        t = escapar_like(p)
        partes.append("(" + " OR ".join(f"{c} LIKE %s OR {c} LIKE %s" for c in colunas) + ")")
        for _ in colunas:
            args += [f"{t}%", f"% {t}%"]
    return (" AND ".join(partes) or "1=1"), args


def casa_palavras(texto, q):
    palavras = sem_acento(texto).replace("-", " ").split()
    return all(any(w.startswith(sem_acento(p)) for w in palavras) for p in termos_busca(q))


def confirmou_exclusao():
    return request.form.get("confirmacao", "").strip().lower() == "excluir"

def chave_secreta():
    if os.getenv("SECRET_KEY"):
        return os.getenv("SECRET_KEY")
    arquivo = BASE / ".chave_secreta"
    if arquivo.exists() and arquivo.read_text(encoding="utf-8").strip():
        return arquivo.read_text(encoding="utf-8").strip()
    chave = secrets.token_hex(32)
    arquivo.write_text(chave, encoding="utf-8")
    return chave


mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/javascript", ".js")

app = Flask(__name__)
app.secret_key = chave_secreta()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
)


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def csrf_input():
    return Markup('<input type="hidden" name="csrf_token" value="%s">') % csrf_token()


@app.before_request
def conferir_csrf():
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return None
    enviado = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
    esperado = session.get("_csrf") or ""
    if esperado and hmac.compare_digest(enviado, esperado):
        return None
    flash("O formulário expirou ou não veio do ATLAS IF. Confira os dados e envie de novo.", "erro")
    volta = request.referrer if (request.referrer or "").startswith(request.host_url) else url_for("login")
    return redirect(volta)


@app.after_request
def cabecalhos_seguranca(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    return resp

DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def get_db():
    if "db" not in g:
        g.db = pymysql.connect(database=DB_NAME, **DB_CONFIG)
    return g.db


@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db:
        db.close()


def init_db():
    con = pymysql.connect(**DB_CONFIG)
    with con.cursor() as cur:
        sql = (BASE / "schema.sql").read_text(encoding="utf-8")
        for comando in sql.split(";"):
            linhas = [l for l in comando.splitlines() if not l.strip().startswith("--")]
            comando = "\n".join(linhas).strip()
            if comando:
                cur.execute(comando)


        cur.execute("SHOW COLUMNS FROM usuarios LIKE 'cargo'")
        if not cur.fetchone():
            cur.execute("ALTER TABLE usuarios ADD COLUMN cargo VARCHAR(80) NULL AFTER perfil")
        cur.execute("ALTER TABLE usuarios MODIFY usuario VARCHAR(120) NOT NULL")
        cur.execute("UPDATE IGNORE usuarios SET usuario = LOWER(TRIM(usuario)) WHERE usuario <> LOWER(TRIM(usuario))")


        cur.execute("DELETE FROM usuarios WHERE usuario = 'admin'")
        for usuario, nome, cargo, senha_hash in USUARIOS_INICIAIS:
            cur.execute(
                """INSERT INTO usuarios (usuario, nome, cargo, senha_hash, perfil)
                   VALUES (%s,%s,%s,%s,'profissional')
                   ON DUPLICATE KEY UPDATE nome=VALUES(nome), cargo=VALUES(cargo)""",
                (usuario, nome, cargo, senha_hash),
            )


        extras = {
            "codigo": "VARCHAR(20) NULL", "aluno_id": "INT UNSIGNED NULL", "profissional_id": "INT UNSIGNED NULL",
            "matricula": "VARCHAR(30) NULL", "tipo": "VARCHAR(20) NOT NULL DEFAULT 'Atendimento'",
            "em_aula": "TINYINT(1) NOT NULL DEFAULT 0", "historico": "TEXT NULL", "alergias": "VARCHAR(255) NULL",
            "medicamentos_uso": "VARCHAR(255) NULL", "doencas": "VARCHAR(255) NULL", "encaminhado_por": "VARCHAR(120) NULL",
            "pressao": "VARCHAR(20) NULL", "fc": "VARCHAR(20) NULL", "fr": "VARCHAR(20) NULL",
            "temperatura": "VARCHAR(20) NULL", "saturacao": "VARCHAR(20) NULL", "peso": "VARCHAR(20) NULL",
            "glicemia": "VARCHAR(20) NULL", "procedimentos": "VARCHAR(600) NULL", "medicamentos_adm": "TEXT NULL",
            "enc_externo": "TINYINT(1) NOT NULL DEFAULT 0", "agendar_retorno": "TINYINT(1) NOT NULL DEFAULT 0",
            "orientacoes": "TEXT NULL", "observacoes": "TEXT NULL",
            "altura": "VARCHAR(20) NULL", "imc": "VARCHAR(60) NULL",
            "registro_tardio": "TINYINT(1) NOT NULL DEFAULT 0", "registrado_em": "DATETIME NULL",
            "motivo_tardio": "VARCHAR(120) NULL",
        }
        for col, ddl in extras.items():
            cur.execute("SHOW COLUMNS FROM atendimentos LIKE %s", (col,))
            if not cur.fetchone():
                cur.execute(f"ALTER TABLE atendimentos ADD COLUMN {col} {ddl}")

        for col, ddl in {"data_nascimento": "DATE NULL", "curso": "VARCHAR(120) NULL", "campus": "VARCHAR(60) NULL",
                         "sexo": "CHAR(1) NULL"}.items():
            cur.execute("SHOW COLUMNS FROM alunos LIKE %s", (col,))
            if not cur.fetchone():
                cur.execute(f"ALTER TABLE alunos ADD COLUMN {col} {ddl}")

        cur.execute("SELECT COUNT(*) n FROM alunos")
        if cur.fetchone()["n"] == 0:
            cur.executemany(
                "INSERT INTO alunos (nome, matricula, turma, data_nascimento) VALUES (%s,%s,%s,%s)",
                [("Danúbia Coelho de Sousa", "2025120IIPI0009", "2º ano", date(2009, 4, 19)),
                 ("Geovane Moura Gomes", "2025120IIPI0012", "2º ano", date(2010, 1, 28)),
                 ("Maria Aparecida Coelho de Sousa", "2025120IIPI0032", "2º ano", date(2009, 10, 21)),
                 ("Sthefany Kailane Lima de Sousa", "2025120IIPI0036", "2º ano", date(2010, 3, 20))],
            )

        cur.execute("SELECT COUNT(*) n FROM procedimentos_odonto")
        if cur.fetchone()["n"] == 0:
            cur.execute("SELECT id, nome FROM alunos WHERE matricula = '2025120IIPI0009'")
            al = cur.fetchone()
            if al:
                cur.executemany(
                    "INSERT INTO procedimentos_odonto (aluno_id, aluno_nome, dente, procedimento, faces, situacao, data, observacoes) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                    [(al["id"], al["nome"], 11, "Restauração", "Vestibular", "Concluído", date(2025, 4, 18), "Restauração em resina composta, sem intercorrências."),
                     (al["id"], al["nome"], 26, "Selante", "Oclusal/Incisal", "Concluído", date(2025, 6, 2), "Selante aplicado, sem intercorrências."),
                     (al["id"], al["nome"], 36, "Avaliação", "Oclusal/Incisal", "Planejado", date(2025, 6, 2), "Acompanhar evolução.")],
                )

        cur.execute("SELECT COUNT(*) n FROM atendimentos")
        if cur.fetchone()["n"] == 0:
            hoje = agora().date()
            dt = lambda d, h, m: datetime.combine(d, time(h, m))
            cur.executemany(
                "INSERT INTO atendimentos (aluno_nome, queixa, turma, status, data_hora) VALUES (%s,%s,%s,%s,%s)",
                [
                    ("Geovane Moura Gomes", "Cefaleia intensa", "2º ano", "Concluído", dt(hoje, 14, 32)),
                    ("Danúbia Coelho de Sousa", "Dor abdominal leve", "2º ano", "Retorno", dt(hoje, 15, 15)),
                    ("Sthefany Kailane Lima de Sousa", "Corte na mão direita", "2º ano", "Concluído", dt(hoje, 11, 48)),
                    ("Maria Aparecida Coelho de Sousa", "Alergia cutânea", "2º ano", "Encaminhado", dt(hoje, 10, 22)),
                    ("Geovane Moura Gomes", "Dor de garganta", "2º ano", "Concluído", dt(hoje - timedelta(days=1), 9, 40)),
                ],
            )
            cur.executemany(
                "INSERT INTO retornos (aluno_nome, motivo, data_hora, urgente) VALUES (%s,%s,%s,%s)",
                [
                    ("Danúbia Coelho de Sousa", "Dor abdominal – verificar evolução", dt(hoje, 16, 0), 1),
                    ("Maria Aparecida Coelho de Sousa", "Resultado encaminhamento alergia", dt(hoje + timedelta(days=1), 8, 30), 0),
                ],
            )
            cur.executemany(
                "INSERT INTO estoque (item, quantidade, ideal, unidade) VALUES (%s,%s,%s,%s)",
                [("Álcool 70%", 2, 10, "frascos"), ("Luva M", 5, 20, "pares"),
                 ("Dipirona 500mg", 3, 15, "caixas"), ("Seringa 5ml", 8, 30, "un.")],
            )

        for nome_al, velha, nova in [("Geovane Moura Gomes", "2025120IIPI0003", "2025120IIPI0012"),
                                     ("Sthefany Kailane Lima de Sousa", "2025120IIPI0014", "2025120IIPI0036"),
                                     ("Maria Aparecida Coelho de Sousa", "2025120IIPI0021", "2025120IIPI0032")]:
            cur.execute("UPDATE alunos SET matricula=%s WHERE nome=%s AND matricula=%s", (nova, nome_al, velha))
        cur.execute("UPDATE alunos SET curso='Técnico em Informática para Internet' WHERE curso IS NULL AND matricula LIKE '2025120IIPI%'")
        cur.execute("UPDATE alunos SET campus='Paulistana' WHERE campus IS NULL AND matricula LIKE '2025120IIPI%'")
        cur.execute("UPDATE atendimentos a JOIN alunos al ON al.id = a.aluno_id SET a.matricula = al.matricula")

        cur.execute("UPDATE atendimentos SET tipo = CASE status WHEN 'Retorno' THEN 'Retorno' "
                    "WHEN 'Encaminhado' THEN 'Encaminhamento' ELSE 'Atendimento' END")
        cur.execute("UPDATE atendimentos SET codigo = CONCAT('ATD-', YEAR(data_hora), '-', 1000+id) WHERE codigo IS NULL")
        cur.execute("UPDATE atendimentos a JOIN alunos al ON al.nome = a.aluno_nome "
                    "SET a.aluno_id = al.id, a.matricula = al.matricula WHERE a.aluno_id IS NULL")
        cur.execute("UPDATE atendimentos a JOIN usuarios u ON u.usuario = 'mariana.moura@ifpi.edu.br' "
                    "SET a.profissional_id = u.id WHERE a.profissional_id IS NULL")


        for col, ddl in {"categoria": "VARCHAR(40) NULL", "fornecedor": "VARCHAR(80) NULL", "validade": "DATE NULL"}.items():
            cur.execute("SHOW COLUMNS FROM estoque LIKE %s", (col,))
            if not cur.fetchone():
                cur.execute(f"ALTER TABLE estoque ADD COLUMN {col} {ddl}")
        cur.execute("SELECT COUNT(*) n FROM estoque WHERE categoria IS NOT NULL")
        if cur.fetchone()["n"] == 0:   
            cur.execute("UPDATE estoque SET item='Luva Procedimento M' WHERE item='Luva M'")
            for item, cat, unid, forn, qtd, minimo, val in MATERIAIS_INICIAIS:
                val = f"{val}-01" if val else None
                cur.execute("SELECT id FROM estoque WHERE item=%s", (item,))
                row = cur.fetchone()
                if row:
                    cur.execute("UPDATE estoque SET categoria=%s, unidade=%s, fornecedor=%s, validade=%s WHERE id=%s",
                                (cat, unid, forn, val, row["id"]))
                else:
                    cur.execute("INSERT INTO estoque (item, categoria, unidade, fornecedor, quantidade, ideal, validade) "
                                "VALUES (%s,%s,%s,%s,%s,%s,%s)", (item, cat, unid, forn, qtd, minimo, val))

   
        for col, ddl in {"usuario_id": "INT UNSIGNED NULL"}.items():
            cur.execute("SHOW COLUMNS FROM alunos LIKE %s", (col,))
            if not cur.fetchone():
                cur.execute(f"ALTER TABLE alunos ADD COLUMN {col} {ddl}")
        for col, ddl in {"aluno_id": "INT UNSIGNED NULL", "tipo": "VARCHAR(20) NULL", "data_preferencial": "DATE NULL",
                         "horario": "VARCHAR(5) NULL", "em_aula": "TINYINT(1) NOT NULL DEFAULT 0",
                         "justificativa": "VARCHAR(300) NULL"}.items():
            cur.execute("SHOW COLUMNS FROM solicitacoes LIKE %s", (col,))
            if not cur.fetchone():
                cur.execute(f"ALTER TABLE solicitacoes ADD COLUMN {col} {ddl}")
        cur.execute("ALTER TABLE solicitacoes MODIFY motivo VARCHAR(300) NOT NULL")
        cur.execute("SELECT id, nome, matricula, data_nascimento FROM alunos WHERE usuario_id IS NULL")
        for al in cur.fetchall():
            criar_login_aluno(cur, al["id"], al["matricula"], al["nome"], al["data_nascimento"])

  
        for col, ddl in {"campus": "VARCHAR(60) NULL", "siape": "VARCHAR(20) NULL"}.items():
            cur.execute("SHOW COLUMNS FROM usuarios LIKE %s", (col,))
            if not cur.fetchone():
                cur.execute(f"ALTER TABLE usuarios ADD COLUMN {col} {ddl}")
        cur.execute("SHOW COLUMNS FROM usuarios LIKE 'nivel'")
        if not cur.fetchone():
            cur.execute("ALTER TABLE usuarios ADD COLUMN nivel VARCHAR(20) NOT NULL DEFAULT 'Operador' AFTER cargo")
            cur.execute("UPDATE usuarios SET nivel='Supervisor' WHERE usuario='mariana.moura@ifpi.edu.br'")
        cur.execute("UPDATE usuarios SET campus='Paulistana' WHERE campus IS NULL AND perfil <> 'aluno'")


        for col, ddl in {"usuario_teste": "TINYINT(1) NOT NULL DEFAULT 0",
                         "trocar_senha": "TINYINT(1) NOT NULL DEFAULT 1", "email_recuperacao": "VARCHAR(120) NULL",
                         "telefone_recuperacao": "VARCHAR(20) NULL", "senha_alterada_em": "DATETIME NULL"}.items():
            cur.execute("SHOW COLUMNS FROM usuarios LIKE %s", (col,))
            if not cur.fetchone():
                cur.execute(f"ALTER TABLE usuarios ADD COLUMN {col} {ddl}")


        cur.execute("SHOW COLUMNS FROM atendimentos LIKE 'finalizado_em'")
        if not cur.fetchone():
            cur.execute("ALTER TABLE atendimentos ADD COLUMN finalizado_em DATETIME NULL")


        cur.execute("CREATE TABLE IF NOT EXISTS fotos_perfil (usuario_id INT UNSIGNED NOT NULL PRIMARY KEY, "
                    "imagem MEDIUMBLOB NOT NULL, atualizado_em DATETIME NOT NULL) "
                    "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci")
        cur.execute("CREATE TABLE IF NOT EXISTS migracoes (nome VARCHAR(60) PRIMARY KEY, feita_em DATETIME NOT NULL)")
        cur.execute("SELECT 1 FROM migracoes WHERE nome = 'senhas_padrao_2026'")
        if not cur.fetchone():
            cur.execute("SELECT u.id, u.perfil, al.matricula, al.data_nascimento FROM usuarios u "
                        "LEFT JOIN alunos al ON al.usuario_id = u.id WHERE u.trocar_senha = 1")
            for u in cur.fetchall():
                senha = (senha_aluno(u["data_nascimento"], u["matricula"]) if u["perfil"] == "aluno" and u["matricula"]
                         else SENHA_PADRAO_SERVIDOR)
                cur.execute("UPDATE usuarios SET senha_hash=%s WHERE id=%s", (generate_password_hash(senha), u["id"]))
            cur.execute("INSERT INTO migracoes VALUES ('senhas_padrao_2026', %s)", (agora(),))


        cur.execute("SELECT 1 FROM migracoes WHERE nome = 'alunos_nov_2026'")
        if not cur.fetchone():

            for nome, nasc in [("Sthefany Kailane Lima de Sousa", date(2010, 3, 20)),
                               ("Danúbia Coelho de Sousa", date(2009, 4, 19)),
                               ("Maria Aparecida Coelho de Sousa", date(2009, 10, 21)),
                               ("Geovane Moura Gomes", date(2010, 1, 28))]:
                cur.execute("SELECT id, matricula, usuario_id FROM alunos WHERE nome = %s", (nome,))
                for al in cur.fetchall():
                    cur.execute("UPDATE alunos SET data_nascimento = %s WHERE id = %s", (nasc, al["id"]))
                    if al["usuario_id"]:
                        cur.execute("UPDATE usuarios SET senha_hash=%s, trocar_senha=1 WHERE id=%s",
                                    (generate_password_hash(nasc.strftime("%d%m%Y")), al["usuario_id"]))
                    else:
                        criar_login_aluno(cur, al["id"], al["matricula"], nome, nasc)

            cur.execute("SELECT id, nome, usuario_id FROM alunos WHERE nome LIKE %s", ("Ana Caroliny%",))
            for al in cur.fetchall():
                for tabela in ("atendimentos", "retornos", "solicitacoes"):
                    cur.execute(f"DELETE FROM {tabela} WHERE aluno_nome = %s", (al["nome"],))
                cur.execute("DELETE FROM procedimentos_odonto WHERE aluno_id = %s", (al["id"],))
                cur.execute("DELETE FROM alunos WHERE id = %s", (al["id"],))
                if al["usuario_id"]:
                    cur.execute("DELETE FROM codigos_recuperacao WHERE usuario_id = %s", (al["usuario_id"],))
                    cur.execute("DELETE FROM usuarios WHERE id = %s AND perfil = 'aluno'", (al["usuario_id"],))
            cur.execute("INSERT INTO migracoes VALUES ('alunos_nov_2026', %s)", (agora(),))


        cur.execute("SELECT 1 FROM migracoes WHERE nome = 'limpa_fora_expediente_2026'")
        if not cur.fetchone():
            faixas = " OR ".join(f"(TIME(data_hora) >= '{ini:%H:%M}' AND TIME(data_hora) < '{fim:%H:%M}')"
                                 for ini, fim in EXPEDIENTE)
            faixas_txt = " OR ".join(f"(horario >= '{ini:%H:%M}' AND horario < '{fim:%H:%M}')"
                                     for ini, fim in EXPEDIENTE)
            cur.execute(f"DELETE FROM procedimentos_odonto WHERE atendimento_id IN "
                        f"(SELECT id FROM atendimentos WHERE NOT ({faixas}))")
            n_atend = cur.execute(f"DELETE FROM atendimentos WHERE NOT ({faixas})")
            n_ret = cur.execute(f"DELETE FROM retornos WHERE NOT ({faixas})")
            n_sol = cur.execute(f"DELETE FROM solicitacoes WHERE horario IS NOT NULL AND horario <> '' "
                                f"AND NOT ({faixas_txt})")
            cur.execute("INSERT INTO migracoes VALUES ('limpa_fora_expediente_2026', %s)", (agora(),))
            print(f"[ATLAS IF] Registros fora do expediente removidos: {n_atend} atendimento(s), "
                  f"{n_ret} retorno(s) e {n_sol} agendamento(s).")


        cur.execute("SELECT 1 FROM migracoes WHERE nome = 'turmas_cursos_2026'")
        if not cur.fetchone():
            for n in (1, 2, 3):
                for tabela in ("alunos", "atendimentos"):
                    cur.execute(f"UPDATE {tabela} SET turma = %s WHERE turma LIKE %s OR turma LIKE %s OR turma LIKE %s",
                                (f"{n}º ano", f"{n}°%", f"{n}º%", f"{n} ano%"))
            cur.execute("UPDATE alunos SET curso = 'Técnico em Informática para Internet' WHERE curso LIKE '%nform%'")
            cur.execute("INSERT INTO migracoes VALUES ('turmas_cursos_2026', %s)", (agora(),))


        for col, ddl in {"aluno_id": "INT UNSIGNED NULL", "profissional_id": "INT UNSIGNED NULL",
                         "atendimento_id": "INT UNSIGNED NULL", "criado_em": "DATETIME NULL"}.items():
            cur.execute("SHOW COLUMNS FROM retornos LIKE %s", (col,))
            if not cur.fetchone():
                cur.execute(f"ALTER TABLE retornos ADD COLUMN {col} {ddl}")
        cur.execute("UPDATE retornos r JOIN alunos al ON al.nome = r.aluno_nome SET r.aluno_id = al.id WHERE r.aluno_id IS NULL")
        cur.execute("UPDATE retornos r JOIN atendimentos a ON a.aluno_nome = r.aluno_nome AND a.tipo = 'Retorno' "
                    "AND r.motivo = LEFT(CONCAT('Retorno – ', a.queixa), 160) "
                    "SET r.atendimento_id = a.id, r.profissional_id = COALESCE(r.profissional_id, a.profissional_id) "
                    "WHERE r.atendimento_id IS NULL")
        for col, ddl in {"respondido_em": "DATETIME NULL", "revertida": "TINYINT(1) NOT NULL DEFAULT 0"}.items():
            cur.execute("SHOW COLUMNS FROM solicitacoes LIKE %s", (col,))
            if not cur.fetchone():
                cur.execute(f"ALTER TABLE solicitacoes ADD COLUMN {col} {ddl}")


        cur.execute("SELECT 1 FROM migracoes WHERE nome = 'usuarios_teste_2026'")
        if not cur.fetchone():
            cur.execute("INSERT INTO usuarios (usuario, nome, cargo, campus, nivel, senha_hash, perfil, usuario_teste) "
                        "VALUES (%s,'Usuário Teste','Enfermeira','Paulistana','Supervisor',%s,'profissional',1) "
                        "ON DUPLICATE KEY UPDATE usuario_teste = 1",
                        (USUARIO_TESTE, generate_password_hash(SENHA_PADRAO_SERVIDOR)))
            cur.execute("SELECT id FROM alunos WHERE matricula = %s", (MATRICULA_TESTE,))
            al = cur.fetchone()
            if not al:
                cur.execute("INSERT INTO alunos (nome, matricula, turma, curso, campus, data_nascimento, sexo) "
                            "VALUES ('Aluno Teste', %s, '2º ano', 'Técnico em Informática para Internet', 'Paulistana', %s, 'M')",
                            (MATRICULA_TESTE, NASCIMENTO_TESTE))
                al = {"id": cur.lastrowid}
            criar_login_aluno(cur, al["id"], MATRICULA_TESTE, "Aluno Teste", NASCIMENTO_TESTE)
            cur.execute("UPDATE usuarios SET usuario_teste = 1 WHERE usuario = %s", (MATRICULA_TESTE.lower(),))
            cur.execute("INSERT INTO migracoes VALUES ('usuarios_teste_2026', %s)", (agora(),))


        cur.execute("SELECT 1 FROM migracoes WHERE nome = 'duracao_30min_2026'")
        if not cur.fetchone():
            cur.execute("UPDATE atendimentos SET finalizado_em = data_hora + INTERVAL 30 MINUTE, "
                        "registrado_em = COALESCE(registrado_em, finalizado_em, data_hora) WHERE registro_tardio = 0")
            cur.execute("INSERT INTO migracoes VALUES ('duracao_30min_2026', %s)", (agora(),))
    con.close()


def registrar_acesso(usuario, sucesso):
    with get_db().cursor() as cur:
        cur.execute(
            "INSERT INTO log_acessos (usuario, sucesso, ip) VALUES (%s,%s,%s)",
            (usuario, int(sucesso), request.remote_addr),
        )


def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*a, **kw)
    return wrapper


def profissional_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("perfil") == "aluno":
            return redirect(url_for("aluno_painel"))
        return f(*a, **kw)
    return wrapper


def aluno_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("perfil") != "aluno":
            return redirect(url_for("painel"))
        return f(*a, **kw)
    return wrapper


def supervisor_required(f):
    @wraps(f)
    @profissional_required
    def wrapper(*a, **kw):
        if session.get("nivel") != "Supervisor":
            flash("Apenas supervisores podem gerenciar usuários.", "erro")
            return redirect(url_for("painel"))
        return f(*a, **kw)
    return wrapper


def criar_login_aluno(cur, aluno_id, matricula, nome, nascimento=None):
    usuario = matricula.lower()
    cur.execute("SELECT id FROM usuarios WHERE usuario = %s", (usuario,))
    row = cur.fetchone()
    senha = None
    if row:
        uid = row["id"]
    else:
        senha = senha_aluno(nascimento, matricula)
        cur.execute("INSERT INTO usuarios (usuario, nome, cargo, senha_hash, perfil) VALUES (%s,%s,'Aluno',%s,'aluno')",
                    (usuario, nome, generate_password_hash(senha)))
        uid = cur.lastrowid
        print(f"[ATLAS IF] Login criado para {nome}: usuário {usuario} · senha inicial {senha}", flush=True)
    cur.execute("UPDATE alunos SET usuario_id = %s WHERE id = %s", (uid, aluno_id))
    return senha


@app.template_filter("iniciais")
def iniciais(nome):
    p = nome.split()
    return (p[0][0] + (p[1][0] if len(p) > 1 else "")).upper()


@app.template_filter("primeiro_nome")
def primeiro_nome(nome):
    return nome.split()[0] if nome else ""


@app.template_filter("horario")
def horario_fmt(h):
    try:
        hh, mm = str(h).split(":")[:2]
        return f"{int(hh)}h{mm}"
    except ValueError:
        return str(h or "")


@app.template_filter("hora")
def hora(d):
    return d.strftime("%H:%M")


@app.template_filter("quando")
def quando(d):
    delta = (d.date() - date.today()).days
    prefixo = {0: "Hoje", 1: "Amanhã"}.get(delta, d.strftime("%d/%m"))
    return f"{prefixo} {d:%H:%M}"


@app.context_processor
def globais():
    d = agora()
    return {"data_curta": f"{d.day:02d} de {MESES[d.month - 1][:3]}. de {d.year}",
            "csrf_token": csrf_token, "csrf_input": csrf_input, "texto_expediente": TEXTO_EXPEDIENTE,
            "siglas_curso": SIGLAS_CURSO, "versao": VERSAO}


def _mapa_fotos():
    if "mapa_fotos" not in g:
        por_usuario, por_aluno = {}, {}
        if "user_id" in session:
            try:
                with get_db().cursor() as cur:
                    cur.execute("SELECT f.usuario_id, f.atualizado_em, al.id AS aluno_id FROM fotos_perfil f "
                                "LEFT JOIN alunos al ON al.usuario_id = f.usuario_id")
                    for r in cur.fetchall():
                        v = int(r["atualizado_em"].timestamp()) if r["atualizado_em"] else 0
                        por_usuario[r["usuario_id"]] = v
                        if r["aluno_id"]:
                            por_aluno[r["aluno_id"]] = (r["usuario_id"], v)
            except Exception:
                pass
        g.mapa_fotos = (por_usuario, por_aluno)
    return g.mapa_fotos


def foto_usuario(uid):
    try:
        return _mapa_fotos()[0].get(int(uid))
    except (TypeError, ValueError):
        return None


def foto_aluno(aluno_id):
    try:
        return _mapa_fotos()[1].get(int(aluno_id))
    except (TypeError, ValueError):
        return None


app.jinja_env.globals.update(foto_usuario=foto_usuario, foto_aluno=foto_aluno)


@app.template_filter("dataBR")
def data_br(d):
    return d.strftime("%d/%m/%Y")


@app.template_filter("datahora")
def datahora(d):
    return d.strftime("%d/%m/%Y %H:%M")