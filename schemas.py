import re
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from pydantic.alias_generators import to_camel


def validar_e_limpar_cpf(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None
    digitos = re.sub(r"\D", "", valor)
    if not digitos:
        return None
    if len(digitos) != 11:
        raise ValueError("O CPF deve conter exatamente 11 dígitos numéricos.")
    if digitos == digitos[0] * 11:
        raise ValueError("CPF inválido: sequência de dígitos repetidos.")

    soma = sum(int(digitos[i]) * (10 - i) for i in range(9))
    resto = (soma * 10) % 11
    d1 = 0 if resto == 10 else resto
    if d1 != int(digitos[9]):
        raise ValueError("CPF inválido: primeiro dígito verificador incorreto.")

    soma = sum(int(digitos[i]) * (11 - i) for i in range(10))
    resto = (soma * 10) % 11
    d2 = 0 if resto == 10 else resto
    if d2 != int(digitos[10]):
        raise ValueError("CPF inválido: segundo dígito verificador incorreto.")

    return digitos


def validar_e_limpar_cnpj(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None
    digitos = re.sub(r"\D", "", valor)
    if not digitos:
        return None
    if len(digitos) != 14:
        raise ValueError("O CNPJ deve conter exatamente 14 dígitos numéricos.")
    if digitos == digitos[0] * 14:
        raise ValueError("CNPJ inválido: sequência de dígitos repetidos.")

    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    soma = sum(int(digitos[i]) * pesos1[i] for i in range(12))
    resto = soma % 11
    d1 = 0 if resto < 2 else 11 - resto
    if d1 != int(digitos[12]):
        raise ValueError("CNPJ inválido: primeiro dígito verificador incorreto.")

    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    soma = sum(int(digitos[i]) * pesos2[i] for i in range(13))
    resto = soma % 11
    d2 = 0 if resto < 2 else 11 - resto
    if d2 != int(digitos[13]):
        raise ValueError("CNPJ inválido: segundo dígito verificador incorreto.")

    return digitos


def validar_e_limpar_cep(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None
    digitos = re.sub(r"\D", "", valor)
    if not digitos:
        return None
    if len(digitos) != 8:
        raise ValueError("O CEP deve conter exatamente 8 dígitos numéricos.")
    return digitos


def validar_e_limpar_telefone(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None
    digitos = re.sub(r"\D", "", valor)
    if not digitos:
        return None
    if len(digitos) not in (10, 11):
        raise ValueError("Telefone inválido: informe o DDD e o número (10 ou 11 dígitos).")
    ddd = int(digitos[:2])
    if ddd < 11 or ddd > 99:
        raise ValueError("DDD de telefone inválido.")
    if len(digitos) == 11 and digitos[2] != "9":
        raise ValueError("Celular de 11 dígitos deve iniciar com o dígito 9 após o DDD.")
    return digitos


def validar_e_limpar_inep(valor: Optional[str]) -> Optional[str]:
    if not valor:
        return None
    digitos = re.sub(r"\D", "", valor)
    if not digitos:
        return None
    if len(digitos) != 8:
        raise ValueError("O código INEP deve conter exatamente 8 dígitos numéricos.")
    return digitos


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class AuditoriaSaida(ApiModel):
    criado_em: Optional[datetime] = None
    atualizado_em: Optional[datetime] = None


class TurnoEnum(str, Enum):
    manha = "Manha"
    tarde = "Tarde"
    noite = "Noite"
    integral = "Integral"


class SituacaoPeriodoEnum(str, Enum):
    ativo = "Ativo"
    encerrado = "Encerrado"


class SituacaoAlunoEnum(str, Enum):
    ativo = "Ativo"
    inativo = "Inativo"
    transferido = "Transferido"


class SituacaoProfessorEnum(str, Enum):
    ativo = "Ativo"
    inativo = "Inativo"


class SituacaoMatriculaEnum(str, Enum):
    ativa = "Ativa"
    cancelada = "Cancelada"
    transferida = "Transferida"
    concluida = "Concluida"


class TipoResponsavelEnum(str, Enum):
    pai = "Pai"
    mae = "Mae"
    responsavel_legal = "ResponsavelLegal"
    outro = "Outro"


class TipoAvaliacaoEnum(str, Enum):
    prova = "Prova"
    trabalho = "Trabalho"
    projeto = "Projeto"
    recuperacao = "Recuperacao"
    seminario = "Seminario"
    participacao = "Participacao"
    outro = "Outro"


class SituacaoFrequenciaEnum(str, Enum):
    presente = "Presente"
    falta = "Falta"
    falta_justificada = "FaltaJustificada"


class SituacaoBoletimEnum(str, Enum):
    aberto = "Aberto"
    fechado = "Fechado"


class SituacaoBoletoEnum(str, Enum):
    pendente = "Pendente"
    pago = "Pago"
    atrasado = "Atrasado"
    cancelado = "Cancelado"


class EscolaEntrada(ApiModel):
    nome_escola: str = Field(..., min_length=2, max_length=150)
    codigo_inep: Optional[str] = Field(None, max_length=8)
    cnpj: Optional[str] = Field(None, max_length=18)
    rede_ensino: Optional[str] = Field(None, max_length=50)
    endereco_escola: Optional[str] = Field(None, max_length=200)
    telefone_escola: Optional[str] = Field(None, max_length=20)
    email_escola: Optional[EmailStr] = None

    @field_validator("codigo_inep", mode="before")
    @classmethod
    def validar_inep(cls, v):
        return validar_e_limpar_inep(v)

    @field_validator("cnpj", mode="before")
    @classmethod
    def validar_cnpj(cls, v):
        return validar_e_limpar_cnpj(v)

    @field_validator("telefone_escola", mode="before")
    @classmethod
    def validar_telefone(cls, v):
        return validar_e_limpar_telefone(v)


class EscolaAtualizacao(ApiModel):
    nome_escola: Optional[str] = Field(None, min_length=2, max_length=150)
    codigo_inep: Optional[str] = Field(None, max_length=8)
    cnpj: Optional[str] = Field(None, max_length=18)
    rede_ensino: Optional[str] = Field(None, max_length=50)
    endereco_escola: Optional[str] = Field(None, max_length=200)
    telefone_escola: Optional[str] = Field(None, max_length=20)
    email_escola: Optional[EmailStr] = None

    @field_validator("codigo_inep", mode="before")
    @classmethod
    def validar_inep(cls, v):
        return validar_e_limpar_inep(v)

    @field_validator("cnpj", mode="before")
    @classmethod
    def validar_cnpj(cls, v):
        return validar_e_limpar_cnpj(v)

    @field_validator("telefone_escola", mode="before")
    @classmethod
    def validar_telefone(cls, v):
        return validar_e_limpar_telefone(v)


class EscolaSaida(EscolaEntrada, AuditoriaSaida):
    id_escola: int


class PeriodoEntrada(ApiModel):
    ano: int = Field(..., ge=2000, le=2100)
    nome_periodo: str = Field(..., max_length=30)
    data_inicio: date
    data_fim: date
    situacao: SituacaoPeriodoEnum = SituacaoPeriodoEnum.ativo

    @field_validator("data_fim")
    @classmethod
    def validar_datas(cls, v: date, info):
        inicio = info.data.get("data_inicio")
        if inicio and v < inicio:
            raise ValueError("A data de término não pode ser anterior à data de início.")
        return v


class PeriodoAtualizacao(ApiModel):
    ano: Optional[int] = Field(None, ge=2000, le=2100)
    nome_periodo: Optional[str] = Field(None, max_length=30)
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None
    situacao: Optional[SituacaoPeriodoEnum] = None


class PeriodoSaida(PeriodoEntrada, AuditoriaSaida):
    id_periodo: int


class MateriaEntrada(ApiModel):
    nome_materia: str = Field(..., max_length=80)
    carga_horaria: int = Field(..., gt=0)


class MateriaAtualizacao(ApiModel):
    nome_materia: Optional[str] = Field(None, max_length=80)
    carga_horaria: Optional[int] = Field(None, gt=0)


class MateriaSaida(MateriaEntrada, AuditoriaSaida):
    id_materia: int


class ResponsavelEntrada(ApiModel):
    nome_resp: str = Field(..., min_length=2, max_length=100)
    cpf_resp: Optional[str] = Field(None, max_length=14)
    telefone_resp: Optional[str] = Field(None, max_length=20)
    email_resp: Optional[EmailStr] = None
    cep_resp: Optional[str] = Field(None, max_length=9)
    endereco_resp: Optional[str] = Field(None, max_length=200)

    @field_validator("cpf_resp", mode="before")
    @classmethod
    def validar_cpf(cls, v):
        return validar_e_limpar_cpf(v)

    @field_validator("cep_resp", mode="before")
    @classmethod
    def validar_cep(cls, v):
        return validar_e_limpar_cep(v)

    @field_validator("telefone_resp", mode="before")
    @classmethod
    def validar_telefone(cls, v):
        return validar_e_limpar_telefone(v)


class ResponsavelAtualizacao(ApiModel):
    nome_resp: Optional[str] = Field(None, min_length=2, max_length=100)
    cpf_resp: Optional[str] = Field(None, max_length=14)
    telefone_resp: Optional[str] = Field(None, max_length=20)
    email_resp: Optional[EmailStr] = None
    cep_resp: Optional[str] = Field(None, max_length=9)
    endereco_resp: Optional[str] = Field(None, max_length=200)

    @field_validator("cpf_resp", mode="before")
    @classmethod
    def validar_cpf(cls, v):
        return validar_e_limpar_cpf(v)

    @field_validator("cep_resp", mode="before")
    @classmethod
    def validar_cep(cls, v):
        return validar_e_limpar_cep(v)

    @field_validator("telefone_resp", mode="before")
    @classmethod
    def validar_telefone(cls, v):
        return validar_e_limpar_telefone(v)


class ResponsavelSaida(ResponsavelEntrada, AuditoriaSaida):
    id_responsavel: int


class AlunoEntrada(ApiModel):
    numero_matricula: str = Field(..., max_length=20)
    nome_aluno: str = Field(..., min_length=2, max_length=100)
    data_nascimento: date
    cpf_aluno: Optional[str] = Field(None, max_length=14)
    telefone_aluno: Optional[str] = Field(None, max_length=20)
    email_aluno: Optional[EmailStr] = None
    cep_aluno: Optional[str] = Field(None, max_length=9)
    endereco_aluno: Optional[str] = Field(None, max_length=200)
    situacao: SituacaoAlunoEnum = SituacaoAlunoEnum.ativo

    @field_validator("cpf_aluno", mode="before")
    @classmethod
    def validar_cpf(cls, v):
        return validar_e_limpar_cpf(v)

    @field_validator("cep_aluno", mode="before")
    @classmethod
    def validar_cep(cls, v):
        return validar_e_limpar_cep(v)

    @field_validator("telefone_aluno", mode="before")
    @classmethod
    def validar_telefone(cls, v):
        return validar_e_limpar_telefone(v)


class AlunoAtualizacao(ApiModel):
    numero_matricula: Optional[str] = Field(None, max_length=20)
    nome_aluno: Optional[str] = Field(None, min_length=2, max_length=100)
    data_nascimento: Optional[date] = None
    cpf_aluno: Optional[str] = Field(None, max_length=14)
    telefone_aluno: Optional[str] = Field(None, max_length=20)
    email_aluno: Optional[EmailStr] = None
    cep_aluno: Optional[str] = Field(None, max_length=9)
    endereco_aluno: Optional[str] = Field(None, max_length=200)
    situacao: Optional[SituacaoAlunoEnum] = None

    @field_validator("cpf_aluno", mode="before")
    @classmethod
    def validar_cpf(cls, v):
        return validar_e_limpar_cpf(v)

    @field_validator("cep_aluno", mode="before")
    @classmethod
    def validar_cep(cls, v):
        return validar_e_limpar_cep(v)

    @field_validator("telefone_aluno", mode="before")
    @classmethod
    def validar_telefone(cls, v):
        return validar_e_limpar_telefone(v)


class AlunoSaida(AlunoEntrada, AuditoriaSaida):
    id_aluno: int


class TurmaEntrada(ApiModel):
    nome_turma: str = Field(..., max_length=30)
    serie: Optional[str] = Field(None, max_length=45)
    turno: TurnoEnum
    capacidade: Optional[int] = Field(None, gt=0)
    escola_id: int
    ano_letivo: int = Field(..., ge=2000, le=2100)


class TurmaAtualizacao(ApiModel):
    nome_turma: Optional[str] = Field(None, max_length=30)
    serie: Optional[str] = Field(None, max_length=45)
    turno: Optional[TurnoEnum] = None
    capacidade: Optional[int] = Field(None, gt=0)
    escola_id: Optional[int] = None
    ano_letivo: Optional[int] = Field(None, ge=2000, le=2100)


class TurmaSaida(TurmaEntrada, AuditoriaSaida):
    id_turma: int


class ProfessorEntrada(ApiModel):
    nome_prof: str = Field(..., min_length=2, max_length=100)
    cpf_prof: Optional[str] = Field(None, max_length=14)
    telefone_prof: Optional[str] = Field(None, max_length=20)
    email_prof: Optional[EmailStr] = None
    cep_prof: Optional[str] = Field(None, max_length=9)
    endereco_prof: Optional[str] = Field(None, max_length=200)
    situacao: SituacaoProfessorEnum = SituacaoProfessorEnum.ativo
    escola_id: int

    @field_validator("cpf_prof", mode="before")
    @classmethod
    def validar_cpf(cls, v):
        return validar_e_limpar_cpf(v)

    @field_validator("cep_prof", mode="before")
    @classmethod
    def validar_cep(cls, v):
        return validar_e_limpar_cep(v)

    @field_validator("telefone_prof", mode="before")
    @classmethod
    def validar_telefone(cls, v):
        return validar_e_limpar_telefone(v)


class ProfessorAtualizacao(ApiModel):
    nome_prof: Optional[str] = Field(None, min_length=2, max_length=100)
    cpf_prof: Optional[str] = Field(None, max_length=14)
    telefone_prof: Optional[str] = Field(None, max_length=20)
    email_prof: Optional[EmailStr] = None
    cep_prof: Optional[str] = Field(None, max_length=9)
    endereco_prof: Optional[str] = Field(None, max_length=200)
    situacao: Optional[SituacaoProfessorEnum] = None
    escola_id: Optional[int] = None

    @field_validator("cpf_prof", mode="before")
    @classmethod
    def validar_cpf(cls, v):
        return validar_e_limpar_cpf(v)

    @field_validator("cep_prof", mode="before")
    @classmethod
    def validar_cep(cls, v):
        return validar_e_limpar_cep(v)

    @field_validator("telefone_prof", mode="before")
    @classmethod
    def validar_telefone(cls, v):
        return validar_e_limpar_telefone(v)


class ProfessorSaida(ProfessorEntrada, AuditoriaSaida):
    id_professor: int


class MatriculaEntrada(ApiModel):
    aluno_id: int
    turma_id: int
    data_matricula: date
    situacao: SituacaoMatriculaEnum = SituacaoMatriculaEnum.ativa


class MatriculaAtualizacao(ApiModel):
    aluno_id: Optional[int] = None
    turma_id: Optional[int] = None
    data_matricula: Optional[date] = None
    situacao: Optional[SituacaoMatriculaEnum] = None


class MatriculaSaida(MatriculaEntrada, AuditoriaSaida):
    id_matricula: int


class VinculoResponsavelEntrada(ApiModel):
    tipo_responsavel: TipoResponsavelEnum
    responsavel_financeiro: bool = False


class VinculoResponsavelSaida(AuditoriaSaida):
    aluno_id: int
    responsavel_id: int
    tipo_responsavel: TipoResponsavelEnum
    responsavel_financeiro: bool


class GradeCurricularEntrada(ApiModel):
    turma_id: int
    materia_id: int
    professor_id: int
    carga_horaria_semanal: Optional[int] = Field(None, gt=0, le=32767)


class GradeCurricularAtualizacao(ApiModel):
    turma_id: Optional[int] = None
    materia_id: Optional[int] = None
    professor_id: Optional[int] = None
    carga_horaria_semanal: Optional[int] = Field(None, gt=0, le=32767)


class GradeCurricularSaida(GradeCurricularEntrada, AuditoriaSaida):
    id_grade: int


class AvaliacaoEntrada(ApiModel):
    grade_id: int
    periodo_id: int
    tipo: TipoAvaliacaoEnum
    nome_avaliacao: str = Field(..., max_length=100)
    data_avaliacao: date
    peso: Decimal = Field(default=Decimal("1.00"), gt=0, le=99.99)


class AvaliacaoAtualizacao(ApiModel):
    grade_id: Optional[int] = None
    periodo_id: Optional[int] = None
    tipo: Optional[TipoAvaliacaoEnum] = None
    nome_avaliacao: Optional[str] = Field(None, max_length=100)
    data_avaliacao: Optional[date] = None
    peso: Optional[Decimal] = Field(None, gt=0, le=99.99)


class AvaliacaoSaida(AvaliacaoEntrada, AuditoriaSaida):
    id_avaliacao: int


class NotaEntrada(ApiModel):
    avaliacao_id: int
    aluno_id: int
    valor_nota: Decimal = Field(..., ge=0, le=10)
    observacao: Optional[str] = Field(None, max_length=255)


class NotaAtualizacao(ApiModel):
    valor_nota: Optional[Decimal] = Field(None, ge=0, le=10)
    observacao: Optional[str] = Field(None, max_length=255)


class NotaSaida(NotaEntrada, AuditoriaSaida):
    id_nota: int


class FrequenciaEntrada(ApiModel):
    grade_id: int
    aluno_id: int
    data_frequencia: date
    situacao: SituacaoFrequenciaEnum
    justificativa: Optional[str] = Field(None, max_length=255)


class FrequenciaAtualizacao(ApiModel):
    situacao: Optional[SituacaoFrequenciaEnum] = None
    data_frequencia: Optional[date] = None
    justificativa: Optional[str] = Field(None, max_length=255)


class FrequenciaSaida(FrequenciaEntrada, AuditoriaSaida):
    id_frequencia: int


class BoletimEntrada(ApiModel):
    aluno_id: int
    periodo_id: int
    materia_id: int
    media_final: Decimal = Field(..., ge=0, le=10)
    situacao: SituacaoBoletimEnum = SituacaoBoletimEnum.aberto


class BoletimAtualizacao(ApiModel):
    media_final: Optional[Decimal] = Field(None, ge=0, le=10)
    situacao: Optional[SituacaoBoletimEnum] = None


class BoletimSaida(BoletimEntrada, AuditoriaSaida):
    id_boletim: int


class BoletoEntrada(ApiModel):
    numero_boleto: str = Field(..., max_length=50)
    aluno_id: int
    competencia: str = Field(..., min_length=7, max_length=7, description="Formato AAAA-MM")
    valor_mensalidade: Decimal = Field(..., gt=0)
    data_vencimento: date
    situacao: SituacaoBoletoEnum = SituacaoBoletoEnum.pendente

    @field_validator("competencia")
    @classmethod
    def validar_competencia(cls, v: str):
        padrao = r"^\d{4}-(0[1-9]|1[0-2])$"
        if not re.match(padrao, v):
            raise ValueError("A competência deve estar no formato AAAA-MM (com mês válido entre 01 e 12).")
        return v


class BoletoAtualizacao(ApiModel):
    data_pagamento: Optional[date] = None
    situacao: Optional[SituacaoBoletoEnum] = None


class BoletoSaida(AuditoriaSaida):
    id_boleto: int
    numero_boleto: str
    aluno_id: int
    competencia: str
    valor_mensalidade: Decimal
    data_vencimento: date
    data_pagamento: Optional[date] = None
    situacao: SituacaoBoletoEnum


class TokenSaida(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UsuarioSaida(ApiModel):
    id_usuario: int
    nome: str
    email: EmailStr
    papel: str