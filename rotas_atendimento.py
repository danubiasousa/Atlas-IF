from nucleo import * 
from rotas_odonto_materiais import (ODONTO_CARGOS, DENTES, FACES, SITUACOES, PROC_ODONTO, BOCA_TODA,  
                                    TODOS_DENTES, nome_dente, usa_odonto, ler_odonto)


PROCEDIMENTOS = ["Verificação de sinais vitais", "Aferição de pressão arterial", "Aferição de frequência cardíaca",
                 "Aferição de frequência respiratória", "Aferição de temperatura", "Oximetria de pulso",
                 "Aferição de glicemia", "Antropometria (peso e altura)", "Curativo simples",
                 "Administração de medicamento oral", "Aplicação de compressa", "Nebulização", "Inalação"]
PROC_POR_SINAL = {"pressao": "Aferição de pressão arterial", "fc": "Aferição de frequência cardíaca",
                  "fr": "Aferição de frequência respiratória", "temperatura": "Aferição de temperatura",
                  "saturacao": "Oximetria de pulso", "glicemia": "Aferição de glicemia",
                  "peso": "Antropometria (peso e altura)", "altura": "Antropometria (peso e altura)"}
MOTIVOS_TARDIO = ["Sistema fora do ar", "Sem internet", "Falta de energia", "Atendimento de urgência", "Outro"]
SINAIS = [("pressao", "Pressão arterial", "120/80", "mmHg"), ("fc", "Freq. cardíaca", "78", "bpm"),
          ("fr", "Freq. respiratória", "16", "irpm"), ("temperatura", "Temperatura", "36,5", "°C"),
          ("saturacao", "Saturação O₂", "98", "%"), ("peso", "Peso", "65", "kg"), ("altura", "Altura", "165", "cm"),
          ("glicemia", "Glicemia", "95", "mg/dL")]

REGRAS_SINAIS = {"pressao": ("pa", None, None, True), "fc": ("int", 20, 250, True), "fr": ("int", 4, 80, False),
                 "temperatura": ("dec", 30, 45, True), "saturacao": ("int", 40, 100, True),
                 "peso": ("dec", 2, 350, False), "altura": ("int", 50, 230, False), "glicemia": ("int", 10, 999, False)}
ANAMNESE = ["historico", "alergias", "medicamentos_uso", "doencas", "encaminhado_por"]
ANAMNESE_OBRIGATORIA = ["alergias", "medicamentos_uso"]
TEXTOS = ["historico", "alergias", "medicamentos_uso", "doencas", "encaminhado_por", "procedimentos",
          "medicamentos_adm", "orientacoes", "observacoes"]
LIMITES = {"queixa": 160, "alergias": 255, "medicamentos_uso": 255, "doencas": 255, "encaminhado_por": 120,
           "procedimentos": 600, "historico": 2000, "medicamentos_adm": 2000, "orientacoes": 2000, "observacoes": 2000}
ROTULOS = {"queixa": "Queixa principal", "historico": "Histórico", "alergias": "Alergias",
           "medicamentos_uso": "Medicamentos em uso", "doencas": "Doenças preexistentes",
           "encaminhado_por": "Encaminhado por", "procedimentos": "Procedimentos",
           "medicamentos_adm": "Medicamentos administrados", "orientacoes": "Orientações", "observacoes": "Observações"}
TIPOS = {"Atendimento": "Concluído", "Retorno": "Retorno", "Encaminhamento": "Encaminhado"}


def erro_tamanho(dados):
    for campo, limite in LIMITES.items():
        if dados.get(campo) and len(dados[campo]) > limite:
            return f"{ROTULOS[campo]}: no máximo {limite} caracteres."
    return None


def imc_simples(peso, altura):
    try:
        p, a = float(str(peso).replace(",", ".")), float(str(altura).replace(",", ".")) / 100
    except (TypeError, ValueError):
        return None
    return f"{p / (a * a):.1f}".replace(".", ",") if p > 0 and a > 0.4 else None


