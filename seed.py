#!/usr/bin/env python3
"""
seed.py — popula o banco do Controle Acadêmico com dados fictícios (Faker pt_BR).

Uso (na raiz do projeto, com o .env já configurado como para a API):

    pip install faker
    python seed.py

Tudo é gravado pelas funções existentes em db.py (mesmo padrão da API); os dados
gerados respeitam os CHECK / UNIQUE / TRIGGERS de controle2.sql.

Ordem de execução (respeita as chaves estrangeiras):
    escolas → períodos → matérias → professores → turmas → grade curricular
    → alunos + responsáveis + vínculos + matrículas → avaliações → notas
    → frequências → boletins → boletos

Observações:
  * Cada função de db.py faz commit próprio. Se uma constraint falhar no meio,
    o que já foi inserido permanece; o erro é exibido e o script termina com código 1.
  * Pode ser executado mais de uma vez: matérias e períodos existentes são
    reaproveitados; CPF/CNPJ/INEP repetidos são sorteados de novo.
"""
from __future__ import annotations

import random
import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

import psycopg2
from faker import Faker

import db

# ===========================================================================
# CONFIGURAÇÃO — ajuste as quantidades aqui
# ===========================================================================
ANOS_LETIVOS = (2025, 2026)     # um conjunto de turmas por ano (combina com o filtro do Dashboard)
QTD_ESCOLAS = 3
TURMAS_POR_ESCOLA_ANO = 3       # total de turmas = escolas × anos × este valor
PROFESSORES_POR_ESCOLA = 6
ALUNOS_POR_TURMA = (5, 8)     # Gera de 5 a 8 alunos por turma em vez de até 20     
AVALIACOES_POR_GRADE = 2        # avaliações lançadas por matéria/turma
FREQ_DIAS_POR_TURMA = 4         # dias de chamada por turma
FREQ_GRADES_POR_TURMA = 2       # matérias com chamada lançada em cada turma
BOLETOS_MESES = 6               # mensalidades por aluno em anos passados (fev→); ano corrente vai até o mês seguinte
GERAR_BOLETINS = True

DDD = "86"                      # DDD dos telefones
PREFIXO_CEP = "64"              # 2 primeiros dígitos do CEP (região)
UF_INEP = "22"                  # 2 primeiros dígitos do código INEP (código da UF)
SEMENTE: int | None = None      # defina um inteiro para gerar sempre os mesmos dados

MATERIAS = [                    # (nome, carga horária anual)
    ("Matemática", 160), ("Português", 160), ("História", 80), ("Geografia", 80),
    ("Ciências", 120), ("Inglês", 80), ("Artes", 40), ("Educação Física", 80),
]

# (nome da série, idade esperada no início do ano)
SERIES = [
    ("1º Ano", 6), ("2º Ano", 7), ("3º Ano", 8), ("4º Ano", 9), ("5º Ano", 10),
    ("6º Ano", 11), ("7º Ano", 12), ("8º Ano", 13), ("9º Ano", 14),
    ("1ª Série EM", 15), ("2ª Série EM", 16), ("3ª Série EM", 17),
]

# (início, fim) de cada bimestre, como (mês, dia)
BIMESTRES = [
    ("1º Bimestre", (2, 2), (4, 17)),
    ("2º Bimestre", (4, 27), (7, 10)),
    ("3º Bimestre", (8, 3), (10, 9)),
    ("4º Bimestre", (10, 19), (12, 18)),
]

TIPOS_AVALIACAO = [("Prova", 2.0), ("Trabalho", 1.0), ("Projeto", 1.5),
                   ("Seminario", 1.0), ("Participacao", 0.5)]

HOJE = date.today()
fake = Faker("pt_BR")


# ===========================================================================
# GERADORES DE DOCUMENTOS (Módulo 11 oficial)
# ===========================================================================
def _digito_mod11(digitos: list[int], pesos: list[int]) -> int:
    resto = sum(d * p for d, p in zip(digitos, pesos)) % 11
    return 0 if resto < 2 else 11 - resto


