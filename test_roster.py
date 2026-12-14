#!/usr/bin/env python3
"""Regras do roster (sem API) e a diferença contra o roster do commit 7b1014e, lida do dump de 30/11/2026."""
import json, pathlib, subprocess, unittest
import roster

BASE = pathlib.Path(__file__).parent
REV = '7b1014e'

def cfg_minimo():
    return {
        'inicio_turma': '2026-09-18',
        'excluir_dominios': ['leandealers.com', 'hotscool.com'],
        'trilhas': {
            'expertos': {'nome': 'Expertos Lean 2026', 'nome_curto': 'Expertos Lean', 'id_trilha': 1298, 'cursos': [24185, 24475]},
            'liderazgo': {'nome': 'Liderazgo Lean', 'nome_curto': 'Liderazgo Lean', 'id_trilha': 622, 'cursos': [25023]},
        },
        'dealers': {
            'rieder': {'nome': 'Rieder', 'dominios': ['rieder.com.py']},
            'cdm': {'nome': 'CDM', 'dominios': ['cdm.com.pa', 'cdm.co.cr']},
        },
        'incluir': [], 'excluir': [], 'notas': [],
    }

def pessoa(email, **kw):
    base = {'em': email, 'n': kw.get('n', 'Nome'), 'cad': kw.get('cad', '2026-09-18'),
            'r': kw.get('r', 'Especialistas Lean'), 't': kw.get('t', []), 'enr': kw.get('enr', [])}
    for k in ('tu', 'st', 'acc', 'c'):
        if k in kw:
            base[k] = kw[k]
    return base

