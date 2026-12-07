#!/usr/bin/env python3
"""
Roster dos relatórios semanais, lido da extração da Hotscool.

Quem entra no relatório de um dealer:
1. Está matriculado num programa VCE 2026 que o config cobre (chaves de `trilhas`:
   expertos, liderazgo, especialistas, lideranca). A matrícula é a trilha do programa
   (`id_trilha`, o mesmo critério da extração), uma turma de curso cujo nome identifica
   o programa em 2026, ou — quando a ficha não traz a trilha, o que a API não deixa
   atribuir — matrícula num curso do programa com cadastro a partir de `inicio_turma`
   e cargo do programa.
2. O domínio do e-mail cai no mapa domínio → dealer (`dealers.*.dominios`, montado
   a partir do roster que estava no config).
3. Não está bloqueado nem inativo. Dumps antigos não trazem esse campo: sem `st`/`acc`
   a pessoa não é tratada como bloqueada.
4. O domínio não está em `excluir_dominios`.

`incluir` coloca, com dealer e programa declarados, quem o domínio não consegue
atribuir (e-mail pessoal) e quem fica por decisão mesmo sem a matrícula automática
da turma 2026. `excluir` tira alguém à mão. Quem está na trilha de especialistas/expertos
e também na de liderança entra só na liderança; o avanço da outra trilha continua na
coluna à parte do dashboard.

Uso: python3 roster.py --lang es [--baseline 7b1014e]
"""
import json, sys, pathlib, unicodedata, subprocess

BASE = pathlib.Path(__file__).parent

CARGOS_LIDER = ('lideranca lean', 'liderazgo lean', 'lidenranca lean')
CARGOS_ESP = ('especialistas lean', 'expertos lean')
# grafias que a extração já usava para montar a coorte (as duas escolas)
CARGOS_COORTE = CARGOS_LIDER + CARGOS_ESP

BLOQUEIO = ('2', '0', 'bloqueado', 'blocked', 'inativo', 'inactive')


def arr(x):
    return x if isinstance(x, list) else (list(x.values()) if isinstance(x, dict) else [])


def norm(s):
    return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower().strip()


def tipo_programa(pk):
    return 'lid' if str(pk).startswith('lider') else 'esp'


def tipo_cargo(cargo):
    c = norm(cargo)
    if c in CARGOS_LIDER or c.startswith('lideranc') or c.startswith('lideraz') or c.startswith('lidenranc'):
        return 'lid'
    if c in CARGOS_ESP or 'especialista' in c or c.startswith('experto'):
        return 'esp'
    return None


def mapa_de_roster(roster):
    """Domínio → dealer, a partir de uma lista de pessoas (e-mail + dealer).
    Um domínio com dois dealers é erro: o mapa tem de ser unívoco."""
    mapa = {}
    for p in roster:
        dom = p['email'].split('@')[-1].lower().strip()
        dealer = p['dealer']
        if dom in mapa and mapa[dom] != dealer:
            raise ValueError(f'domínio {dom} em dois dealers ({mapa[dom]} e {dealer})')
        mapa[dom] = dealer
    return mapa


def mapa_dominios(cfg):
    """O mapa que o relatório usa. Está em dealers.*.dominios, copiado do roster."""
    mapa = {}
    for dk, d in cfg['dealers'].items():
        for dom in d.get('dominios') or []:
            dom = dom.lower().strip()
            if dom in mapa and mapa[dom] != dk:
                raise ValueError(f'domínio {dom} em dois dealers ({mapa[dom]} e {dk})')
            mapa[dom] = dk
    return mapa


def _ints(xs):
    out = set()
    for x in xs or []:
        try:
            out.add(int(x))
        except (TypeError, ValueError):
            continue
    return out


def turma_2026(nome, pk):
    """A turma (campo da matrícula no curso) é a do programa em 2026."""
    n = norm(nome)
    if '2026' not in n:
        return False
    if tipo_programa(pk) == 'lid':
        return 'lider' in n or 'liden' in n
    return 'especial' in n or 'expert' in n