def gerar_cpf() -> str:
    """CPF válido (11 dígitos, sem máscara e sem todos os dígitos iguais)."""
    while True:
        base = [random.randint(0, 9) for _ in range(9)]
        if len(set(base)) > 1:
            break
    d1 = _digito_mod11(base, list(range(10, 1, -1)))
    d2 = _digito_mod11(base + [d1], list(range(11, 1, -1)))
    return "".join(map(str, base + [d1, d2]))


def gerar_cnpj() -> str:
    """CNPJ válido (14 dígitos): 8 aleatórios + filial 0001 + 2 DVs (pesos 5…2 e 6…2)."""
    while True:
        base = [random.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
        if len(set(base)) > 1:
            break
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6] + pesos1
    d1 = _digito_mod11(base, pesos1)
    d2 = _digito_mod11(base + [d1], pesos2)
    return "".join(map(str, base + [d1, d2]))


def validar_cpf(cpf: str) -> bool:
    d = [int(c) for c in cpf]
    return (len(d) == 11 and len(set(d)) > 1
            and d[9] == _digito_mod11(d[:9], list(range(10, 1, -1)))
            and d[10] == _digito_mod11(d[:10], list(range(11, 1, -1))))


def validar_cnpj(cnpj: str) -> bool:
    d = [int(c) for c in cnpj]
    p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return (len(d) == 14 and d[12] == _digito_mod11(d[:12], p1)
            and d[13] == _digito_mod11(d[:13], [6] + p1))


def gerar_inep() -> str:
    return UF_INEP + "".join(str(random.randint(0, 9)) for _ in range(6))


def gerar_cep() -> str:
    return PREFIXO_CEP + "".join(str(random.randint(0, 9)) for _ in range(6))


def gerar_celular() -> str:
    return f"{DDD}9{random.randint(0, 99999999):08d}"       # 11 dígitos


def gerar_fixo() -> str:
    return f"{DDD}{random.choice('23')}{random.randint(0, 9999999):07d}"   # 10 dígitos


def endereco() -> str:
    return re.sub(r"\s+", " ", fake.address().replace("\n", " - "))[:200]


def email_de(nome: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", nome.lower()).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", ".", sem_acento).strip(".")
    dominio = random.choice(["gmail.com", "outlook.com", "yahoo.com.br"])
    return f"{base[:60]}{random.randint(1, 999)}@{dominio}"


# ===========================================================================
# UTILIDADES
# ===========================================================================
def tentar(gerar_e_inserir, tentativas: int = 8):
    """Executa `gerar_e_inserir()`; se violar UNIQUE (ex.: CPF repetido), sorteia de novo."""
    for i in range(tentativas):
        try:
            return gerar_e_inserir()
        except psycopg2.errors.UniqueViolation:
            if i == tentativas - 1:
                raise


def titulo(texto: str) -> None:
    print(f"\n▶ {texto}")


def dias_uteis(inicio: date, fim: date) -> list[date]:
    n = (fim - inicio).days
    return [inicio + timedelta(days=i) for i in range(n + 1) if (inicio + timedelta(days=i)).weekday() < 5]


def media_ponderada(itens: list[tuple[float, float]]) -> float:
    return sum(v * p for v, p in itens) / sum(p for _, p in itens)


@dataclass
class TurmaSeed:
    id: int
    escola_id: int
    ano: int
    serie: str
    capacidade: int
    grades: list[dict]
    alunos_ativos: list[int]           # ids de alunos com matrícula Ativa/Concluída (recebem notas)


# ===========================================================================
# ETAPAS
# ===========================================================================
def seed_escolas() -> list[dict]:
    titulo(f"Escolas ({QTD_ESCOLAS})")
    escolas = []
    prefixos = ["Escola Municipal", "Colégio Estadual", "Instituto", "Escola", "Colégio"]
    redes = ["Estadual", "Municipal", "Privada"]
    for i in range(QTD_ESCOLAS):
        def inserir():
            nome = f"{random.choice(prefixos)} {fake.last_name()} {fake.last_name()}"[:150]
            return db.inserir_escola(
                nome=nome, codigo_inep=gerar_inep(), cnpj=gerar_cnpj(), endereco=endereco(),
                telefone=gerar_fixo(), email=email_de(f"contato {nome}"),
                rede_ensino=redes[i % len(redes)],
            )
        escola = tentar(inserir)
        escolas.append(escola)
        print(f"  ✓ {escola['nome_escola']}  (INEP {escola['codigo_inep']}, CNPJ {escola['cnpj']})")
    return escolas