def erro_sinal(campo, valor):
    tipo, mn, mx, obrig = REGRAS_SINAIS[campo]
    rotulo = next(r for n, r, *_ in SINAIS if n == campo)
    if not valor:
        return f"Preencha {rotulo}." if obrig else None
    if tipo == "pa":
        m = re.fullmatch(r"(\d{2,3})/(\d{2,3})", valor)
        if not m or not (40 <= int(m[1]) <= 300 and 20 <= int(m[2]) <= 200 and int(m[1]) > int(m[2])):
            return "Pressão arterial no formato 120/80 (sistólica/diastólica)."
        return None
    if not re.fullmatch(r"\d{1,3}" if tipo == "int" else r"\d{1,3}([.,]\d)?", valor):
        return f"{rotulo}: digite só números" + (" (ex.: 36,5)." if tipo == "dec" else ".")
    if not (mn <= float(valor.replace(",", ".")) <= mx):
        return f"{rotulo} deve ficar entre {mn} e {mx}."
    return None


@app.route("/api/alunos")
@profissional_required
def api_alunos():
    q = request.args.get("q", "").strip()[:60]
    if not q:
        return jsonify([])
    cond, args = where_palavras(["nome", "matricula"], q)
    with get_db().cursor() as cur:
        cur.execute(f"SELECT id, nome, matricula, turma, curso, data_nascimento, sexo FROM alunos "
                    f"WHERE {cond} ORDER BY (nome LIKE %s) DESC, nome LIMIT 8", args + [f"{escapar_like(q)}%"])
        alunos = cur.fetchall()
    for a in alunos:
        a["data_nascimento"] = a["data_nascimento"].isoformat() if a["data_nascimento"] else ""
        a["sexo"] = a["sexo"] or ""
        a["curso"] = a["curso"] or ""
    return jsonify(alunos)


@app.route("/api/sugestoes")
@profissional_required
def api_sugestoes():
    q, fonte = request.args.get("q", "").strip()[:60], request.args.get("fonte", "alunos")
    if not q:
        return jsonify([])
    inicio = f"{escapar_like(q)}%"
    with get_db().cursor() as cur:
        if fonte == "materiais":
            cond, args = where_palavras(["item", "fornecedor"], q)
            cur.execute(f"SELECT item AS texto, COALESCE(categoria, '') AS detalhe FROM estoque "
                        f"WHERE {cond} ORDER BY (item LIKE %s) DESC, item LIMIT 8", args + [inicio])
        else:
            cond, args = where_palavras(["nome", "matricula"], q)
            cur.execute(f"SELECT nome AS texto, CONCAT(matricula, ' · ', COALESCE(turma, '')) AS detalhe FROM alunos "
                        f"WHERE {cond} ORDER BY (nome LIKE %s) DESC, nome LIMIT 8", args + [inicio])
        return jsonify(cur.fetchall())


@app.route("/api/ping")
def api_ping():
    try:
        with get_db().cursor() as cur:
            cur.execute("SELECT 1")
    except pymysql.err.Error:
        return jsonify({"ok": False}), 503
    return jsonify({"ok": "user_id" in session, "sessao": "user_id" in session})