def programas_matriculados(row, cfg):
    """Programas VCE 2026 em que a ficha mostra matrícula. Pode haver mais de um."""
    trails = _ints(row.get('t'))
    enr = _ints(row.get('enr'))
    cad = (row.get('cad') or '')[:10]
    kind = tipo_cargo(row.get('r'))
    tu = row.get('tu')
    achados = []
    for pk, tr in cfg['trilhas'].items():
        tid = tr.get('id_trilha')
        if tid and int(tid) in trails:
            achados.append(pk)
            continue
        cursos = _ints(tr.get('cursos'))
        if tu:
            for item in tu:
                if not item:
                    continue
                curso = item[0]
                nome = item[2] if len(item) > 2 else ''
                try:
                    curso = int(curso)
                except (TypeError, ValueError):
                    continue
                if curso in cursos and turma_2026(nome, pk):
                    achados.append(pk)
                    break
            if pk in achados:
                continue
        if cursos & enr and cad >= cfg['inicio_turma'] and kind == tipo_programa(pk):
            achados.append(pk)
    return achados


def programa_do_relatorio(programas):
    """Líder que também percorre a trilha de especialistas/expertos entra só na liderança.
    O avanço da outra trilha fica na coluna à parte (regra já usada no dashboard)."""
    if not programas:
        return []
    por_tipo = {}
    for pk in programas:
        por_tipo.setdefault(tipo_programa(pk), pk)
    if 'lid' in por_tipo and 'esp' in por_tipo:
        return [por_tipo['lid']]
    # estável, na ordem das trilhas não importa aqui: um tipo só
    return list(dict.fromkeys(programas))


def _valor_bloqueado(chave, valor):
    if chave == 'ativo':
        if isinstance(valor, str):
            return norm(valor) in ('0', 'inativo', 'inactive', 'false', 'nao')
        return valor in (0, False)
    if chave == 'bloqueado':
        if isinstance(valor, str):
            return norm(valor) not in ('', '0', 'false', 'nao')
        return valor not in (0, False, None, '')
    if chave in ('status', 'situacao', 'acesso'):
        if isinstance(valor, bool):
            return not valor
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            return int(valor) in (0, 2)
        return norm(str(valor)) in BLOQUEIO
    return False


def _acesso_bloqueado(rec):
    if not isinstance(rec, dict):
        rec = {'s': rec}
    s = norm(str(rec.get('s'))) if rec.get('s') is not None else ''
    d = norm(str(rec.get('d') or ''))
    if s in BLOQUEIO:
        return True
    return any(tok in d for tok in ('bloqueado', 'blocked', 'inativo', 'inactive'))


def _pct(row, cid):
    progresso = row.get('c') or {}
    bruto = progresso.get(str(cid), progresso.get(cid))
    try:
        return int(bruto) if bruto is not None else None
    except (TypeError, ValueError):
        return None


def bloqueado_ou_inativo(row):
    """Aluno bloqueado ou inativo na escola.

    O acesso de um curso já em 100% volta 'Bloqueado' quando a Hotscool fecha o curso
    concluído. Isso não tira a pessoa. Tira quando a ficha traz status de aluno (`st`)
    ou quando o acesso bloqueado é de um curso que ela não concluiu.
    """
    if not row:
        return False
    st = row.get('st')
    if isinstance(st, dict):
        for k, v in st.items():
            if _valor_bloqueado(k, v):
                return True
    acc = row.get('acc') or {}
    if not isinstance(acc, dict) or not acc:
        return False
    bloqueio_sem_conclusao = False
    for cid, rec in acc.items():
        if not _acesso_bloqueado(rec):
            return False
        if _pct(row, cid) != 100:
            bloqueio_sem_conclusao = True
    return bloqueio_sem_conclusao


def _lista(cfg, chave):
    return cfg.get(chave) or []


def excluido(email, programa, cfg):
    for item in _lista(cfg, 'excluir'):
        if isinstance(item, str):
            if item.strip().lower() == email:
                return True
            continue
        em = (item.get('email') or '').strip().lower()
        if em != email:
            continue
        prog = item.get('programa')
        if not prog or prog == programa:
            return True
    return False


def _notas(cfg):
    notas = {}
    for item in _lista(cfg, 'notas'):
        em = (item.get('email') or '').strip().lower()
        if em and item.get('nota'):
            notas[em] = item['nota']
    return notas


