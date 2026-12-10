from nucleo import *  


@app.route("/painel")
@profissional_required
def painel():
    def um(cur, sql, args=()):
        cur.execute(sql, args)
        return cur.fetchone()["n"]

    with get_db().cursor() as cur:
        hoje_n = um(cur, "SELECT COUNT(*) n FROM atendimentos WHERE DATE(data_hora)=CURDATE()")
        ontem_n = um(cur, "SELECT COUNT(*) n FROM atendimentos WHERE DATE(data_hora)=CURDATE()-INTERVAL 1 DAY")
        stats = {
            "hoje": hoje_n,
            "diff": hoje_n - ontem_n,
            "retornos": um(cur, "SELECT COUNT(*) n FROM retornos WHERE status='pendente'"),
            "urgentes": um(cur, "SELECT COUNT(*) n FROM retornos WHERE status='pendente' AND urgente=1"),
            "encaminhamentos": um(cur, "SELECT COUNT(*) n FROM atendimentos WHERE status='Encaminhado' "
                                       "AND YEAR(data_hora)=YEAR(CURDATE()) AND MONTH(data_hora)=MONTH(CURDATE())"),
            "em_falta": um(cur, "SELECT COUNT(*) n FROM estoque WHERE ideal > 0 AND quantidade < ideal*%s", (LIMITE_CRITICO,)),
        }
        cur.execute("SELECT * FROM solicitacoes WHERE status='pendente' AND profissional_id=%s ORDER BY criado_em DESC",
                    (session["user_id"],))
        solicitacoes = cur.fetchall()
        cur.execute("SELECT * FROM solicitacoes WHERE status='recusada' AND profissional_id=%s "
                    "AND (data_preferencial IS NULL OR data_preferencial >= CURDATE()) "
                    "ORDER BY data_preferencial, horario LIMIT 10", (session["user_id"],))
        recusadas = cur.fetchall()
        cur.execute("SELECT * FROM atendimentos ORDER BY data_hora DESC LIMIT 5")
        recentes = cur.fetchall()
        cur.execute("SELECT * FROM retornos WHERE status='pendente' ORDER BY data_hora LIMIT 5")
        retornos = cur.fetchall()
        cur.execute("SELECT *, quantidade/ideal AS pct FROM estoque WHERE ideal > 0 AND quantidade < ideal*%s ORDER BY pct LIMIT 5",
                    (LIMITE_CRITICO,))
        estoque = cur.fetchall()

    hoje = date.today()
    return render_template(
        "painel.html", stats=stats, solicitacoes=solicitacoes, recusadas=recusadas, recentes=recentes,
        motivos_recusa=MOTIVOS_RECUSA,
        retornos=retornos, estoque=estoque,
        data_longa=f"{DIAS[hoje.weekday()]}, {hoje.day} de {MESES[hoje.month - 1]} de {hoje.year}",
        data_curta=f"{hoje.day:02d} de {MESES[hoje.month - 1][:3]}. de {hoje.year}",
    )


JANELAS = {"Manhã": (*EXPEDIENTE[0], "8h00 às 12h00"), "Tarde": (*EXPEDIENTE[1], "14h00 às 18h00")}
DIA_TODO = ("Manhã", "Tarde")
PORTAL = {
    "Enfermagem": {"descricao": "Mariana pela manhã e Stéfany à tarde", "compartilhado": True,
                   "nota": "A enfermagem aceita vários alunos no mesmo horário, conforme a necessidade.",
                   "profissionais": [("mariana.moura@ifpi.edu.br", ("Manhã",)), ("stefany.moreira@ifpi.edu.br", ("Tarde",))]},
    "Odontológico": {"descricao": "Dentista ou técnico em saúde bucal, manhã e tarde", "compartilhado": False,
                     "nota": "O atendimento odontológico é individual: cada horário atende um aluno.",
                     "profissionais": [("debora.castro@ifpi.edu.br", DIA_TODO), ("leonardo.rocha@ifpi.edu.br", DIA_TODO)]},
}
MOTIVOS_RECUSA = ["Horário indisponível", "Profissional em PGD (trabalho remoto) neste dia",
                  "Profissional em férias, licença ou capacitação", "Agenda cheia neste horário",
                  "Procure o setor presencialmente"]
STATUS_SOLIC = {"pendente": ("Aguardando confirmação", "amarelo"), "aceita": ("Confirmado", "verde"),
                "recusada": ("Recusado", "vermelho")}


