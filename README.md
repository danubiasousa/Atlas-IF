# ATLAS IF

Sistema que fizemos para o Setor de Saúde do IFPI Campus Paulistana, no Projeto Integrador das disciplinas de Engenharia de Software e Programação Avançada para Web (2º ano do Técnico em Informática para Internet, Prof. Sebastião Sales Rodrigues Macedo).

O nome vem de Acompanhamento Tecnológico de Logística e Atendimentos à Saúde do Instituto Federal.

A ideia surgiu porque o setor anota quase tudo no papel: atendimentos, retornos, estoque de material. Com o sistema, a enfermagem e a odontologia registram os atendimentos e consultam o histórico de cada aluno, e o aluno consegue marcar horário pelo celular sem precisar ir até o setor.

**Sistema online:** https://atlas-if.onrender.com

O site fica hospedado de graça. Quando passa 15 minutos sem ninguém usar, ele "dorme", e o primeiro acesso depois disso demora uns 50 segundos para abrir. Depois fica normal. Detalhes na seção "Hospedagem".

## Acesso rápido (usuários e senhas)

| Perfil | Usuário | Senha |
|---|---|---|
| Enfermeira supervisora | mariana.moura | setorsaude2026 |
| Técnica em Enfermagem | stefany.moreira | setorsaude2026 |
| Dentista | debora.castro | setorsaude2026 |
| Técnico em Saúde Bucal | leonardo.rocha | setorsaude2026 |
| Aluna Danúbia | 2025120IIPI0009 | 19042009 |
| Aluno Geovane | 2025120IIPI0012 | 28012010 |
| Aluna Maria Aparecida | 2025120IIPI0032 | 21102009 |
| Aluna Sthefany | 2025120IIPI0036 | 20032010 |

No login dos servidores, basta digitar o nome.sobrenome que o sistema completa com @ifpi.edu.br. Maiúsculas e minúsculas não fazem diferença no usuário. No primeiro acesso o sistema pede para trocar a senha (detalhes mais abaixo, em "Usuários para teste" e "Primeiro acesso").

## Equipe

| Integrante | Arquivos que ficaram com cada um |
|---|---|
| Danúbia Coelho de Sousa | style.css, materiais.html, minha_conta.html, painel.html, primeiro_acesso.html, recuperar.html, usuarios.html, app.py, calendario.py, nucleo.py, rotas_atendimento.py |
| Geovane Moura Gomes | README, _icons.html, _mensagens_publico.html, _regras_senha.html, _solicitacoes_lista.html, aluno_atendimentos.html, aluno_marcar.html, historico.html, login.html, rotas_odonto_materiais.py |
| Maria Aparecida Coelho de Sousa | app.css, aluno_painel.html, alunos.html, atendimento_novo.html, base_app.html, base_publico.html, declaracao.html, rotas_agendamento.py, rotas_acesso.py, schema.sql |
| Sthefany Kailane Lima de Sousa | imagens (logos, brasão e rodapé), atendimento.js, odontograma.js, senha.js, .gitignore, requirements.txt, resetar_senha.py, seguranca.py, usuarios_seed.py |

## O que o sistema faz

- Login para profissionais e alunos, com recuperação de senha por código enviado ao e-mail. O envio por SMS já está no código, mas só funciona contratando um serviço de SMS, que é pago
- Cadastro, consulta, edição e exclusão de alunos. Aluno que já tem registros no setor é desativado em vez de excluído, para não perder o histórico
- Edição e exclusão de atendimentos pelo histórico (só quem atendeu ou a supervisora)
- Cadastro e edição dos profissionais do setor
- O aluno marca atendimento escolhendo enfermagem ou odontologia, o profissional e o horário. Sábados, domingos, feriados e pontos facultativos do calendário acadêmico ficam bloqueados
- Registro do atendimento em etapas: identificação, anamnese, sinais vitais, procedimentos e orientações
- Registro posterior, para lançar depois um atendimento feito quando o sistema estava fora do ar ou sem internet
- Os sinais vitais ficam verdes, amarelos ou vermelhos conforme o valor, e o IMC é calculado sozinho pela tabela de idade. Só a pressão arterial e a frequência cardíaca são obrigatórias; os outros sinais são opcionais
- Odontograma para registrar os procedimentos de cada dente, ou de todos os dentes no caso de limpeza e raspagem
- Histórico de atendimentos com busca por nome, tipo e data
- Declaração de comparecimento preenchida automaticamente, para o aluno que veio no horário de aula
- Controle de materiais e medicamentos, com aviso quando o estoque está baixo
- Confirmações (como voltar a senha de um aluno ou desativar um usuário) aparecem numa janela no visual do próprio sistema
- Botão "Mostrar QR Code" na tela de login e no menu lateral: abre o QR Code do site em tela cheia, para apresentar ou para os alunos acessarem pelo celular
- Funciona no computador e no celular

O setor não emite atestado, porque no campus não tem médico. Quando precisa, o aluno é encaminhado para a regional.

