(() => {
  const $ = id => document.getElementById(id);

  document.addEventListener('input', e => {
    const el = e.target;
    if (el.name !== 'temperatura' || !(e.inputType || '').startsWith('insert')) return;
    const v = el.value.trim();
    if (/^\d{3}$/.test(v)) el.value = `${v.slice(0, 2)},${v[2]}`;
  }, true);

  const modalConf = $('modal-confirmar');
  if (modalConf) {
    const texto = $('confirmar-texto'), ok = $('confirmar-ok');
    let pendente = null;
    const fechar = () => { pendente = null; modalConf.close(); };
    window.confirmar = (msg, acao, botao = 'Confirmar') => {
      pendente = acao;
      texto.textContent = msg;
      ok.textContent = botao;
      modalConf.showModal();
      setTimeout(() => ok.focus(), 30);
    };
    ok.onclick = () => { const acao = pendente; pendente = null; modalConf.close(); if (acao) acao(); };
    modalConf.querySelectorAll('.fechar').forEach(b => (b.onclick = fechar));
    modalConf.addEventListener('click', e => { if (e.target === modalConf) fechar(); });
    document.addEventListener('submit', e => {
      const form = e.target;
      if (!form.dataset.confirmar || form.dataset.confirmado) return;
      e.preventDefault();
      const sub = e.submitter;
      window.confirmar(form.dataset.confirmar, () => {
        form.dataset.confirmado = '1';
        form.requestSubmit(sub || undefined);
      }, form.dataset.confirmarBotao || 'Confirmar');
    });
  }

  const modalEx = $('modal-excluir');
  if (modalEx) {
    const campo = $('excluir-digitado'), btn = $('excluir-confirmar'), texto = $('excluir-texto');
    let pendente = null;
    const abrir = (msg, acao) => {
      pendente = acao;
      texto.textContent = msg;
      campo.value = '';
      btn.disabled = true;
      modalEx.showModal();
      setTimeout(() => campo.focus(), 30);
    };
    window.confirmarExclusao = abrir;
    campo.addEventListener('input', () => (btn.disabled = campo.value.trim().toLowerCase() !== 'excluir'));
    campo.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); if (!btn.disabled) btn.click(); } });
    btn.onclick = () => { const acao = pendente; pendente = null; modalEx.close(); if (acao) acao(); };
    modalEx.querySelectorAll('.fechar').forEach(b => (b.onclick = () => { pendente = null; modalEx.close(); }));
    modalEx.addEventListener('click', e => { if (e.target === modalEx) { pendente = null; modalEx.close(); } });

    document.addEventListener('submit', e => {
      const form = e.target, sub = e.submitter;
      const msg = (sub && sub.dataset.confirmarExclusao) || form.dataset.confirmarExclusao;
      if (!msg || form.dataset.confirmado) return;
      e.preventDefault();
      abrir(msg, () => {
        let h = form.querySelector('input[name="confirmacao"]');
        if (!h) { h = document.createElement('input'); h.type = 'hidden'; h.name = 'confirmacao'; form.appendChild(h); }
        h.value = 'excluir';
        form.dataset.confirmado = '1';
        if (sub && sub.hasAttribute('formaction')) form.action = sub.formAction;
        form.noValidate = true;
        form.submit();
      });
    }, true);
  }

  document.querySelectorAll('input[data-busca]').forEach(inp => {
    const form = inp.form, fonte = inp.dataset.busca;
    const caixa = document.createElement('div');
    caixa.className = 'busca-viva';
    inp.parentNode.insertBefore(caixa, inp);
    caixa.appendChild(inp);
    const lista = document.createElement('ul');
    lista.className = 'sugestoes';
    lista.hidden = true;
    caixa.appendChild(lista);
    let tSug, tRes, ctrl, idx = -1;

    async function atualizar() {
      const params = new URLSearchParams(new FormData(form));
      [...params.keys()].forEach(k => { if (!params.get(k)) params.delete(k); });
      const url = form.action.split('?')[0] + (params.toString() ? '?' + params : '');
      if (ctrl) ctrl.abort();
      ctrl = new AbortController();
      try {
        const html = await (await fetch(url, { signal: ctrl.signal })).text();
        const doc = new DOMParser().parseFromString(html, 'text/html');
        document.querySelectorAll('[data-resultados], [data-contagem]').forEach(el => {
          const chave = el.hasAttribute('data-resultados') ? 'data-resultados' : 'data-contagem';
          const novo = doc.querySelector(`[${chave}="${el.getAttribute(chave)}"]`);
          if (novo) el.innerHTML = novo.innerHTML;
        });
        history.replaceState(null, '', url);
        document.dispatchEvent(new Event('resultados-atualizados'));
      } catch (_) { }
    }

    function escolher(li) {
      inp.value = li.dataset.valor;
      lista.hidden = true;
      clearTimeout(tRes);
      atualizar();
    }

    async function sugerir() {
      const q = inp.value.trim();
      idx = -1;
      if (!q) { lista.hidden = true; return; }
      try {
        const itens = await (await fetch(`/api/sugestoes?fonte=${fonte}&q=${encodeURIComponent(q)}`)).json();
        lista.innerHTML = '';
        itens.forEach(it => {
          const li = document.createElement('li');
          li.dataset.valor = it.texto;
          const b = document.createElement('b'), sm = document.createElement('small');
          const pos = it.texto.toLowerCase().indexOf(q.toLowerCase());
          if (pos >= 0) {
            b.append(it.texto.slice(0, pos));
            const m = document.createElement('mark'); m.textContent = it.texto.slice(pos, pos + q.length); b.append(m);
            b.append(it.texto.slice(pos + q.length));
          } else b.textContent = it.texto;
          sm.textContent = it.detalhe || '';
          li.append(b, sm);
          li.onmousedown = e => { e.preventDefault(); escolher(li); };
          lista.appendChild(li);
        });
        lista.hidden = !itens.length || document.activeElement !== inp;
      } catch (_) { lista.hidden = true; }
    }

    inp.addEventListener('input', () => {
      clearTimeout(tSug); clearTimeout(tRes);
      tSug = setTimeout(sugerir, 120);
      tRes = setTimeout(atualizar, 300);
    });
    inp.addEventListener('keydown', e => {
      const itens = [...lista.children];
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        if (lista.hidden || !itens.length) return;
        e.preventDefault();
        idx = (idx + (e.key === 'ArrowDown' ? 1 : -1) + itens.length) % itens.length;
        itens.forEach((li, i) => li.classList.toggle('ativa', i === idx));
      } else if (e.key === 'Enter') {
        e.preventDefault();
        if (!lista.hidden && idx >= 0) escolher(itens[idx]);
        else { lista.hidden = true; clearTimeout(tRes); atualizar(); }
      } else if (e.key === 'Escape') lista.hidden = true;
    });
    inp.addEventListener('search', () => { if (!inp.value) { lista.hidden = true; atualizar(); } });
    inp.addEventListener('blur', () => setTimeout(() => (lista.hidden = true), 150));
  });

  const pill = $('pill-conexao');
  async function conferirConexao() {
    if (!pill) return;
    let estado = 'online';
    if (!navigator.onLine) estado = 'sem-internet';
    else {
      try {
        const ctrl = new AbortController(), t = setTimeout(() => ctrl.abort(), 5000);
        const r = await fetch('/api/ping', { cache: 'no-store', signal: ctrl.signal });
        clearTimeout(t);
        if (!r.ok) estado = 'fora';
      } catch (_) { estado = 'fora'; }
    }
    pill.dataset.estado = estado;
    pill.querySelector('span').textContent = { online: 'Online', 'sem-internet': 'Sem internet', fora: 'Sistema fora do ar' }[estado];
    mostrarPendentes(estado === 'online');
  }

  const CHAVE_PENDENTES = 'atlas_pendentes', CHAVE_ENVIO = 'atlas_ultimo_envio';
  const lerPendentes = () => { try { return JSON.parse(localStorage.getItem(CHAVE_PENDENTES) || '[]'); } catch (_) { return []; } };
  const gravarPendentes = l => { try { l.length ? localStorage.setItem(CHAVE_PENDENTES, JSON.stringify(l)) : localStorage.removeItem(CHAVE_PENDENTES); } catch (_) { } };

  function mostrarPendentes(online) {
    const caixa = $('pendentes-offline');
    if (!caixa) return;
    const lista = lerPendentes();
    caixa.hidden = !lista.length;
    if (!lista.length) return;
    const ul = caixa.querySelector('ul');
    ul.innerHTML = '';
    caixa.querySelector('.titulo-pend').textContent = lista.length === 1
      ? '1 atendimento guardado sem conexão, ainda não enviado ao sistema'
      : `${lista.length} atendimentos guardados sem conexão, ainda não enviados ao sistema`;
    lista.forEach(p => {
      const li = document.createElement('li');
      const txt = document.createElement('span');
      txt.textContent = `${p.aluno || 'Aluno sem nome'} · ${(p.data || '').split('-').reverse().join('/')} às ${p.hora || '--:--'}`;
      const enviar = document.createElement('button');
      enviar.type = 'button'; enviar.className = 'btn-primario peq'; enviar.textContent = 'Enviar agora';
      enviar.disabled = !online;
      enviar.title = online ? 'Envia como registro posterior, com o horário real do atendimento' : 'Aguardando a conexão voltar';
      enviar.onclick = () => enviarPendente(p);
      const descartar = document.createElement('button');
      descartar.type = 'button'; descartar.className = 'btn-sec peq'; descartar.textContent = 'Descartar';
      descartar.onclick = () => {
        const acao = () => { gravarPendentes(lerPendentes().filter(x => x.id !== p.id)); mostrarPendentes(online); };
        if (window.confirmarExclusao) window.confirmarExclusao(`Descartar o atendimento de ${p.aluno || 'aluno sem nome'} guardado sem conexão? Ele não foi enviado ao sistema e será perdido.`, acao);
      };
      li.append(txt, enviar, descartar);
      ul.appendChild(li);
    });
  }

  async function enviarPendente(p) {
    try {
      const r = await fetch('/api/ping', { cache: 'no-store' });
      const j = await r.json();
      if (!j.ok) { alertaPend(j.sessao === false ? 'Sua sessão expirou. Entre no sistema de novo para enviar.' : 'O sistema ainda está fora do ar.'); return; }
    } catch (_) { alertaPend('Ainda sem conexão com o sistema. Tente de novo em instantes.'); return; }
    const form = document.createElement('form');
    form.method = 'post';
    form.action = '/atendimento/novo';
    form.hidden = true;
    const token = document.querySelector('meta[name="csrf-token"]').content;
    [['csrf_token', token], ...p.campos].forEach(([k, v]) => {
      const i = document.createElement('input'); i.type = 'hidden'; i.name = k; i.value = v; form.appendChild(i);
    });
    try { sessionStorage.setItem(CHAVE_ENVIO, JSON.stringify({ salvo: Date.now(), campos: p.campos })); } catch (_) { }
    gravarPendentes(lerPendentes().filter(x => x.id !== p.id));
    document.body.appendChild(form);
    form.submit();
  }

  function alertaPend(msg) {
    const el = $('pendentes-msg');
    if (el) { el.textContent = msg; el.hidden = false; }
  }

  addEventListener('online', conferirConexao);
  addEventListener('offline', conferirConexao);
  if (pill) { conferirConexao(); setInterval(conferirConexao, 30000); }
})();