def seed_periodos() -> dict[int, list[dict]]:
    titulo(f"Períodos ({len(ANOS_LETIVOS)} anos × {len(BIMESTRES)} bimestres)")
    existentes = {(p["ano"], p["nome_periodo"]): p for p in db.listar_periodos()}
    por_ano: dict[int, list[dict]] = {}
    novos = 0
    for ano in ANOS_LETIVOS:
        lista = []
        for nome, (mi, di), (mf, df) in BIMESTRES:
            p = existentes.get((ano, nome))
            if p is None:
                fim = date(ano, mf, df)
                p = db.inserir_periodo(ano, nome, date(ano, mi, di), fim,
                                       "Encerrado" if fim < HOJE else "Ativo")
                novos += 1
            lista.append(p)
        por_ano[ano] = lista
    print(f"  ✓ {novos} criado(s); os já existentes foram reaproveitados")
    return por_ano


def seed_materias() -> list[dict]:
    titulo(f"Matérias ({len(MATERIAS)})")
    existentes = {m["nome_materia"]: m for m in db.listar_materias()}
    resultado = []
    for nome, carga in MATERIAS:
        resultado.append(existentes.get(nome) or db.inserir_materia(nome, carga))
    print("  ✓ " + ", ".join(m["nome_materia"] for m in resultado))
    return resultado


def seed_professores(escolas: list[dict]) -> dict[int, list[dict]]:
    titulo(f"Professores ({PROFESSORES_POR_ESCOLA} por escola)")
    por_escola: dict[int, list[dict]] = {}
    for escola in escolas:
        lista = []
        for k in range(PROFESSORES_POR_ESCOLA):
            def inserir():
                nome = fake.name()
                return db.inserir_professor(
                    nome=nome, cpf=gerar_cpf(), telefone=gerar_celular(), email=email_de(nome),
                    cep=gerar_cep(), endereco=endereco(),
                    situacao="Inativo" if k == PROFESSORES_POR_ESCOLA - 1 and random.random() < 0.5 else "Ativo",
                    escola_id=escola["id_escola"],
                )
            lista.append(tentar(inserir))
        por_escola[escola["id_escola"]] = lista
        print(f"  ✓ {len(lista)} em {escola['nome_escola']}")
    return por_escola


def seed_turmas_e_grades(escolas, materias, professores) -> list[TurmaSeed]:
    total = len(escolas) * len(ANOS_LETIVOS) * TURMAS_POR_ESCOLA_ANO
    titulo(f"Turmas e grade curricular ({total} turmas)")
    turmas: list[TurmaSeed] = []
    for escola in escolas:
        ativos = [p for p in professores[escola["id_escola"]] if p["situacao"] == "Ativo"]
        for ano in ANOS_LETIVOS:
            series = random.sample(SERIES, k=min(TURMAS_POR_ESCOLA_ANO, len(SERIES)))
            for serie, _idade in series:
                turno = random.choices(["Manha", "Tarde", "Noite", "Integral"], weights=[45, 30, 10, 15])[0]
                capacidade = random.choice([25, 30, 35, 40])
                turma = db.inserir_turma(f"{serie.split()[0]} A", serie, turno, capacidade,
                                         escola["id_escola"], ano)
                # uq_turma_materia: cada matéria entra uma única vez por turma
                grades = [
                    db.inserir_grade(turma["id_turma"], m["id_materia"],
                                     random.choice(ativos)["id_professor"],
                                     random.choice([2, 3, 4]))
                    for m in materias
                ]
                turmas.append(TurmaSeed(turma["id_turma"], escola["id_escola"], ano, serie,
                                        capacidade, grades, []))
        print(f"  ✓ {escola['nome_escola']}")
    return turmas