def horarios(turnos):
    saida = []
    for turno in turnos:
        ini, fim, _ = JANELAS[turno]
        t = datetime.combine(date.today(), ini)
        while t.time() < fim:
            saida.append({"v": t.strftime("%H:%M"), "l": f"{t.hour}h{t.minute:02d}"})
            t += timedelta(minutes=30)
    return saida


def descricao_turnos(turnos):
    if tuple(turnos) == DIA_TODO:
        return "Dia todo", "8h00 às 12h00 e 14h00 às 18h00"
    return " e ".join(turnos), " e ".join(JANELAS[t][2] for t in turnos)


def montar_grupos(cur):
    emails = [e for g in PORTAL.values() for e, _ in g["profissionais"]]
    cur.execute("SELECT id, usuario, nome, cargo FROM usuarios WHERE ativo = 1 AND usuario IN (%s)"
                % ",".join(["%s"] * len(emails)), emails)
    por_email = {r["usuario"]: r for r in cur.fetchall()}
    grupos = {}
    for tipo, g in PORTAL.items():
        lista = []
        for e, turnos in g["profissionais"]:
            if e in por_email:
                rot, janela = descricao_turnos(turnos)
                lista.append({"id": por_email[e]["id"], "nome": por_email[e]["nome"], "cargo": por_email[e]["cargo"],
                              "turno": rot, "janela": janela, "slots": horarios(turnos)})
        grupos[tipo] = {**g, "lista": lista}
    return grupos


def achar_profissional(grupos, prof_id):
    for tipo, g in grupos.items():
        for p in g["lista"]:
            if str(p["id"]) == str(prof_id):
                return tipo, g, p
    return None, None, None


def horarios_do_dia(cur, g, prof, dia):
    ocupados = set()
    if not g["compartilhado"]:
        cur.execute("SELECT horario FROM solicitacoes WHERE profissional_id = %s AND data_preferencial = %s "
                    "AND status <> 'recusada'", (prof["id"], dia))
        ocupados = {r["horario"] for r in cur.fetchall()}
    agora_ = agora()
    saida = []
    for s in prof["slots"]:
        passou = dia == agora_.date() and s["v"] <= agora_.strftime("%H:%M")
        saida.append({**s, "livre": not passou and s["v"] not in ocupados,
                      "motivo": "já passou" if passou else ("ocupado" if s["v"] in ocupados else "")})
    return saida


@app.route("/aluno")
@aluno_required
def aluno_painel():
    with get_db().cursor() as cur:
        solicitacoes = minhas_solicitacoes(cur, 5)
        proximos, _ = meus_retornos(cur)
    novidades = [s for s in solicitacoes if s["respondido_em"] and s["respondido_em"] >= agora() - timedelta(days=3)]
    return render_template("aluno_painel.html", solicitacoes=solicitacoes, status_solic=STATUS_SOLIC,
                           retornos=proximos, novidades=novidades)


def minhas_solicitacoes(cur, limite=20):
    cur.execute("SELECT s.*, u.nome AS prof_nome FROM solicitacoes s LEFT JOIN usuarios u ON u.id = s.profissional_id "
                "WHERE s.aluno_id = %s ORDER BY COALESCE(s.respondido_em, s.criado_em) DESC, s.id DESC LIMIT %s",
                (session["aluno_id"], limite))
    lista = cur.fetchall()
    hoje = agora()
    for s in lista:
        s["passou"] = bool(s["data_preferencial"] and (s["data_preferencial"] < hoje.date() or (
            s["data_preferencial"] == hoje.date() and (s["horario"] or "") < hoje.strftime("%H:%M"))))
        s["atualizada"] = bool(s["respondido_em"] and s["respondido_em"] >= hoje - timedelta(days=3))
    return lista