@app.route("/api/calendario")
@login_required
def api_calendario():
    try:
        dia = datetime.strptime(request.args.get("data", ""), "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"bloqueado": "Data inválida."})
    motivo = motivo_bloqueio(dia)
    if not motivo:
        return jsonify({"bloqueado": None})
    prox = proximo_dia_util(dia)
    return jsonify({"bloqueado": motivo, "proximo": prox.isoformat() if prox else None,
                    "proximo_br": prox.strftime("%d/%m/%Y") if prox else None})


def calcular_retorno(f, dh):
    try:
        quando = datetime.strptime(f"{f.get('retorno_dia', '')} {f.get('retorno_hora', '')}", "%Y-%m-%d %H:%M")
    except ValueError:
        quando = None
    informado = bool(quando and quando > dh)
    if not informado:
        quando = datetime.combine(dh.date() + timedelta(days=1), EXPEDIENTE[0][0])
    pedido = quando
    ajustado = proximo_horario_expediente(quando) or datetime.combine(quando.date() + timedelta(days=1), EXPEDIENTE[0][0])
    dia = proximo_dia_util(ajustado.date())
    if dia and dia != ajustado.date():
        ajustado = datetime.combine(dia, ajustado.time())
    aviso = None
    if not informado:
        aviso = f"Retorno sem data válida: marcado para {ajustado:%d/%m/%Y às %H:%M}."
    elif ajustado != pedido:
        motivo = motivo_bloqueio(pedido.date()) or f"{pedido:%H:%M} está fora do expediente ({TEXTO_EXPEDIENTE})"
        aviso = f"{pedido:%d/%m/%Y %H:%M}: {motivo}. O retorno foi marcado para {ajustado:%d/%m/%Y às %H:%M}."
    return ajustado, aviso


@app.route("/atendimento/novo", methods=["GET", "POST"])
@profissional_required
def novo_atendimento():
    if request.method == "POST":
        f = request.form
        tardio = f.get("modo") == "tardio"
        voltar = url_for("novo_atendimento", modo="tardio" if tardio else None)
        nome, queixa = f.get("aluno_nome", "").strip(), f.get("queixa", "").strip()
        if not nome or not queixa:
            flash("Informe o nome do aluno e a queixa principal.", "erro")
            return redirect(voltar)
        if len(nome) > 120:
            flash("Nome do aluno: no máximo 120 caracteres.", "erro")
            return redirect(voltar)
        try:
            dh = datetime.strptime(f"{f.get('data')} {f.get('hora')}", "%Y-%m-%d %H:%M")
        except ValueError:
            flash("Informe a data e a hora do atendimento.", "erro")
            return redirect(voltar)
        if not no_expediente(dh.time()):
            flash(f"Horário {dh:%H:%M} fora do expediente: o setor só atende {TEXTO_EXPEDIENTE}.", "erro")
            return redirect(voltar)
        agora_ = agora()
        fim, motivo_tardio = None, None
        if tardio:
            try:
                fim = datetime.strptime(f"{f.get('data')} {f.get('hora_fim')}", "%Y-%m-%d %H:%M")
            except ValueError:
                fim = None
            motivo_tardio = f.get("motivo_tardio") if f.get("motivo_tardio") in MOTIVOS_TARDIO else None
            detalhe = " ".join(f.get("motivo_tardio_outro", "").split())[:80]
            erro = None
            if dh > agora_:
                erro = "O registro posterior é só para atendimentos que já aconteceram. Confira a data e a hora."
            elif dh.date() < agora_.date() - timedelta(days=30):
                erro = "O registro posterior aceita atendimentos de até 30 dias atrás."
            elif motivo_bloqueio(dh.date()):
                erro = f"{dh:%d/%m/%Y}: {motivo_bloqueio(dh.date())}. Confira a data do atendimento."
            elif not fim or not (dh < fim <= dh + timedelta(hours=4)) or fim > agora_:
                erro = "Informe a hora de término: depois do início, no mesmo dia e até 4 horas de duração."
            elif not motivo_tardio:
                erro = "Informe por que o atendimento está sendo registrado depois."
            elif motivo_tardio == "Outro" and not detalhe:
                erro = "Descreva o motivo do registro posterior."
            if erro:
                flash(erro, "erro")
                return redirect(voltar)
            if detalhe:
                motivo_tardio = f"{motivo_tardio} – {detalhe}"[:120]
        else:
            if dh.date() != agora_.date():
                flash("No atendimento normal a data é sempre a de hoje. Para um atendimento de outro dia "
                      "(sistema fora do ar, sem internet), use “Registro posterior”.", "erro")
                return redirect(voltar)
            if dh > agora_ + timedelta(minutes=5):
                flash(f"A hora {dh:%H:%M} ainda não chegou. Informe a hora em que o aluno foi atendido.", "erro")
                return redirect(voltar)
        enc, ret = int(bool(f.get("enc_externo"))), int(bool(f.get("agendar_retorno")))
        tipo, status = (("Encaminhamento", "Encaminhado") if enc else
                        ("Retorno", "Retorno") if ret else ("Atendimento", "Concluído"))
        dados = {
            "aluno_nome": nome, "aluno_id": f.get("aluno_id") or None, "matricula": f.get("matricula", "").strip(),
            "turma": f.get("turma", "").strip()[:40], "queixa": queixa, "em_aula": int(bool(f.get("em_aula"))),
            "data_hora": dh, "tipo": tipo, "status": status, "profissional_id": session["user_id"],
            "enc_externo": enc, "agendar_retorno": ret,
            "procedimentos": "; ".join(f.getlist("proc")),
        }
        for c in ["historico", "alergias", "medicamentos_uso", "doencas", "encaminhado_por", "pressao", "fc", "fr",
                  "temperatura", "saturacao", "peso", "altura", "glicemia", "imc", "medicamentos_adm", "orientacoes",
                  "observacoes"]:
            dados[c] = f.get(c, "").strip() or None
        dados["imc"] = (dados["imc"] or "")[:60] or None
        erro = erro_tamanho(dados)
        if erro:
            flash(erro, "erro")
            return redirect(voltar)
        try:
            nasc = datetime.strptime(f.get("data_nascimento", ""), "%Y-%m-%d").date()
        except ValueError:
            nasc = None
        if not nasc or not (date(1950, 1, 1) <= nasc <= agora_.date()):
            flash("Informe a data de nascimento do aluno.", "erro")
            return redirect(voltar)
        sexo = f.get("sexo") if f.get("sexo") in ("F", "M") else None
        if not sexo:
            flash("Informe o sexo do aluno (usado no cálculo do IMC por idade).", "erro")
            return redirect(voltar)
        if not usa_odonto():
            faltando = [ROTULOS[c] for c in ANAMNESE_OBRIGATORIA if not dados[c]]
            erro = (f"Preencha na anamnese: {', '.join(faltando)} (use “Nenhuma” quando não houver)." if faltando else
                    next((e for c in REGRAS_SINAIS if (e := erro_sinal(c, dados[c] or ""))), None))
            if erro:
                flash(erro, "erro")
                return redirect(voltar)
            for c in ("temperatura", "peso"):
                if dados[c]:
                    dados[c] = dados[c].replace(",", ".")
            feitos = dados["procedimentos"].split("; ") if dados["procedimentos"] else []
            for c, proc in PROC_POR_SINAL.items():
                if dados[c] and proc not in feitos:
                    feitos.append(proc)
            if any(dados[c] for c in PROC_POR_SINAL) and PROCEDIMENTOS[0] not in feitos:
                feitos.insert(0, PROCEDIMENTOS[0])
            dados["procedimentos"] = "; ".join(feitos)[:600]
        dados["finalizado_em"] = horario_final(dh, fim, informado=tardio)
        dados["registro_tardio"] = int(tardio)
        dados["registrado_em"] = agora_
        dados["motivo_tardio"] = motivo_tardio
        registros = ler_odonto(f.get("odonto"), dh.date()) if usa_odonto() else []
        if registros and not dados["procedimentos"]:
            dados["procedimentos"] = "; ".join(f"{nome_dente(r['dente'])} – {r['procedimento']}" for r in registros)[:600]
        with get_db().cursor() as cur:
            cur.execute("SELECT codigo, data_hora FROM atendimentos WHERE (aluno_id = %s OR (aluno_id IS NULL AND aluno_nome = %s)) "
                        "AND data_hora BETWEEN %s AND %s LIMIT 1",
                        (dados["aluno_id"], nome, dh - timedelta(minutes=29), dh + timedelta(minutes=29)))
            repetido = cur.fetchone()
            if repetido:
                flash(f"{nome} já tem o atendimento {repetido['codigo']} registrado às {repetido['data_hora']:%H:%M} "
                      f"de {repetido['data_hora']:%d/%m/%Y}. Confira o histórico para não registrar duas vezes.", "erro")
                return redirect(voltar)
            cur.execute(f"INSERT INTO atendimentos ({', '.join(dados)}) VALUES ({', '.join(['%s'] * len(dados))})",
                        list(dados.values()))
            novo_id = cur.lastrowid
            if dados["aluno_id"]:
                cur.execute("UPDATE alunos SET data_nascimento=%s WHERE id=%s AND data_nascimento IS NULL",
                            (nasc, dados["aluno_id"]))
                cur.execute("UPDATE alunos SET sexo=%s WHERE id=%s AND sexo IS NULL", (sexo, dados["aluno_id"]))
            codigo = f"ATD-{dh.year}-{1000 + novo_id}"
            cur.execute("UPDATE atendimentos SET codigo=%s WHERE id=%s", (codigo, novo_id))
            for r in registros:
                if r["id"]:
                    cur.execute("UPDATE procedimentos_odonto SET dente=%s, procedimento=%s, faces=%s, situacao=%s, "
                                "data=%s, observacoes=%s WHERE id=%s AND aluno_id <=> %s",
                                (r["dente"], r["procedimento"], r["faces"], r["situacao"], r["data"],
                                 r["observacoes"], r["id"], dados["aluno_id"]))
                else:
                    cur.execute("INSERT INTO procedimentos_odonto (aluno_id, aluno_nome, atendimento_id, dente, "
                                "procedimento, faces, situacao, data, observacoes, profissional_id) "
                                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                                (dados["aluno_id"], nome, novo_id, r["dente"], r["procedimento"], r["faces"],
                                 r["situacao"], r["data"], r["observacoes"], session["user_id"]))
            if ret:
                quando_ret, aviso = calcular_retorno(f, dh)
                if aviso:
                    flash(aviso, "erro")
                cur.execute("INSERT INTO retornos (aluno_nome, motivo, data_hora, aluno_id, profissional_id, atendimento_id, "
                            "criado_em) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                            (nome, f"Retorno – {queixa}"[:160], quando_ret, dados["aluno_id"], session["user_id"], novo_id, agora_))
        flash(f"Atendimento {codigo} {'registrado (registro posterior)' if tardio else 'finalizado'} com sucesso.")
        if dados["em_aula"]:
            return redirect(url_for("declaracao", atendimento_id=novo_id, novo=1))
        return redirect(url_for("historico"))

    tardio = request.args.get("modo") == "tardio"
    d = agora()
    with get_db().cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(id), 0) + 1 AS n FROM atendimentos")
        proximo = cur.fetchone()["n"]
        aluno_pre = None
        if request.args.get("aluno", "").isdigit():
            cur.execute("SELECT id, nome, matricula, turma, curso, data_nascimento, sexo FROM alunos WHERE id = %s",
                        (request.args["aluno"],))
            aluno_pre = cur.fetchone()
    return render_template(
        "atendimento_novo.html", aluno_pre=aluno_pre, procedimentos=PROCEDIMENTOS, sinais=SINAIS, usa_odonto=usa_odonto(),
        regras_sinais=REGRAS_SINAIS, proc_odonto=PROC_ODONTO, boca_toda=BOCA_TODA, turmas=TURMAS,
        anamnese_obrigatoria=ANAMNESE_OBRIGATORIA, proc_por_sinal=PROC_POR_SINAL,
        tardio=tardio, motivos_tardio=MOTIVOS_TARDIO,
        data_min=(d.date() - timedelta(days=30)).isoformat(),
        etapas=(["Identificação", "Odontograma", "Orientações"] if usa_odonto() else
                ["Identificação", "Anamnese", "Sinais Vitais", "Procedimentos", "Orientações"]),
        codigo=f"ATD-{d.year}-{1000 + proximo}", data_iso=d.strftime("%Y-%m-%d"), hora=d.strftime("%H:%M"),
        data_extenso=f"{d.day} de {MESES[d.month - 1]} de {d.year} {d:%H:%M}",
        fora_expediente=not no_expediente(d.time()),
    )


@app.route("/atendimentos/<int:atendimento_id>/declaracao")
@profissional_required
def declaracao(atendimento_id):
    with get_db().cursor() as cur:
        cur.execute("SELECT a.*, u.nome AS prof_nome, u.cargo AS prof_cargo, u.campus AS prof_campus "
                    "FROM atendimentos a LEFT JOIN usuarios u ON u.id = a.profissional_id WHERE a.id = %s",
                    (atendimento_id,))
        a = cur.fetchone()
    if not a:
        flash("Atendimento não encontrado.", "erro")
        return redirect(url_for("historico"))
    fim = horario_final(a["data_hora"], a.get("finalizado_em"), informado=bool(a.get("registro_tardio")))
    return render_template("declaracao.html", a=a, inicio=a["data_hora"].strftime("%H:%M"), fim=fim.strftime("%H:%M"),
                           campus=a.get("prof_campus") or "Paulistana", novo=request.args.get("novo"))


@app.route("/historico")
@profissional_required
def historico():
    q, tipo, data = (request.args.get(k, "").strip() for k in ("q", "tipo", "data"))
    where, args = [], []
    if q:
        cond, extra = where_palavras(["a.aluno_nome"], q)
        where.append(cond); args += extra
    if tipo in ("Atendimento", "Retorno", "Encaminhamento"):
        where.append("a.tipo = %s"); args.append(tipo)
    if data:
        where.append("DATE(a.data_hora) = %s"); args.append(data)
    sql = ("SELECT a.*, u.nome AS prof_nome, u.cargo AS prof_cargo FROM atendimentos a "
           "LEFT JOIN usuarios u ON u.id = a.profissional_id "
           + ("WHERE " + " AND ".join(where) + " " if where else "") + "ORDER BY a.data_hora DESC LIMIT 200")
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        registros = cur.fetchall()
    for r in registros:
        r["odonto"] = r["prof_cargo"] in ODONTO_CARGOS
    return render_template("historico.html", registros=registros, q=q, tipo=tipo, data=data, usa_odonto=usa_odonto())


def pode_alterar(a):
    return a["profissional_id"] == session.get("user_id") or session.get("nivel") == "Supervisor"


def buscar_atendimento(cur, atendimento_id):
    cur.execute("SELECT a.*, u.nome AS prof_nome, u.cargo AS prof_cargo FROM atendimentos a "
                "LEFT JOIN usuarios u ON u.id = a.profissional_id WHERE a.id = %s", (atendimento_id,))
    return cur.fetchone()


@app.route("/atendimentos/<int:atendimento_id>/editar", methods=["GET", "POST"])
@profissional_required
def editar_atendimento(atendimento_id):
    with get_db().cursor() as cur:
        a = buscar_atendimento(cur, atendimento_id)
    if not a:
        flash("Atendimento não encontrado.", "erro")
        return redirect(url_for("historico"))
    if not pode_alterar(a):
        flash("Só o profissional que fez o atendimento ou um supervisor pode editá-lo.", "erro")
        return redirect(url_for("historico", q=a["aluno_nome"]))
    odonto = a["prof_cargo"] in ODONTO_CARGOS
    enfermagem = not odonto and bool(a["pressao"])
    campos = (["procedimentos", "orientacoes", "observacoes"] if odonto
              else TEXTOS + [s[0] for s in SINAIS])
    tela = dict(sinais=SINAIS, regras_sinais=REGRAS_SINAIS, tipos=TIPOS, enfermagem=enfermagem, odonto=odonto,
                anamnese_obrigatoria=ANAMNESE_OBRIGATORIA)

    if request.method == "POST":
        f = request.form
        dados = {"queixa": f.get("queixa", "").strip(), "em_aula": int(bool(f.get("em_aula")))}
        tipo = f.get("tipo") if f.get("tipo") in TIPOS else a["tipo"]
        dados.update(tipo=tipo, status=TIPOS.get(tipo, a["status"]),
                     enc_externo=int(tipo == "Encaminhamento"), agendar_retorno=int(tipo == "Retorno"))
        for c in campos:
            dados[c] = f.get(c, "").strip() or None

        erro = None
        if not dados["queixa"]:
            erro = "Informe a queixa principal."
        if not erro:
            erro = erro_tamanho(dados)
        if not erro and enfermagem and any(not dados[c] for c in ANAMNESE_OBRIGATORIA):
            erro = (f"Preencha na anamnese: {', '.join(ROTULOS[c] for c in ANAMNESE_OBRIGATORIA if not dados[c])} "
                    "(use “Nenhuma” quando não houver).")
        if not erro and not odonto:
            erro = next((e for c in REGRAS_SINAIS
                         if (enfermagem or dados[c]) and (e := erro_sinal(c, dados[c] or ""))), None)
        if erro:
            flash(erro, "erro")
            return render_template("atendimento_editar.html", a={**a, **dados}, **tela)

        if not odonto:
            for c in ("temperatura", "peso"):
                if dados[c]:
                    dados[c] = dados[c].replace(",", ".")
            if (dados["peso"], dados["altura"]) != (a["peso"], a["altura"]):
                txt = imc_simples(dados["peso"], dados["altura"])
                dados["imc"] = f"{txt} – recalculado na edição" if txt else None
        with get_db().cursor() as cur:
            cur.execute(f"UPDATE atendimentos SET {', '.join(c + '=%s' for c in dados)} WHERE id=%s",
                        [*dados.values(), atendimento_id])
        flash(f"Atendimento {a['codigo']} atualizado.", "ok")
        return redirect(url_for("historico", q=a["aluno_nome"]))

    return render_template("atendimento_editar.html", a=a, **tela)


@app.route("/atendimentos/<int:atendimento_id>/excluir", methods=["POST"])
@profissional_required
def excluir_atendimento(atendimento_id):
    con = get_db()
    with con.cursor() as cur:
        a = buscar_atendimento(cur, atendimento_id)
        if not a:
            flash("Atendimento não encontrado.", "erro")
            return redirect(url_for("historico"))
        if not pode_alterar(a):
            flash("Só o profissional que fez o atendimento ou um supervisor pode excluí-lo.", "erro")
            return redirect(url_for("historico", q=a["aluno_nome"]))
        if not confirmou_exclusao():
            flash("Exclusão cancelada: para confirmar, digite “excluir”.", "erro")
            return redirect(url_for("historico", q=a["aluno_nome"]))
        con.begin()
        try:
            cur.execute("DELETE FROM procedimentos_odonto WHERE atendimento_id = %s", (atendimento_id,))
            cur.execute("DELETE FROM retornos WHERE atendimento_id = %s AND status = 'pendente'", (atendimento_id,))
            cur.execute("DELETE FROM atendimentos WHERE id = %s", (atendimento_id,))
            con.commit()
        except pymysql.err.Error:
            con.rollback()
            flash("Não foi possível excluir o atendimento agora.", "erro")
            return redirect(url_for("historico"))
    flash(f"Atendimento {a['codigo']} de {a['aluno_nome']} excluído.", "ok")
    return redirect(url_for("historico"))