def seed_pessoas(turmas: list[TurmaSeed]) -> dict[int, date]:
    """Alunos, responsáveis, vínculos e matrículas. Devolve {aluno_id: data_matricula}."""
    titulo("Alunos, responsáveis, vínculos e matrículas")
    with db.cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(id_aluno), 0) AS m FROM aluno")
        contador = cur.fetchone()["m"]

    idade_da_serie = dict(SERIES)
    pool_responsaveis: list[dict] = []
    data_matricula: dict[int, date] = {}
    total_alunos = total_resp = 0

    for t in turmas:
        qtd = min(random.randint(*ALUNOS_POR_TURMA), t.capacidade)
        for _ in range(qtd):
            contador += 1
            # Situação da matrícula (a do aluno acompanha, para o dado ficar coerente).
            sit_mat = random.choices(["Ativa", "Concluida", "Cancelada", "Transferida"],
                                     weights=[84, 6, 5, 5])[0]
            sit_aluno = {"Ativa": "Ativo", "Concluida": "Ativo",
                         "Cancelada": "Inativo", "Transferida": "Transferido"}[sit_mat]
            nascimento = date(t.ano - idade_da_serie[t.serie] - random.choice([0, 0, 1]),
                              random.randint(1, 12), random.randint(1, 28))

            def inserir_aluno():
                nome = fake.name()
                return db.inserir_aluno(
                    numero_matricula=f"{t.ano}{contador:05d}", nome=nome, data_nascimento=nascimento,
                    cpf=gerar_cpf(), telefone=gerar_celular(), email=email_de(nome),
                    cep=gerar_cep(), endereco=endereco(), situacao=sit_aluno,
                )
            aluno = tentar(inserir_aluno)
            total_alunos += 1

            # Responsáveis: o 1º é sempre o financeiro (trigger: só 1 por aluno).
            usados: set[int] = set()
            for ordem in range(random.choice([1, 2, 2])):
                if pool_responsaveis and random.random() < 0.10:      # irmãos compartilham responsável
                    resp = random.choice(pool_responsaveis)
                else:
                    def inserir_resp():
                        nome = fake.name()
                        return db.inserir_responsavel(nome, gerar_cpf(), gerar_celular(),
                                                      email_de(nome), gerar_cep(), endereco())
                    resp = tentar(inserir_resp)
                    pool_responsaveis.append(resp)
                    total_resp += 1
                if resp["id_responsavel"] in usados:
                    continue
                usados.add(resp["id_responsavel"])
                tipo = random.choice(["Mae", "Pai", "ResponsavelLegal", "Outro"] if ordem else
                                     ["Mae", "Pai", "Pai", "Mae", "ResponsavelLegal"])
                db.vincular_responsavel(aluno["id_aluno"], resp["id_responsavel"], tipo, ordem == 0)

            inicio = date(t.ano, 1, random.randint(10, 28))
            dm = min(inicio, HOJE)
            db.inserir_matricula(aluno["id_aluno"], t.id, dm, sit_mat)
            data_matricula[aluno["id_aluno"]] = dm
            if sit_mat in ("Ativa", "Concluida"):
                t.alunos_ativos.append(aluno["id_aluno"])
    print(f"  ✓ {total_alunos} alunos, {total_resp} responsáveis")
    return data_matricula