def meus_retornos(cur):
    cur.execute("SELECT r.*, u.nome AS prof_nome, u.cargo AS prof_cargo, a.codigo AS atend_codigo, a.queixa AS atend_queixa, "
                "a.data_hora AS atend_data FROM retornos r LEFT JOIN usuarios u ON u.id = r.profissional_id "
                "LEFT JOIN atendimentos a ON a.id = r.atendimento_id WHERE r.aluno_id = %s ORDER BY r.data_hora",
                (session["aluno_id"],))
    hoje = agora().date()
    proximos, anteriores = [], []
    for r in cur.fetchall():
        dia = r["data_hora"].date()
        r["quando_txt"] = {0: "Hoje", 1: "Amanhã"}.get((dia - hoje).days, DIAS[dia.weekday()].capitalize())
        r["data_txt"] = f"{dia:%d/%m/%Y} às {r['data_hora'].hour}h{r['data_hora']:%M}"
        r["motivo_txt"] = r["motivo"].removeprefix("Retorno – ")
        (proximos if r["status"] == "pendente" and dia >= hoje else anteriores).append(r)
    anteriores.reverse()
    return proximos, anteriores


@app.route("/aluno/api/horarios")
@aluno_required
def api_horarios():
    try:
        dia = datetime.strptime(request.args.get("data", ""), "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"bloqueado": "Data inválida.", "slots": []})
    if dia < agora().date():
        return jsonify({"bloqueado": "Escolha uma data a partir de hoje.", "slots": []})
    motivo = motivo_bloqueio(dia)
    if motivo:
        prox = proximo_dia_util(dia)
        return jsonify({"bloqueado": motivo, "proximo": prox.isoformat() if prox else None,
                        "proximo_br": prox.strftime("%d/%m/%Y") if prox else None, "slots": []})
    with get_db().cursor() as cur:
        _, g, prof = achar_profissional(montar_grupos(cur), request.args.get("profissional_id"))
        if not prof:
            return jsonify({"bloqueado": "Escolha o profissional.", "slots": []})
        slots = horarios_do_dia(cur, g, prof, dia)
    if not any(s["livre"] for s in slots):
        return jsonify({"bloqueado": "Não há mais horários livres nesse dia com esse profissional.", "slots": slots})
    return jsonify({"bloqueado": None, "slots": slots})


@app.route("/aluno/marcar", methods=["GET", "POST"])
@aluno_required
def aluno_marcar():
    with get_db().cursor() as cur:
        grupos = montar_grupos(cur)

        if request.method == "POST":
            f = request.form
            tipo, g, prof = achar_profissional(grupos, f.get("profissional_id"))
            if tipo != f.get("tipo"):
                prof = None
            motivo, horario = f.get("motivo", "").strip(), f.get("horario", "")
            try:
                dia = datetime.strptime(f.get("data", ""), "%Y-%m-%d").date()
            except ValueError:
                dia = None
            erro = None
            if not prof:
                erro = "Escolha o tipo de atendimento e o profissional."
            elif not dia or dia < agora().date():
                erro = "Escolha uma data a partir de hoje."
            elif motivo_bloqueio(dia):
                erro = f"{dia:%d/%m/%Y}: {motivo_bloqueio(dia)}. Escolha um dia útil do calendário acadêmico."
            elif not motivo:
                erro = "Descreva o motivo do atendimento."
            else:
                slot = next((x for x in horarios_do_dia(cur, g, prof, dia) if x["v"] == horario), None)
                if not slot:
                    erro = "Escolha um horário disponível."
                elif not slot["livre"]:
                    erro = ("Esse horário já passou. Escolha outro horário." if slot["motivo"] == "já passou" else
                            "Esse horário já foi solicitado por outro aluno. Escolha outro horário.")
            if erro:
                flash(erro, "erro")
                return redirect(url_for("aluno_marcar"))
            cur.execute("INSERT INTO solicitacoes (aluno_id, aluno_nome, motivo, profissional_id, tipo, data_preferencial, "
                        "horario, em_aula) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                        (session["aluno_id"], session["nome"], motivo[:300], prof["id"], tipo, dia, horario,
                         int(bool(f.get("em_aula")))))
            return redirect(url_for("aluno_marcar", enviada=cur.lastrowid))

        enviada = None
        if request.args.get("enviada", "").isdigit():
            cur.execute("SELECT s.*, u.nome AS prof_nome FROM solicitacoes s LEFT JOIN usuarios u ON u.id = s.profissional_id "
                        "WHERE s.id = %s AND s.aluno_id = %s", (request.args["enviada"], session["aluno_id"]))
            enviada = cur.fetchone()
    hoje = agora().date()
    sugestao = proximo_dia_util(hoje)
    return render_template("aluno_marcar.html", grupos=grupos, enviada=enviada, hoje=hoje.isoformat(),
                           sugestao=sugestao.isoformat() if sugestao else hoje.isoformat(),
                           limite=ULTIMO_DIA_CALENDARIO.isoformat())