def _dominio_excluido(email, cfg):
    dom = email.split('@')[-1].lower() if '@' in email else ''
    return dom in {d.lower() for d in cfg.get('excluir_dominios') or []}


def montar_roster(cfg, rows):
    """Lista {email, nome, dealer, programa, nota} na ordem dos dealers e das trilhas."""
    mapa = mapa_dominios(cfg)
    por_email = {}
    for raw in rows or []:
        row = sinais(raw)
        em = (row.get('em') or '').strip().lower()
        if em:
            por_email[em] = row
    notas = _notas(cfg)
    vistos = set()
    pessoas = []

    def acrescentar(email, nome, dealer, programa, nota):
        """Uma pessoa por e-mail e programa. Incluir e a regra automática não geram duas linhas."""
        chave = (email, programa)
        if chave in vistos:
            if nota:
                for p in pessoas:
                    if (p['email'], p['programa']) == chave and not p['nota']:
                        p['nota'] = nota
            return
        if dealer not in cfg['dealers'] or programa not in cfg['trilhas']:
            return
        if _dominio_excluido(email, cfg) or excluido(email, programa, cfg):
            return
        vistos.add(chave)
        pessoas.append({'email': email, 'nome': nome, 'dealer': dealer, 'programa': programa, 'nota': nota or ''})

    for em, row in por_email.items():
        if not em or '@' not in em or bloqueado_ou_inativo(row):
            continue
        if _dominio_excluido(em, cfg):
            continue
        dealer = mapa.get(em.split('@')[-1].lower())
        if not dealer:
            continue
        for pk in programa_do_relatorio(programas_matriculados(row, cfg)):
            if excluido(em, pk, cfg):
                continue
            acrescentar(em, (row.get('n') or '').strip(), dealer, pk, notas.get(em, ''))

    for item in _lista(cfg, 'incluir'):
        em = (item.get('email') or '').strip().lower()
        dealer, programa = item.get('dealer'), item.get('programa')
        if not em or not dealer or not programa:
            continue
        row = por_email.get(em)
        # incluir é decisão explícita: vale com trilha vazia e mesmo se o acesso do curso estiver bloqueado
        nome = ((row.get('n') if row else '') or item.get('nome') or '').strip()
        nota = item.get('nota') or notas.get(em, '')
        acrescentar(em, nome, dealer, programa, nota)

    ordem_d = list(cfg['dealers'])
    ordem_p = list(cfg['trilhas'])
    pessoas.sort(key=lambda p: (ordem_d.index(p['dealer']), ordem_p.index(p['programa']), norm(p['nome']), p['email']))
    return pessoas


def sinais(student):
    """Ficha da API ou linha de dump, nos campos que a regra lê. Sem CPF, telefone ou endereço."""
    if isinstance(student, dict) and 'em' in student and 'email' not in student:
        return student
    student = student or {}
    cat = student.get('categorizacao') or {}
    enr, tu = [], []
    for x in arr(student.get('cursos_matriculados')):
        if not isinstance(x, dict):
            continue
        if x.get('id_curso') is not None:
            enr.append(x.get('id_curso'))
        if x.get('id_turma') or (x.get('turma') or '').strip():
            tu.append([x.get('id_curso'), x.get('id_turma'), (x.get('turma') or '').strip()])
    st = {}
    for k in ('status', 'situacao', 'ativo', 'bloqueado'):
        v = student.get(k)
        if v is not None and not isinstance(v, (dict, list)):
            st[k] = v
    row = {
        'em': (student.get('email') or '').lower().strip(),
        'n': (student.get('nome') or '').strip(),
        'cad': (student.get('data_cadastro') or '')[:10],
        'r': (cat.get('nome_cargo') or '').strip(),
        't': [t.get('id_trilha') for t in arr(student.get('trilhas')) if isinstance(t, dict)],
        'enr': enr,
    }
    if tu:
        row['tu'] = tu
    if st:
        row['st'] = st
    if student.get('acc'):
        row['acc'] = student['acc']
    return row