## Formulários

| Formulário | Campos principais |
|---|---|
| Login | usuário (nome.sobrenome, e-mail ou matrícula), senha |
| Cadastro de aluno | nome, matrícula, data de nascimento, turma, sexo, curso, campus |
| Atendimento: identificação | aluno, matrícula, turma, nascimento, sexo, data, hora, queixa principal |
| Atendimento: anamnese | histórico, alergias, medicamentos em uso, doenças preexistentes, encaminhado por |
| Atendimento: sinais vitais | pressão e frequência cardíaca (obrigatórias); frequência respiratória, temperatura, saturação, peso, altura, IMC e glicemia (opcionais) |
| Atendimento: procedimentos | procedimentos feitos, medicamentos administrados, encaminhamento, retorno |
| Atendimento: finalização | orientações, observações, declaração de comparecimento |
| Busca no histórico | nome, tipo, data |
| Busca de materiais | nome, categoria, status |
| Cadastro de material | nome, categoria, unidade, fornecedor, quantidade, estoque mínimo, validade |
| Novo usuário | nome, e-mail institucional, cargo, campus, perfil de acesso, SIAPE |

Os campos são conferidos na tela e também no servidor. Por exemplo: a pressão só aceita o formato 120/80, campos numéricos não aceitam letras e a anamnese não passa com campo vazio.

## Segurança

- Senhas guardadas criptografadas no banco
- Todo formulário envia um código secreto da sessão (CSRF); sem ele, o envio é recusado
- O texto mostrado nas telas é escapado pelo Flask, então o que alguém digitar não vira código na página
- O controle de materiais usa ORM (SQLAlchemy, arquivo modelos.py); as outras consultas usam parâmetros, o que impede SQL injection
- O código de recuperação de senha vale 1 minuto e bloqueia depois de 5 tentativas erradas

## Tecnologias

Python, Flask, SQLAlchemy (ORM), MySQL (pelo XAMPP), PyMySQL, HTML, CSS e JavaScript.

Na versão online: Gunicorn (servidor do Flask), Render (hospedagem do site), TiDB Cloud (banco compatível com MySQL) e Brevo (envio de e-mail).

## Como rodar

Precisa ter o Python 3 e o XAMPP instalados.

1. Abra o XAMPP e dê Start no MySQL.
2. Na pasta do projeto, instale as bibliotecas:
   ```
   python -m pip install -r requirements.txt
   ```
3. Rode:
   ```
   python app.py
   ```
4. Abra `http://127.0.0.1:5000` no navegador.

O banco `atlas_if` e as tabelas são criados quando o sistema inicia. Se preferir, dá para importar o `schema.sql` pelo phpMyAdmin.

Se o MySQL tiver senha, rode antes (no PowerShell):
```
$env:DB_PASSWORD="sua_senha"
```

Para abrir no celular, ele precisa estar no mesmo Wi-Fi do computador. O endereço aparece no terminal quando o sistema inicia, algo como `http://192.168.0.15:5000`.

## Hospedagem (versão online)

A versão online usa três serviços, todos no plano gratuito, sem cartão de crédito:

| Serviço | Para que serve |
|---|---|
| [Render](https://render.com) | Roda o sistema e dá o endereço atlas-if.onrender.com. Atualiza sozinho a cada envio para o GitHub |
| [TiDB Cloud](https://tidbcloud.com) | Guarda o banco de dados (plano Starter, região N. Virginia). É compatível com MySQL |
| [Brevo](https://www.brevo.com) | Envia o código de recuperação de senha por e-mail (até 300 e-mails por dia no plano gratuito) |

O Render gratuito bloqueia o envio de e-mail pelo jeito comum (SMTP), por isso o e-mail sai pelo Brevo.

**Configuração no Render**

| Campo | Valor |
|---|---|
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn wsgi:app` |
| Instance Type | Free |

O arquivo `wsgi.py` liga o sistema no servidor e cria as tabelas no banco na primeira vez.

**Variáveis de ambiente** (Render → Environment). As senhas ficam só lá, nunca no código:

| Variável | O que é |
|---|---|
| `DB_HOST` | endereço do banco no TiDB |
| `DB_PORT` | `4000` |
| `DB_USER` | usuário do banco no TiDB (com o prefixo antes do `.root`) |
| `DB_PASSWORD` | senha do banco no TiDB |
| `DB_NAME` | `atlas_if` |
| `DB_SSL` | `1` (liga a conexão segura que o TiDB exige) |
| `SECRET_KEY` | texto longo e aleatório usado para proteger o login |
| `BREVO_API_KEY` | chave de API do Brevo (começa com `xkeysib-`) |
| `BREVO_REMETENTE` | e-mail cadastrado e confirmado como remetente no Brevo |

No computador nada disso é necessário: sem essas variáveis, o sistema usa o MySQL do XAMPP e mostra o código de recuperação no terminal.

**Como atualizar o site**

1. Faça o ajuste e teste no computador com o XAMPP.
2. No VS Code, em Controle do Código-Fonte: **+**, mensagem, **Commit** e **Sincronizar Alterações**.
3. Em uns 3 minutos o Render publica a versão nova sozinho. Abra o site e aperte Ctrl+F5.

Se uma atualização quebrar o site, no Render vá em **Events** e use **Rollback** na última versão que funcionava.

**Levar os dados do XAMPP para o banco online**

O TiDB não aceita o arquivo do phpMyAdmin inteiro, por causa de como ele cria a numeração automática dos IDs. Por isso o caminho é deixar o sistema criar as tabelas e mandar só os dados:

1. No phpMyAdmin: banco `atlas_if` → Exportar → Personalizado → escolher só **dados** → ligar **Tabela truncada antes do insert** → Exportar.
2. No Prompt de Comando (não no terminal do VS Code), trocando HOST, USUARIO e o nome do arquivo:
   ```
   C:\xampp\mysql\bin\mysql.exe -h HOST -P 4000 -u USUARIO -p --ssl atlas_if < "C:\caminho\atlas_if.sql"
   ```

**Cópia de segurança do banco online** (fazer de vez em quando):
```
C:\xampp\mysql\bin\mysqldump.exe -h HOST -P 4000 -u USUARIO -p --ssl atlas_if > C:\xampp\backup_atlas.sql
```

**Cuidados**

- A chave do Brevo expira se ficar 90 dias sem uso. Se o e-mail parar de chegar, gere outra no Brevo e troque o `BREVO_API_KEY` no Render.
- Como o remetente é um Gmail, o primeiro e-mail pode cair no Spam.
- O botão "Mostrar QR Code" gera o código sozinho com o endereço do site (ou com `URL_PUBLICA`, se estiver definida). O arquivo `QR_Code_ATLAS_IF.svg` serve para imprimir e já aponta para o site online. Para gerar o arquivo de novo: `$env:URL_PUBLICA="https://atlas-if.onrender.com"; python app.py` (com o MySQL do XAMPP ligado).

## Usuários para teste

Esses usuários já vêm cadastrados quando o sistema roda pela primeira vez.

**Servidores do setor**

| Nome | Cargo | Usuário | Senha |
|---|---|---|---|
| Mariana Leal de Moura | Enfermeira (supervisora) | mariana.moura | setorsaude2026 |
| Stefany Moreira | Técnica em Enfermagem | stefany.moreira | setorsaude2026 |
| Débora Laís Castro | Dentista | debora.castro | setorsaude2026 |
| Leonardo Victor da Luz Rocha | Técnico em Saúde Bucal | leonardo.rocha | setorsaude2026 |

Só a Mariana é supervisora, então só ela vê a tela de Usuários. Para ver o odontograma, entre com a Débora ou o Leonardo.

**Alunos**

| Nome | Usuário (matrícula) | Senha |
|---|---|---|
| Danúbia Coelho de Sousa | 2025120IIPI0009 | 19042009 |
| Geovane Moura Gomes | 2025120IIPI0012 | 28012010 |
| Maria Aparecida Coelho de Sousa | 2025120IIPI0032 | 21102009 |
| Sthefany Kailane Lima de Sousa | 2025120IIPI0036 | 20032010 |

A senha do aluno é a data de nascimento sem as barras. Alunos cadastrados depois seguem a mesma regra.

## Primeiro acesso

No primeiro login o sistema pede para criar uma senha nova (mínimo de 6 caracteres, com letra maiúscula, minúscula, número e caractere especial) e para cadastrar um e-mail e um telefone de recuperação. Pode usar qualquer e-mail e telefone para testar, por exemplo `teste@gmail.com` e `(89)99999-9999`.

Depois disso, a senha passa a ser a nova. Se esquecer, a supervisora pode voltar a senha de qualquer pessoa para a inicial (tela de Usuários ou botão "Senha" na tela de Alunos), ou dá para rodar `python resetar_senha.py mariana.moura`.

Sem configurar um e-mail de envio, o código de recuperação de senha aparece no terminal. Isso serve para testar. Na versão online, o código chega no e-mail de recuperação cadastrado pela pessoa (veja a seção "Hospedagem").

## Estrutura das pastas

```
app.py                      arquivo que roda o sistema no computador
wsgi.py                     arquivo que roda o sistema no Render (com o Gunicorn)
nucleo.py                   configuração, banco de dados e controle de acesso
rotas_acesso.py             login, senhas, alunos e usuários
rotas_agendamento.py        agendamento e painel do profissional
rotas_atendimento.py        atendimento, histórico e declaração
rotas_odonto_materiais.py   odontograma e materiais
seguranca.py                regras de senha e envio do código (e-mail pelo Brevo ou SMTP)
modelos.py                  ORM (tabela de estoque como classe Python)
calendario.py               feriados e dias sem atendimento
schema.sql                  tabelas do banco
requirements.txt            bibliotecas do Python
templates/                  páginas HTML
static/                     CSS, JavaScript e imagens
```