@app.route("/aluno/atendimentos")
@aluno_required
def aluno_atendimentos():
    tipo, data = (request.args.get(k, "").strip() for k in ("tipo", "data"))
    where, args = ["a.aluno_id = %s"], [session["aluno_id"]]
    if tipo in ("Atendimento", "Retorno", "Encaminhamento"):
        where.append("a.tipo = %s"); args.append(tipo)
    if data:
        where.append("DATE(a.data_hora) = %s"); args.append(data)
    with get_db().cursor() as cur:
        cur.execute("SELECT a.*, u.nome AS prof_nome, u.cargo AS prof_cargo FROM atendimentos a "
                    "LEFT JOIN usuarios u ON u.id = a.profissional_id WHERE " + " AND ".join(where) +
                    " ORDER BY a.data_hora DESC", args)
        registros = cur.fetchall()
        solicitacoes = minhas_solicitacoes(cur, 10)
        proximos, anteriores = meus_retornos(cur)
    por_atendimento = {r["atendimento_id"]: r for r in proximos + anteriores if r["atendimento_id"]}
    for a in registros:
        a["retorno"] = por_atendimento.get(a["id"])
    return render_template("aluno_atendimentos.html", registros=registros, solicitacoes=solicitacoes,
                           status_solic=STATUS_SOLIC, tipo=tipo, data=data, retornos=proximos,
                           retornos_anteriores=anteriores[:5])


@app.route("/solicitacoes/<int:sid>/responder", methods=["POST"])
@profissional_required
def responder_solicitacao(sid):
    acao = request.form.get("acao")
    if acao not in ("aceita", "recusada"):
        return redirect(url_for("painel"))
    just = " ".join(request.form.get("justificativa", "").split())[:300]
    if acao == "recusada" and len(just) < 5:
        flash("Para recusar, escreva a justificativa que o aluno vai ver.", "erro")
        return redirect(url_for("painel"))
    with get_db().cursor() as cur:
        cur.execute("UPDATE solicitacoes SET status = %s, justificativa = %s, respondido_em = %s, revertida = 0 "
                    "WHERE id = %s AND profissional_id = %s AND status = 'pendente'",
                    (acao, just if acao == "recusada" else None, agora(), sid, session["user_id"]))
    flash("Solicitação confirmada." if acao == "aceita" else "Solicitação recusada; o aluno verá a justificativa.")
    return redirect(url_for("painel"))


@app.route("/solicitacoes/<int:sid>/reverter", methods=["POST"])
@profissional_required
def reverter_solicitacao(sid):
    with get_db().cursor() as cur:
        cur.execute("SELECT * FROM solicitacoes WHERE id = %s AND profissional_id = %s AND status = 'recusada'",
                    (sid, session["user_id"]))
        s = cur.fetchone()
        if not s:
            flash("Essa solicitação não está mais recusada.", "erro")
            return redirect(url_for("painel"))
        if s["data_preferencial"]:
            hoje = agora()
            if s["data_preferencial"] < hoje.date() or (s["data_preferencial"] == hoje.date()
                                                        and (s["horario"] or "99:99") <= hoje.strftime("%H:%M")):
                flash("O horário dessa solicitação já passou; não dá mais para aceitar.", "erro")
                return redirect(url_for("painel"))
            _, g, _ = achar_profissional(montar_grupos(cur), session["user_id"])
            if g and not g["compartilhado"] and s["horario"]:
                cur.execute("SELECT aluno_nome FROM solicitacoes WHERE profissional_id = %s AND data_preferencial = %s "
                            "AND horario = %s AND status <> 'recusada' AND id <> %s LIMIT 1",
                            (session["user_id"], s["data_preferencial"], s["horario"], sid))
                outro = cur.fetchone()
                if outro:
                    flash(f"Esse horário já foi ocupado por {outro['aluno_nome']}. Combine outro horário com o aluno.", "erro")
                    return redirect(url_for("painel"))
        cur.execute("UPDATE solicitacoes SET status = 'aceita', revertida = 1, respondido_em = %s WHERE id = %s",
                    (agora(), sid))
    flash(f"Recusa desfeita: a solicitação de {s['aluno_nome']} agora está confirmada e o aluno vê o aviso no portal.", "ok")
    return redirect(url_for("painel"))