def no_cohort(student, cfg):
    """Quem a extração precisa gravar para o roster (e para os extras) poder decidir.
    Mais largo que o roster: cargo da escola, trilha do config, curso de um programa, ou incluir."""
    row = sinais(student)
    incluir = {(i.get('email') or '').strip().lower() for i in _lista(cfg, 'incluir')}
    if row['em'] and row['em'] in incluir:
        return True
    trails = {t['id_trilha'] for t in cfg['trilhas'].values() if t.get('id_trilha')}
    if trails.intersection(_ints(row.get('t'))):
        return True
    if norm(row.get('r')) in {norm(c) for c in CARGOS_COORTE}:
        return True
    cursos = set()
    for t in cfg['trilhas'].values():
        cursos |= _ints(t.get('cursos'))
    return bool(cursos.intersection(_ints(row.get('enr'))))


def comparar(baseline, novo):
    """Diferenças por dealer e programa. Cada lado é uma lista de pessoas."""
    def chave(p):
        return (p['dealer'], p['programa'], p['email'].lower())
    bmap = {chave(p): p for p in baseline}
    nmap = {chave(p): p for p in novo}
    grupos = {}
    for k in set(bmap) | set(nmap):
        grupos.setdefault((k[0], k[1]), {'added': [], 'dropped': []})
        if k not in bmap:
            grupos[(k[0], k[1])]['added'].append(nmap[k])
        elif k not in nmap:
            grupos[(k[0], k[1])]['dropped'].append(bmap[k])
    return grupos


def _dump(lang, data=None):
    paths = sorted((BASE / 'history').glob(f'dump_{lang}_*.json'))
    if data:
        paths = [p for p in paths if data in p.name]
    if not paths:
        sys.exit(f'nenhum dump {lang} em history/')
    p = paths[-1]
    return p.name, json.loads(p.read_text(encoding='utf-8'))


def _baseline(rev, lang):
    raw = subprocess.check_output(['git', 'show', f'{rev}:config_{lang}.json'], cwd=BASE)
    return json.loads(raw)['roster']


def relatar(lang, rev='7b1014e', data=None):
    cfg = json.loads((BASE / f'config_{lang}.json').read_text(encoding='utf-8'))
    nome, dump = _dump(lang, data)
    novo = montar_roster(cfg, dump['rows'])
    base = _baseline(rev, lang)
    grupos = comparar(base, novo)
    print(f'\n## {lang.upper()} · dump {nome} · baseline {rev} · roster {len(base)} → {len(novo)}')
    print('  fonte: extração gravada em history/, não uma consulta ao vivo à Hotscool. Estes dumps não trazem st/acc; bloqueado/inativo só sai por excluir ou quando uma extração nova gravar o estado.')
    ordem_d = list(cfg['dealers'])
    ordem_p = list(cfg['trilhas'])
    chaves = sorted(grupos, key=lambda k: (ordem_d.index(k[0]) if k[0] in ordem_d else 99, ordem_p.index(k[1]) if k[1] in ordem_p else 99))
    for dealer, prog in chaves:
        g = grupos[(dealer, prog)]
        nb = sum(1 for p in base if p['dealer'] == dealer and p['programa'] == prog)
        nn = sum(1 for p in novo if p['dealer'] == dealer and p['programa'] == prog)
        if not g['added'] and not g['dropped'] and nb == nn:
            print(f'  {dealer} {prog}: {nb} = {nn}')
            continue
        print(f'  {dealer} {prog}: {nb} → {nn}')
        for p in sorted(g['added'], key=lambda z: z['email']):
            print(f'    + {p["nome"]} <{p["email"]}>')
        for p in sorted(g['dropped'], key=lambda z: z['email']):
            print(f'    - {p["nome"]} <{p["email"]}>')
    return {'lang': lang, 'dump': nome, 'baseline': len(base), 'novo': len(novo), 'grupos': grupos}


def main(argv):
    lang = argv[argv.index('--lang') + 1] if '--lang' in argv else 'es pt'
    rev = argv[argv.index('--baseline') + 1] if '--baseline' in argv else '7b1014e'
    data = argv[argv.index('--date') + 1] if '--date' in argv else None
    langs = lang.split()
    for lg in langs:
        relatar(lg, rev, data)


if __name__ == '__main__':
    main(sys.argv)