def seed_avaliacoes_e_notas(turmas: list[TurmaSeed], periodos: dict[int, list[dict]]):
    """Avaliações e notas. Devolve {(aluno, periodo, materia): [(nota, peso)]} para os boletins."""
    titulo("Avaliações e notas")
    notas_por_chave: dict[tuple[int, int, int], list[tuple[float, float]]] = defaultdict(list)
    habilidade: dict[int, float] = {}      # "nível" de cada aluno, para as notas terem coerência
    qtd_av = qtd_notas = 0

    for t in turmas:
        # Só períodos que já começaram (não lança nota no futuro).
        elegiveis = [p for p in periodos[t.ano] if p["data_inicio"] <= HOJE]
        if not elegiveis or not t.alunos_ativos:
            continue
        for g in t.grades:
            for n in range(AVALIACOES_POR_GRADE):
                per = elegiveis[n % len(elegiveis)]
                tipo, peso = random.choice(TIPOS_AVALIACAO)
                limite = min(per["data_fim"], HOJE)
                data_av = per["data_inicio"] + timedelta(
                    days=random.randint(0, max((limite - per["data_inicio"]).days, 0)))
                av = db.inserir_avaliacao(g["id_grade"], per["id_periodo"], tipo,
                                          f"{tipo} {n + 1} - {per['nome_periodo']}", data_av, peso)
                qtd_av += 1
                for aluno_id in t.alunos_ativos:
                    base = habilidade.setdefault(aluno_id, random.gauss(6.8, 1.3))
                    valor = round(min(10.0, max(0.0, random.gauss(base, 1.2))), 1)
                    db.inserir_nota(av["id_avaliacao"], aluno_id, valor)
                    qtd_notas += 1
                    notas_por_chave[(aluno_id, per["id_periodo"], g["materia_id"])].append((valor, peso))
    print(f"  ✓ {qtd_av} avaliações, {qtd_notas} notas")
    return notas_por_chave


def seed_frequencias(turmas: list[TurmaSeed]) -> None:
    titulo("Frequências")
    total = 0
    for t in turmas:
        inicio, fim = date(t.ano, 2, 3), min(date(t.ano, 12, 15), HOJE)
        if fim <= inicio or not t.alunos_ativos:
            continue
        datas = random.sample(dias_uteis(inicio, fim), k=FREQ_DIAS_POR_TURMA)
        for g in random.sample(t.grades, k=min(FREQ_GRADES_POR_TURMA, len(t.grades))):
            for dia in datas:                           # (grade, aluno, data) é UNIQUE: sem repetir
                for aluno_id in t.alunos_ativos:
                    sit = random.choices(["Presente", "Falta", "FaltaJustificada"], weights=[90, 6, 4])[0]
                    justificativa = random.choice(["Atestado médico", "Consulta", "Motivo familiar"]) \
                        if sit == "FaltaJustificada" else None
                    db.inserir_frequencia(g["id_grade"], aluno_id, dia, sit, justificativa)
                    total += 1
    print(f"  ✓ {total} registros")


def seed_boletins(notas_por_chave, periodos: dict[int, list[dict]]) -> None:
    titulo("Boletins")
    situacao_periodo = {p["id_periodo"]: p["situacao"] for lista in periodos.values() for p in lista}
    for (aluno_id, periodo_id, materia_id), itens in notas_por_chave.items():
        db.inserir_boletim(aluno_id, periodo_id, materia_id, round(media_ponderada(itens), 2),
                           "Fechado" if situacao_periodo[periodo_id] == "Encerrado" else "Aberto")
    print(f"  ✓ {len(notas_por_chave)} boletins (média ponderada pelo peso das avaliações)")