class Regras(unittest.TestCase):
    def test_mapa_do_roster_bate_com_os_dominios_do_config(self):
        """O mapa domínio→dealer foi montado a partir do roster de 7b1014e e está em dealers.dominios."""
        for lang in ('es', 'pt'):
            antigo = json.loads(subprocess.check_output(['git', 'show', f'{REV}:config_{lang}.json'], cwd=BASE))
            atual = json.loads((BASE / f'config_{lang}.json').read_text(encoding='utf-8'))
            self.assertEqual(roster.mapa_de_roster(antigo['roster']), roster.mapa_dominios(atual))
            self.assertNotIn('roster', atual)
            self.assertTrue(atual['excluir'])
        es = json.loads((BASE / 'config_es.json').read_text(encoding='utf-8'))
        pt = json.loads((BASE / 'config_pt.json').read_text(encoding='utf-8'))
        self.assertEqual(
            [(i['email'], i['dealer'], i['programa']) for i in es['incluir']],
            [
                ('wquiros@cdm.co.cr', 'cdm', 'expertos'),
                ('xacevedo@cdm.com.pa', 'cdm', 'expertos'),
                ('lcordero@cdm.co.cr', 'cdm', 'liderazgo'),
                ('hvictor@cdm.co.cr', 'cdm', 'liderazgo'),
                ('gcalvo@cdm.co.cr', 'cdm', 'liderazgo'),
                ('rmorales@cdm.co.cr', 'cdm', 'liderazgo'),
                ('ramon.bello@ascendum.mx', 'ascendum', 'expertos'),
                ('rodrigo.miranda@rieder.com.py', 'rieder', 'liderazgo'),
            ])
        self.assertEqual(
            [(i['email'], i['dealer'], i['programa']) for i in pt['incluir']],
            [
                ('wellington.santos@gotemburgo.com.br', 'gotemburgo', 'lideranca'),
                ('jennifer.santos@gotemburgo.com.br', 'gotemburgo', 'lideranca'),
                ('lfrancisco@nors.com', 'nors', 'especialistas'),
                ('ecleson.silva@gotemburgo.com.br', 'gotemburgo', 'lideranca'),
                ('ivone.timm@gotemburgo.com.br', 'gotemburgo', 'lideranca'),
                ('marcelo.gomes@gotemburgo.com.br', 'gotemburgo', 'lideranca'),
                ('osmario.laureano@gotemburgo.com.br', 'gotemburgo', 'lideranca'),
                ('raffael.santos@gotemburgo.com.br', 'gotemburgo', 'lideranca'),
            ])

    def test_trilha_e_dominio(self):
        cfg = cfg_minimo()
        got = roster.montar_roster(cfg, [pessoa('ruth.salina@rieder.com.py', n='Ruth Salina', t=[1298])])
        self.assertEqual([(p['dealer'], p['programa'], p['email']) for p in got], [('rieder', 'expertos', 'ruth.salina@rieder.com.py')])

    def test_lider_na_trilha_de_expertos_entra_so_na_lideranca(self):
        cfg = cfg_minimo()
        row = pessoa('jpineda@cdm.com.pa', r='Lidenrança Lean', t=[1298], enr=[25023, 24185])
        self.assertEqual(roster.programa_do_relatorio(roster.programas_matriculados(row, cfg)), ['liderazgo'])

    def test_cadastro_anterior_sem_trilha_fica_de_fora(self):
        cfg = cfg_minimo()
        row = pessoa('lcordero@cdm.co.cr', cad='2025-02-14', r='Asistente Ventas', enr=[25023])
        self.assertEqual(roster.programas_matriculados(row, cfg), [])

    def test_curso_cargo_e_data_contam_sem_trilha(self):
        cfg = cfg_minimo()
        row = pessoa('kbolanos@cdm.com.pa', n='Katherina', cad='2026-10-16', r='Lidenrança Lean', enr=[25023])
        got = roster.montar_roster(cfg, [row])
        self.assertEqual(got[0]['programa'], 'liderazgo')

    def test_turma_2026_no_nome(self):
        cfg = cfg_minimo()
        row = pessoa('wellington.santos@gotemburgo.com.br', cad='2025-05-05', r='Liderança Lean', enr=[25023],
                     tu=[[25023, 9, 'Liderazgo Lean 2026']])
        # domínio gotemburgo não está neste config mínimo: a turma casa, o dealer não
        self.assertIn('liderazgo', roster.programas_matriculados(row, cfg))
        self.assertEqual(roster.montar_roster(cfg, [row]), [])

    def test_bloqueado_e_inativo(self):
        cfg = cfg_minimo()
        vivo = pessoa('ruth.salina@rieder.com.py', t=[1298])
        self.assertFalse(roster.bloqueado_ou_inativo(vivo))
        for marca in (
            {'st': {'status': 2}},
            {'st': {'ativo': 0}},
            {'st': {'bloqueado': True}},
            {'st': {'situacao': 'inativo'}},
            {'acc': {'24185': {'s': 'bloqueado', 'd': ''}, '24475': {'s': 2, 'd': 'acesso bloqueado'}}},
        ):
            row = pessoa('ruth.salina@rieder.com.py', t=[1298], **marca)
            self.assertEqual(roster.montar_roster(cfg, [row]), [], marca)
        # um curso bloqueado e outro ativo não tira a pessoa
        misto = pessoa('ruth.salina@rieder.com.py', t=[1298], acc={'24185': {'s': 'ativo', 'd': ''}, '24475': {'s': 'bloqueado', 'd': ''}})
        self.assertEqual(len(roster.montar_roster(cfg, [misto])), 1)
        # curso concluído com acesso fechado (Bloqueado + 100%) não é aluno inativo
        concluido = pessoa('ruth.salina@rieder.com.py', t=[1298], c={'24185': 100, '24475': 100},
                           acc={'24185': {'s': 2, 'd': 'Bloqueado'}, '24475': {'s': 2, 'd': 'Bloqueado'}})
        self.assertFalse(roster.bloqueado_ou_inativo(concluido))
        self.assertEqual(len(roster.montar_roster(cfg, [concluido])), 1)
        # acesso bloqueado sem conclusão continua de fora
        aberto = pessoa('ruth.salina@rieder.com.py', t=[1298], c={'24185': 40, '24475': 100},
                        acc={'24185': {'s': 2, 'd': 'Bloqueado'}, '24475': {'s': 2, 'd': 'Bloqueado'}})
        self.assertTrue(roster.bloqueado_ou_inativo(aberto))
        self.assertEqual(roster.montar_roster(cfg, [aberto]), [])

    def test_excluir_dominios(self):
        cfg = cfg_minimo()
        row = pessoa('sandro.bueno@leandealers.com', t=[1298])
        self.assertEqual(roster.montar_roster(cfg, [row]), [])

    def test_incluir_de_gmail_e_excluir_manual(self):
        cfg = cfg_minimo()
        cfg['incluir'] = [{'email': 'ana@gmail.com', 'nome': 'Ana', 'dealer': 'rieder', 'programa': 'expertos', 'nota': 'e-mail pessoal'}]
        # sem ficha: entra (a exceção diz o programa)
        so_lista = roster.montar_roster(cfg, [])
        self.assertEqual(so_lista[0]['email'], 'ana@gmail.com')
        self.assertEqual(so_lista[0]['nota'], 'e-mail pessoal')
        # ficha sem a matrícula automática: o incluir ainda coloca, com o programa declarado
        fora = pessoa('ana@gmail.com', n='Ana', enr=[], t=[], cad='2025-02-14', r='Asistente Ventas')
        got = roster.montar_roster(cfg, [fora])
        self.assertEqual([(p['email'], p['programa'], p['dealer']) for p in got], [('ana@gmail.com', 'expertos', 'rieder')])
        # ficha matriculada: entra, com o nome da plataforma
        dentro = pessoa('ana@gmail.com', n='Ana Plataforma', t=[1298])
        got = roster.montar_roster(cfg, [dentro])
        self.assertEqual(got[0]['nome'], 'Ana Plataforma')
        # incluir explícito vale mesmo com status de aluno bloqueado e sem trilha
        bloqueada = pessoa('ana@gmail.com', n='Ana', t=[], st={'status': 2}, cad='2025-02-14', r='Asistente Ventas')
        got = roster.montar_roster(cfg, [bloqueada])
        self.assertEqual([(p['email'], p['programa']) for p in got], [('ana@gmail.com', 'expertos')])
        cfg['excluir'] = [{'email': 'ana@gmail.com', 'nota': 'saiu'}]
        self.assertEqual(roster.montar_roster(cfg, [dentro]), [])

    def test_incluir_nao_duplica_quem_a_regra_ja_poe(self):
        cfg = cfg_minimo()
        cfg['incluir'] = [{'email': 'Ruth.Salina@rieder.com.py', 'nome': 'Outro nome', 'dealer': 'rieder', 'programa': 'expertos', 'nota': 'da exceção'}]
        row = pessoa('ruth.salina@rieder.com.py', n='Ruth Salina', t=[1298])
        got = roster.montar_roster(cfg, [row])
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]['email'], 'ruth.salina@rieder.com.py')
        self.assertEqual(got[0]['nome'], 'Ruth Salina')
        self.assertEqual(got[0]['programa'], 'expertos')
        self.assertEqual(got[0]['nota'], 'da exceção')

    def test_nota_acompanha_quem_fica(self):
        cfg = cfg_minimo()
        cfg['notas'] = [{'email': 'ruth.salina@rieder.com.py', 'nome': 'Ruth', 'nota': 'contexto'}]
        got = roster.montar_roster(cfg, [pessoa('ruth.salina@rieder.com.py', t=[1298])])
        self.assertEqual(got[0]['nota'], 'contexto')

    def test_coorte_da_extracao_nao_depende_de_lista(self):
        cfg = cfg_minimo()
        aluno = {'email': 'novo@rieder.com.py', 'nome': 'Novo', 'categorizacao': {'nome_cargo': 'Outro'},
                 'trilhas': [], 'cursos_matriculados': [{'id_curso': 24185, 'id_turma': 3, 'turma': 'Expertos Lean 2026'}]}
        self.assertTrue(roster.no_cohort(aluno, cfg))
        ficha = roster.sinais(aluno)
        self.assertEqual(ficha['tu'], [[24185, 3, 'Expertos Lean 2026']])
        self.assertNotIn('cpf', ficha)


