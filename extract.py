#!/usr/bin/env python3
"""
Extrai da API da Hotscool (api.hotscool.com) o progresso da turma e grava history/dump_<lang>_<AAAA-MM-DD>.json.

Uso:  HOTSCOOL_KEY_ES=<chave> python3 extract.py [--lang es]
      (ou deixe a chave em ../00_Chaves_API/chave_api_es.txt; esse arquivo nunca sai de lá)

Só funciona onde api.hotscool.com é alcançável. No ambiente em nuvem do Claude isso depende de
liberar o domínio na política de rede da organização (Admin → Capabilities). Enquanto não liberar,
usar extract.js pelo navegador interno do app (ver ROTINA.md).

Quem entra no dump: quem está nas trilhas do config, tem cargo de Especialistas/Liderança
(grafias das duas escolas), está matriculado num curso desses programas, ou está em `incluir`.
O roster do relatório não é mais uma lista no config: `roster.py` decide, a partir deste dump,
quem aparece no dashboard. O resto segue para os extras do consolidado.
Também grava, quando a API manda: turma de cada matrícula (`tu`), estado do aluno (`st`) e o
acesso ao curso (`acc`, de GET students/course/access). É daí que o roster exclui bloqueado/inativo.
Privacidade: do cadastro só saem id, código, nome, e-mail, datas de cadastro/login, unidade, cargo,
trilhas, cursos, turmas, estado de acesso e progresso. CPF, telefone, endereço e nascimento nunca entram.
"""
import json, os, sys, pathlib, datetime, urllib.request, urllib.error, concurrent.futures as cf
from roster import no_cohort, sinais

BASE = pathlib.Path(__file__).parent
LANG = sys.argv[sys.argv.index('--lang') + 1] if '--lang' in sys.argv else 'es'
cfg = json.loads((BASE / f'config_{LANG}.json').read_text(encoding='utf-8'))
key = os.environ.get(f'HOTSCOOL_KEY_{LANG.upper()}') or (BASE.parent / '00_Chaves_API' / f'chave_api_{LANG}.txt').read_text().strip()
API = 'https://api.hotscool.com/v1/'

def get(path):
    req = urllib.request.Request(API + path, headers={'x-access-token': key})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))

def get_all(prefix):
    out, p = [], 0
    while True:
        try:
            d = get(f'{prefix}{p}')
        except urllib.error.HTTPError as e:
            if e.code == 404 and p > 0: break  # a API responde 404 na página além da última (total múltiplo de 25)
            raise
        if not isinstance(d, list) or not d: break
        out += d
        if len(d) < 25: break
        p += 1
    return out

def arr(x): return x if isinstance(x, list) else (list(x.values()) if isinstance(x, dict) else [])

courses = get_all('courses/all/')
students = get_all('students/3/all/')
cohort = [s for s in students if no_cohort(s, cfg)]
course_ids = [c['id'] for c in courses]
prog_courses = {c for t in cfg['trilhas'].values() for c in t['cursos']}

def one(s):
    cat = s.get('categorizacao') or {}; c, cert = {}, {}
    for cid in course_ids:
        try:
            rc = (get(f'students/{s["id"]}/report/course/{cid}') or {}).get('relatorio_curso') or {}
        except urllib.error.HTTPError:
            continue
        pv = int(str(rc.get('percentual_visto') or '0').rstrip('%') or 0); done = bool(rc.get('curso_concluido'))
        if pv or done:
            c[str(cid)] = 100 if done else pv
            if done and rc.get('certificado'): cert[str(cid)] = (rc['certificado'][0].get('data') or '')[:10]
    acc = {}
    for x in arr(s.get('cursos_matriculados')):
        cid = x.get('id_curso') if isinstance(x, dict) else None
        if cid not in prog_courses:
            continue
        try:
            d = get(f'students/course/access/{s["id"]}/{cid}')
        except urllib.error.HTTPError:
            continue
        if isinstance(d, dict) and (d.get('status') is not None or d.get('descricao')):
            acc[str(cid)] = {'s': d.get('status'), 'd': (d.get('descricao') or '')[:120]}
    ficha = sinais(s)
    row = {'id': s['id'], 'code': s.get('codigo_externo') or '', 'n': ficha['n'], 'em': ficha['em'],
            'cad': ficha['cad'], 'l': (s.get('ultimo_login') or '')[:10],
            'u': (cat.get('nome_unidade') or '').strip(), 'r': ficha['r'],
            't': ficha['t'], 'enr': ficha['enr'], 'c': c, 'cert': cert}
    if ficha.get('tu'): row['tu'] = ficha['tu']
    if ficha.get('st'): row['st'] = ficha['st']
    if acc: row['acc'] = acc
    return row

with cf.ThreadPoolExecutor(6) as ex:
    rows = list(ex.map(one, cohort))

ts = datetime.datetime.now(datetime.timezone.utc)
dump = {'ts': ts.strftime('%Y-%m-%dT%H:%M:%SZ'), 'escola': cfg['escola'], 'idioma': LANG,
        'courses': [[c['id'], c['nome'].strip(), (c.get('categoria') or '').strip()] for c in courses], 'rows': rows}
out = BASE / 'history' / f'dump_{LANG}_{ts.strftime("%Y-%m-%d")}.json'
out.write_text(json.dumps(dump, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print(f'{out.name}: {len(rows)} alunos de {len(students)} cadastrados; {len(courses)} cursos')