def seed_boletos(turmas: list[TurmaSeed]) -> None:
    titulo("Boletos")
    contagem = defaultdict(int)
    for t in turmas:
        valor_base = random.choice([650, 720, 850, 980, 1200])
        for aluno_id in t.alunos_ativos:
            # Ano corrente: vai até o mês seguinte, para existirem boletos "Pendente" (a vencer).
            meses = range(2, min(HOJE.month + 2, 13)) if t.ano == HOJE.year else range(2, 2 + BOLETOS_MESES)
            for mes in meses:
                competencia = f"{t.ano}-{mes:02d}"              # CHAR(7) AAAA-MM
                venc = date(t.ano, mes, 10)
                # Passado: maioria paga, parte em atraso. Futuro: pendente. Raros cancelados.
                if random.random() < 0.02:
                    destino = "Cancelado"
                elif venc > HOJE:
                    destino = "Pendente"
                elif (HOJE - venc).days <= 20:             # venceu há pouco: ainda pode estar pendente
                    destino = random.choices(["Pago", "Pendente", "Atrasado"], weights=[50, 30, 20])[0]
                else:
                    destino = random.choices(["Pago", "Atrasado"], weights=[78, 22])[0]

                # inserir_boleto() não recebe data_pagamento e o CHECK chk_boleto_pagamento exige a
                # data quando situacao='Pago'. Por isso: insere como Pendente e promove em UM UPDATE.
                inserir_como = destino if destino != "Pago" else "Pendente"
                boleto = db.inserir_boleto(f"BOL-{competencia}-{aluno_id:06d}", aluno_id, competencia,
                                           valor_base, venc, inserir_como)
                if destino == "Pago":
                    pago_em = min(venc + timedelta(days=random.randint(-5, 6)), HOJE)
                    db.atualizar_boleto(boleto["id_boleto"], {"situacao": "Pago", "data_pagamento": pago_em})
                contagem[destino] += 1
    resumo = ", ".join(f"{k}: {v}" for k, v in sorted(contagem.items()))
    print(f"  ✓ {sum(contagem.values())} boletos ({resumo})")


# ===========================================================================
# MAIN
# ===========================================================================
def main() -> int:
    if SEMENTE is not None:
        random.seed(SEMENTE)
        Faker.seed(SEMENTE)

    assert all(validar_cpf(gerar_cpf()) for _ in range(200)), "gerador de CPF inválido"
    assert all(validar_cnpj(gerar_cnpj()) for _ in range(200)), "gerador de CNPJ inválido"

    print("Seed do Controle Acadêmico — Continuando a partir de Alunos...")
    try:
        # 1. Recupera os períodos já existentes no banco
        periodos_banco = db.listar_periodos()
        periodos: dict[int, list[dict]] = defaultdict(list)
        for p in periodos_banco:
            periodos[p["ano"]].append(p)

        # 2. Recupera as matérias já existentes no banco
        materias = db.listar_materias()

        # 3. Reconstrói a lista de turmas existentes no banco
        turmas_banco = db.listar_turmas()
        if not turmas_banco:
            print("✗ Nenhuma turma encontrada no banco. Execute o seed completo primeiro.", file=sys.stderr)
            return 1

        turmas: list[TurmaSeed] = []
        for t in turmas_banco:
            grades = db.listar_grades(turma_id=t["id_turma"])
            # Só processa se a turma já possuir grade cadastrada
            if grades:
                turmas.append(TurmaSeed(
                    id=t["id_turma"],
                    escola_id=t["escola_id"],
                    ano=t["ano_letivo"],
                    serie=t["serie"],
                    capacidade=t["capacidade"] or 35,
                    grades=grades,
                    alunos_ativos=[]
                ))

        print(f"✔ Encontradas {len(turmas)} turmas prontas no banco. Iniciando inserções dependentes...")

        # 4. Executa apenas as etapas restantes
        seed_pessoas(turmas)
        notas = seed_avaliacoes_e_notas(turmas, periodos)
        seed_frequencias(turmas)
        if GERAR_BOLETINS:
            seed_boletins(notas, periodos)
        seed_boletos(turmas)

    except psycopg2.OperationalError as exc:
        print(f"\n✗ Não foi possível conectar ao banco (confira o .env): {str(exc).strip()}", file=sys.stderr)
        return 1
    except psycopg2.Error as exc:
        diag = exc.diag
        print("\n✗ O banco rejeitou um registro:", file=sys.stderr)
        print(f"  mensagem  : {(diag.message_primary or str(exc)).strip()}", file=sys.stderr)
        if diag.constraint_name:
            print(f"  constraint: {diag.constraint_name}", file=sys.stderr)
        if diag.table_name:
            print(f"  tabela    : {diag.table_name}", file=sys.stderr)
        if diag.message_detail:
            print(f"  detalhe   : {diag.message_detail}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"\n✗ Falha ao executar o seed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    print("\n✔ Dados restantes inseridos com sucesso!")
    return 0

if __name__ == "__main__":
    sys.exit(main())