class ComparacaoDump(unittest.TestCase):
    """Diferença contra o roster de 7b1014e, calculada nos dumps de 30/11/2026 guardados no repositório."""

    @classmethod
    def setUpClass(cls):
        cls.dif = {}
        for lang in ('es', 'pt'):
            cfg = json.loads((BASE / f'config_{lang}.json').read_text(encoding='utf-8'))
            dump = json.loads((BASE / 'history' / f'dump_{lang}_2026-11-30.json').read_text(encoding='utf-8'))
            base = json.loads(subprocess.check_output(['git', 'show', f'{REV}:config_{lang}.json'], cwd=BASE))['roster']
            novo = roster.montar_roster(cfg, dump['rows'])
            cls.dif[lang] = (base, novo, roster.comparar(base, novo))

    def _mov(self, lang):
        base, novo, grupos = self.dif[lang]
        add, drop = set(), set()
        for (dealer, prog), g in grupos.items():
            add |= {(dealer, prog, p['email']) for p in g['added']}
            drop |= {(dealer, prog, p['email']) for p in g['dropped']}
        return base, novo, add, drop

    def test_totais_e_recortes_citados(self):
        es_b, es_n, _, _ = self._mov('es')
        pt_b, pt_n, _, _ = self._mov('pt')
        self.assertEqual(len(es_b), 61)
        self.assertEqual(len(pt_b), 63)
        self.assertEqual(len(es_n), 61)
        self.assertEqual(len(pt_n), 70)
        def n(pessoas, dealer, prog):
            return sum(1 for p in pessoas if p['dealer'] == dealer and p['programa'] == prog)
        self.assertEqual(n(es_b, 'rieder', 'expertos'), 9)
        self.assertEqual(n(es_n, 'rieder', 'expertos'), 9)
        self.assertEqual(n(pt_b, 'gotemburgo', 'especialistas'), 9)
        self.assertEqual(n(pt_n, 'gotemburgo', 'especialistas'), 9)
        self.assertEqual(n(pt_b, 'gotemburgo', 'lideranca'), 5)
        self.assertEqual(n(pt_n, 'gotemburgo', 'lideranca'), 10)
        self.assertEqual(n(pt_b, 'nors', 'especialistas'), 19)
        self.assertEqual(n(pt_n, 'nors', 'especialistas'), 21)

    def test_quem_entra_e_quem_sai(self):
        _, _, add, drop = self._mov('es')
        self.assertEqual(add, {
            ('cdm', 'expertos', 'ragonzalez@cdm.com.pa'),
        })
        self.assertEqual(drop, {
            ('cdm', 'expertos', 'rgonzalez@cdm.com.pa'),
        })
        _, _, add, drop = self._mov('pt')
        self.assertEqual(add, {
            ('nors', 'especialistas', 'gximenes@nors.com'),
            ('nors', 'especialistas', 'lmartins@nors.com'),
            ('dinamica', 'especialistas', 'gestaoestoque@dinamicaequip.com.br'),
            ('dinamica', 'lideranca', 'dermesson@dinamicaequip.com.br'),
            ('gotemburgo', 'lideranca', 'ecleson.silva@gotemburgo.com.br'),
            ('gotemburgo', 'lideranca', 'ivone.timm@gotemburgo.com.br'),
            ('gotemburgo', 'lideranca', 'marcelo.gomes@gotemburgo.com.br'),
            ('gotemburgo', 'lideranca', 'osmario.laureano@gotemburgo.com.br'),
            ('gotemburgo', 'lideranca', 'raffael.santos@gotemburgo.com.br'),
        })
        self.assertEqual(drop, {
            ('nors', 'lideranca', 'lmartins@nors.com'),
            ('dinamica', 'lideranca', 'demersson@dinamicaequip.com.br'),
        })


class Rodada20261207(unittest.TestCase):
    """Dump de 07/12/2026: curso concluído volta com acesso Bloqueado e a trilha vem vazia."""

    def test_marcelo_jorge_e_wellington(self):
        cfg = json.loads((BASE / 'config_pt.json').read_text(encoding='utf-8'))
        dump = json.loads((BASE / 'history' / 'dump_pt_2026-12-07.json').read_text(encoding='utf-8'))
        es = json.loads((BASE / 'config_es.json').read_text(encoding='utf-8'))
        dump_es = json.loads((BASE / 'history' / 'dump_es_2026-12-07.json').read_text(encoding='utf-8'))
        pt = roster.montar_roster(cfg, dump['rows'])
        espanhol = roster.montar_roster(es, dump_es['rows'])
        def n(pessoas, dealer, prog):
            return sum(1 for p in pessoas if p['dealer'] == dealer and p['programa'] == prog)
        self.assertEqual(len(espanhol), 61)
        self.assertEqual(len(pt), 70)
        self.assertEqual(n(pt, 'gotemburgo', 'lideranca'), 10)
        self.assertEqual(n(pt, 'nors', 'lideranca'), 6)
        por = {(p['email'], p['programa']) for p in pt}
        self.assertIn(('wellington.santos@gotemburgo.com.br', 'lideranca'), por)
        self.assertIn(('marcelo.silveira@gotemburgo.com.br', 'lideranca'), por)
        self.assertIn(('jobarros@nors.com', 'lideranca'), por)
        self.assertEqual(sum(1 for p in pt if p['email'] == 'marcelo.silveira@gotemburgo.com.br'), 1)
        # turma 2025 concluída e bloqueada: o Ecleson entra por incluir (reativado, pedido do Sandro em 14/12/2026)
        antigo = next(r for r in dump['rows'] if r['em'] == 'ecleson.silva@gotemburgo.com.br')
        self.assertTrue(roster.bloqueado_ou_inativo(antigo))
        self.assertIn(('ecleson.silva@gotemburgo.com.br', 'lideranca'), por)
        # reativações da Gotemburgo pedidas pelo Sandro em 14/12/2026
        for em in ('ivone.timm', 'marcelo.gomes', 'osmario.laureano', 'raffael.santos'):
            self.assertIn((em + '@gotemburgo.com.br', 'lideranca'), por)

if __name__ == '__main__':
    unittest.main()
