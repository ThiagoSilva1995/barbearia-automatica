"""Serviço de Dependentes e Agendamento em Família (mesmo barbeiro em sequência ou barbeiros diferentes)."""
from datetime import date, datetime, time, timedelta
from typing import Dict, List, Optional, Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agendamento import Agendamento
from app.models.barbeiro import Barbeiro
from app.models.cliente import Cliente
from app.models.configuracao import Configuracao
from app.models.familia_agendamento import (
    AgendamentoGrupo,
    AgendamentoGrupoItem,
    ClienteDependente,
)
from app.models.servico import Servico
from app.services.agendamento_service import (
    _bloquear_criacao_agendamento,
    verificar_disponibilidade,
)
from app.utils.formatters import format_name
from app.utils.horarios import gerar_horarios_livres_cliente, validar_horario_cliente

MAX_DEPENDENTES_ATIVOS = 10
MAX_PARTICIPANTES_GRUPO = 6


# =============================================================================
# DEPENDENTES
# =============================================================================


async def listar_dependentes(db: AsyncSession, cliente_id: int) -> List[ClienteDependente]:
    """Lista dependentes ativos de um cliente em ordem alfabética."""
    stmt = (
        select(ClienteDependente)
        .where(
            ClienteDependente.cliente_id == cliente_id,
            ClienteDependente.ativo.is_(True),
        )
        .order_by(ClienteDependente.nome.asc(), ClienteDependente.id.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def criar_dependente(
    db: AsyncSession,
    cliente_id: int,
    nome: str,
    *,
    parentesco: Optional[str] = None,
    data_nascimento: Optional[date] = None,
) -> ClienteDependente:
    """Cadastra um dependente ativo vinculado ao cliente titular."""
    try:
        cliente_existe = (
            await db.execute(select(Cliente.id).where(Cliente.id == cliente_id))
        ).scalar_one_or_none()
        if cliente_existe is None:
            raise ValueError("Cliente não encontrado.")

        if not isinstance(nome, str) or not nome.strip():
            raise ValueError("Informe o nome do dependente.")
        nome_formatado = format_name(nome.strip())
        if not nome_formatado or len(nome_formatado) > 100:
            raise ValueError("O nome do dependente deve ter entre 1 e 100 caracteres.")

        parentesco_limpo: Optional[str] = None
        if parentesco is not None:
            if not isinstance(parentesco, str):
                raise ValueError("Parentesco inválido.")
            texto = parentesco.strip()
            if texto:
                if len(texto) > 40:
                    raise ValueError("O parentesco deve ter no máximo 40 caracteres.")
                parentesco_limpo = format_name(texto)

        if data_nascimento is not None and not isinstance(data_nascimento, date):
            raise ValueError("Data de nascimento inválida.")

        qtd_ativos = (
            await db.scalar(
                select(func.count(ClienteDependente.id)).where(
                    ClienteDependente.cliente_id == cliente_id,
                    ClienteDependente.ativo.is_(True),
                )
            )
            or 0
        )
        if qtd_ativos >= MAX_DEPENDENTES_ATIVOS:
            raise ValueError(
                f"Limite máximo de {MAX_DEPENDENTES_ATIVOS} dependentes ativos por cliente atingido."
            )

        dependente = ClienteDependente(
            cliente_id=cliente_id,
            nome=nome_formatado,
            parentesco=parentesco_limpo,
            data_nascimento=data_nascimento,
            ativo=True,
        )
        db.add(dependente)
        await db.commit()
        await db.refresh(dependente)
        return dependente
    except Exception:
        await db.rollback()
        raise


async def desativar_dependente(
    db: AsyncSession, cliente_id: int, dependente_id: int
) -> bool:
    """Desativa (soft delete) um dependente pertencente exclusivamente ao cliente informado."""
    try:
        stmt = select(ClienteDependente).where(
            ClienteDependente.id == dependente_id,
            ClienteDependente.cliente_id == cliente_id,
            ClienteDependente.ativo.is_(True),
        )
        dependente = (await db.execute(stmt)).scalars().first()
        if dependente is None:
            return False
        dependente.ativo = False
        await db.commit()
        return True
    except Exception:
        await db.rollback()
        raise


# =============================================================================
# HORÁRIOS EM SEQUÊNCIA (MESMO BARBEIRO)
# =============================================================================


async def gerar_horarios_livres_sequencia_cliente(
    db: AsyncSession,
    config,
    data_alvo: date,
    duracoes: Sequence[int],
    barbeiro_id: int,
) -> List[Dict]:
    """Retorna horários iniciais onde todos os N blocos consecutivos cabem no mesmo barbeiro."""
    lista_duracoes = [int(d) for d in duracoes]
    if not 1 <= len(lista_duracoes) <= MAX_PARTICIPANTES_GRUPO:
        raise ValueError(
            f"Informe entre 1 e {MAX_PARTICIPANTES_GRUPO} participantes para agendamento em sequência."
        )
    if any(d <= 0 for d in lista_duracoes):
        raise ValueError("Todas as durações devem ser maiores que zero.")

    duracao_total = sum(lista_duracoes)
    horarios_iniciais = await gerar_horarios_livres_cliente(
        db, config, data_alvo, duracao_total, barbeiro_id=barbeiro_id
    )

    resultado: List[Dict] = []
    for h_str in horarios_iniciais:
        atual = datetime.combine(data_alvo, time.fromisoformat(h_str))
        horarios_seq: List[str] = []
        for duracao in lista_duracoes:
            horarios_seq.append(atual.strftime("%H:%M"))
            atual += timedelta(minutes=duracao)
        resultado.append(
            {
                "hora_inicio": h_str,
                "horarios": horarios_seq,
                "duracao_total": duracao_total,
            }
        )
    return resultado


# =============================================================================
# CRIAÇÃO ATÔMICA DE GRUPO (TUDO OU NADA)
# =============================================================================


def _parse_data(valor) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        try:
            return datetime.strptime(valor.strip(), "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError(f"Data inválida: '{valor}'. Use AAAA-MM-DD.") from exc
    raise ValueError("Data do agendamento inválida.")


def _parse_hora(valor) -> time:
    if isinstance(valor, time):
        return valor.replace(second=0, microsecond=0)
    if isinstance(valor, str):
        texto = valor.strip()
        for fmt in ("%H:%M", "%H:%M:%S"):
            try:
                return datetime.strptime(texto, fmt).time().replace(second=0, microsecond=0)
            except ValueError:
                continue
        raise ValueError(f"Horário inválido: '{valor}'. Use HH:MM.")
    raise ValueError("Horário do agendamento inválido.")


def _normalizar_participantes(participantes: Sequence[Dict]) -> List[Dict]:
    if not isinstance(participantes, (list, tuple)) or not 1 <= len(participantes) <= MAX_PARTICIPANTES_GRUPO:
        raise ValueError(
            f"O agendamento em família deve ter entre 1 e {MAX_PARTICIPANTES_GRUPO} participantes."
        )

    normalizados: List[Dict] = []
    dependentes_vistos = set()

    for idx, bruto in enumerate(participantes, start=1):
        if not isinstance(bruto, dict):
            raise ValueError(f"Participante #{idx} inválido.")

        dep_raw = bruto.get("dependente_id")
        dependente_id: Optional[int] = None
        if dep_raw is not None and dep_raw != "":
            try:
                dependente_id = int(dep_raw)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Dependente inválido no participante #{idx}.") from exc
            if dependente_id <= 0:
                raise ValueError(f"Dependente inválido no participante #{idx}.")
            if dependente_id in dependentes_vistos:
                raise ValueError("Não é permitido repetir o mesmo dependente no mesmo grupo.")
            dependentes_vistos.add(dependente_id)

        nome_avulso_raw = bruto.get("nome_avulso")
        nome_avulso: Optional[str] = None
        if nome_avulso_raw is not None and str(nome_avulso_raw).strip():
            nome_avulso = format_name(str(nome_avulso_raw).strip())
            if len(nome_avulso) > 100:
                raise ValueError(f"Nome do participante #{idx} excede 100 caracteres.")

        try:
            barbeiro_id = int(bruto["barbeiro_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Profissional obrigatório para o participante #{idx}.") from exc
        if barbeiro_id <= 0:
            raise ValueError(f"Profissional inválido para o participante #{idx}.")

        if "data" not in bruto or "hora" not in bruto:
            raise ValueError(f"Data e horário são obrigatórios para o participante #{idx}.")
        data_item = _parse_data(bruto["data"])
        hora_item = _parse_hora(bruto["hora"])

        servicos_raw = bruto.get("servico_ids")
        if not isinstance(servicos_raw, (list, tuple)) or not servicos_raw:
            raise ValueError(f"Selecione pelo menos um serviço para o participante #{idx}.")
        servico_ids: List[int] = []
        for sid in servicos_raw:
            try:
                sid_int = int(sid)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Serviço inválido no participante #{idx}.") from exc
            if sid_int <= 0:
                raise ValueError(f"Serviço inválido no participante #{idx}.")
            if sid_int not in servico_ids:
                servico_ids.append(sid_int)

        normalizados.append(
            {
                "ordem": idx,
                "dependente_id": dependente_id,
                "nome_avulso": nome_avulso,
                "barbeiro_id": barbeiro_id,
                "data": data_item,
                "hora": hora_item,
                "servico_ids": servico_ids,
            }
        )

    return normalizados


async def criar_agendamento_grupo(
    db: AsyncSession,
    cliente_id: int,
    participantes: Sequence[Dict],
    *,
    ignorar_regras_horario: bool = False,
    promocoes=None,
) -> Dict:
    """Cria 1 AgendamentoGrupo + N Agendamentos + N AgendamentoGrupoItem atomicamente (tudo ou nada)."""
    itens_norm = _normalizar_participantes(participantes)

    try:
        if promocoes is not None:
            await promocoes.bloquear(db)
        # 1. Prevenção de deadlock: trava todos os barbeiros distintos em ordem crescente de ID.
        barbeiro_ids_ordenados = sorted({item["barbeiro_id"] for item in itens_norm})
        for bid in barbeiro_ids_ordenados:
            await _bloquear_criacao_agendamento(db, bid)

        # 2. Valida cliente titular existente.
        cliente = (
            await db.execute(select(Cliente).where(Cliente.id == cliente_id))
        ).scalars().first()
        if cliente is None:
            raise ValueError("Cliente não encontrado.")

        # 3. Valida todos os barbeiros envolvidos.
        barbeiros = (
            await db.execute(select(Barbeiro).where(Barbeiro.id.in_(barbeiro_ids_ordenados)))
        ).scalars().all()
        barbeiros_map = {b.id: b for b in barbeiros}
        if len(barbeiros_map) != len(barbeiro_ids_ordenados):
            raise ValueError("Um ou mais profissionais selecionados não foram encontrados.")

        # 4. Valida todos os dependentes informados (pertencem ao cliente e estão ativos).
        dep_ids = [item["dependente_id"] for item in itens_norm if item["dependente_id"] is not None]
        dependentes_map: Dict[int, ClienteDependente] = {}
        if dep_ids:
            deps = (
                await db.execute(
                    select(ClienteDependente).where(
                        ClienteDependente.id.in_(dep_ids),
                        ClienteDependente.cliente_id == cliente_id,
                        ClienteDependente.ativo.is_(True),
                    )
                )
            ).scalars().all()
            dependentes_map = {d.id: d for d in deps}
            if len(dependentes_map) != len(set(dep_ids)):
                raise ValueError("Um ou mais dependentes informados não pertencem a este cliente ou estão inativos.")

        # 5. Carrega e valida todos os serviços envolvidos.
        todos_servico_ids = sorted({sid for item in itens_norm for sid in item["servico_ids"]})
        servicos = (
            await db.execute(select(Servico).where(Servico.id.in_(todos_servico_ids)))
        ).scalars().all()
        servicos_map = {s.id: s for s in servicos}
        if len(servicos_map) != len(todos_servico_ids):
            raise ValueError("Um ou mais serviços selecionados não foram encontrados.")

        # 6. Resolve nome_atendido, serviços e duração de cada participante.
        preparados: List[Dict] = []
        for item in itens_norm:
            servicos_item = [servicos_map[sid] for sid in item["servico_ids"]]
            duracao = sum(s.duracao_minutos for s in servicos_item if s.duracao_minutos) or 30
            if item["dependente_id"] is not None:
                nome_atendido = dependentes_map[item["dependente_id"]].nome
            elif item["nome_avulso"]:
                nome_atendido = item["nome_avulso"]
            else:
                nome_atendido = cliente.nome

            inicio_dt = datetime.combine(item["data"], item["hora"])
            fim_dt = inicio_dt + timedelta(minutes=duracao)
            preparados.append(
                {
                    **item,
                    "nome_atendido": nome_atendido,
                    "servicos": servicos_item,
                    "duracao_minutos": duracao,
                    "inicio_dt": inicio_dt,
                    "fim_dt": fim_dt,
                }
            )

        # 7. Valida sobreposição INTERNA entre participantes com o mesmo barbeiro.
        # Participantes em barbeiros diferentes podem dividir exatamente o mesmo horário.
        for i in range(len(preparados)):
            a = preparados[i]
            for j in range(i + 1, len(preparados)):
                b = preparados[j]
                if a["barbeiro_id"] != b["barbeiro_id"]:
                    continue
                if a["inicio_dt"] < b["fim_dt"] and a["fim_dt"] > b["inicio_dt"]:
                    raise ValueError(
                        f"Conflito interno no mesmo profissional entre {a['nome_atendido']} "
                        f"({a['hora'].strftime('%H:%M')}) e {b['nome_atendido']} "
                        f"({b['hora'].strftime('%H:%M')})."
                    )

        # 8. Valida conflito EXTERNO e expediente para cada participante.
        config = None
        if not ignorar_regras_horario:
            config = (await db.execute(select(Configuracao).limit(1))).scalars().first()

        for item in preparados:
            hora_fmt = item["hora"].strftime("%H:%M")
            if ignorar_regras_horario:
                if await verificar_disponibilidade(
                    db,
                    item["barbeiro_id"],
                    item["data"],
                    item["hora"],
                    item["duracao_minutos"],
                ):
                    raise ValueError(
                        f"Horário indisponível para {item['nome_atendido']} em "
                        f"{item['data'].strftime('%d/%m/%Y')} às {hora_fmt}."
                    )
            else:
                try:
                    await validar_horario_cliente(
                        db,
                        config,
                        item["data"],
                        item["hora"],
                        item["duracao_minutos"],
                        item["barbeiro_id"],
                    )
                except ValueError as exc:
                    raise ValueError(
                        f"Horário indisponível para {item['nome_atendido']} "
                        f"({item['data'].strftime('%d/%m/%Y')} às {hora_fmt}): {exc}"
                    ) from exc

        if promocoes is not None:
            await promocoes.preparar(db, cliente_id, participantes)

        # 9. Grava 1 AgendamentoGrupo + N Agendamentos + N AgendamentoGrupoItem atomicamente.
        grupo = AgendamentoGrupo(cliente_id=cliente_id)
        db.add(grupo)
        await db.flush()

        itens_criados: List[Dict] = []
        for item in preparados:
            novo_agd = Agendamento(
                cliente_id=cliente_id,
                barbeiro_id=item["barbeiro_id"],
                data=item["data"],
                hora=item["hora"],
                pago=False,
                is_confirmed=False,
                duracao_minutos=item["duracao_minutos"],
            )
            novo_agd.servicos = list(item["servicos"])
            db.add(novo_agd)
            await db.flush()

            if promocoes is not None:
                await promocoes.gravar(db, novo_agd, item["ordem"])

            grupo_item = AgendamentoGrupoItem(
                agendamento_id=novo_agd.id,
                grupo_id=grupo.id,
                dependente_id=item["dependente_id"],
                nome_atendido=item["nome_atendido"],
                ordem=item["ordem"],
            )
            db.add(grupo_item)

            barbeiro = barbeiros_map[item["barbeiro_id"]]
            itens_criados.append(
                {
                    "agendamento_id": novo_agd.id,
                    "ordem": item["ordem"],
                    "dependente_id": item["dependente_id"],
                    "eh_dependente": item["dependente_id"] is not None,
                    "nome_atendido": item["nome_atendido"],
                    "barbeiro_id": barbeiro.id,
                    "barbeiro_nome": barbeiro.nome,
                    "data": item["data"],
                    "hora": item["hora"],
                    "duracao_minutos": item["duracao_minutos"],
                    "servicos_nomes": [s.nome for s in item["servicos"]],
                }
            )

        await db.commit()
        return {
            "grupo_id": grupo.id,
            "cliente_id": cliente.id,
            "cliente_nome": cliente.nome,
            "cliente_telefone": cliente.telefone,
            "itens": itens_criados,
        }
    except Exception:
        await db.rollback()
        raise


# =============================================================================
# LEITURA EM LOTE (SEM N+1)
# =============================================================================


async def obter_mapa_grupo_por_agendamentos(
    db: AsyncSession, agendamento_ids: Sequence[int]
) -> Dict[int, Dict]:
    """Mapeia agendamento_id -> metadados do grupo em 1 única consulta (sem N+1)."""
    ids = [int(aid) for aid in agendamento_ids if aid]
    if not ids:
        return {}

    contagem_subq = (
        select(
            AgendamentoGrupoItem.grupo_id.label("grupo_id"),
            func.count(AgendamentoGrupoItem.agendamento_id).label("total_grupo"),
        )
        .group_by(AgendamentoGrupoItem.grupo_id)
        .subquery("contagem_grupo_familia")
    )

    stmt = (
        select(
            AgendamentoGrupoItem.agendamento_id,
            AgendamentoGrupoItem.grupo_id,
            AgendamentoGrupoItem.dependente_id,
            AgendamentoGrupoItem.nome_atendido,
            AgendamentoGrupoItem.ordem,
            contagem_subq.c.total_grupo,
        )
        .join(contagem_subq, contagem_subq.c.grupo_id == AgendamentoGrupoItem.grupo_id)
        .where(AgendamentoGrupoItem.agendamento_id.in_(ids))
    )
    rows = (await db.execute(stmt)).all()
    return {
        row.agendamento_id: {
            "grupo_id": row.grupo_id,
            "nome_atendido": row.nome_atendido,
            "dependente_id": row.dependente_id,
            "eh_dependente": row.dependente_id is not None,
            "total_grupo": int(row.total_grupo or 1),
            "ordem": int(row.ordem),
        }
        for row in rows
    }


# =============================================================================
# MENSAGENS CONSOLIDADAS WHATSAPP
# =============================================================================


_DIAS_SEMANA_PT = (
    "Segunda",
    "Terça",
    "Quarta",
    "Quinta",
    "Sexta",
    "Sábado",
    "Domingo",
)


def _fmt_data_curta(data_obj) -> str:
    if isinstance(data_obj, date):
        dia_nome = _DIAS_SEMANA_PT[data_obj.weekday()]
        return f"{data_obj.strftime('%d/%m')} ({dia_nome})"
    return str(data_obj)


def _fmt_bloco_itens_grupo(itens: Sequence[Dict]) -> str:
    """Formata cabeçalho comum (data/barbeiro sem repetição) + blocos limpos por horário."""
    if not itens:
        return ""

    datas_unicas = {
        (item["data"] if isinstance(item["data"], date) else str(item["data"]))
        for item in itens
    }
    barbeiros_unicos = {
        (item.get("barbeiro_nome") or "Equipe").strip() or "Equipe"
        for item in itens
    }
    mesma_data = len(datas_unicas) == 1
    mesmo_barbeiro = len(barbeiros_unicos) == 1

    cabecalho: List[str] = []
    if mesma_data:
        cabecalho.append(f"📅 *Data:* {_fmt_data_curta(itens[0]['data'])}")
    if mesmo_barbeiro:
        cabecalho.append(f"💇‍♂️ *Barbeiro:* {next(iter(barbeiros_unicos))}")

    blocos: List[str] = []
    for item in itens:
        data_obj = item["data"]
        hora_obj = item["hora"]
        hora_fmt = hora_obj.strftime("%H:%M") if isinstance(hora_obj, time) else str(hora_obj)
        servicos_txt = ", ".join(item.get("servicos_nomes") or []) or "Atendimento"
        barbeiro_txt = (item.get("barbeiro_nome") or "Equipe").strip() or "Equipe"

        if mesma_data:
            linha_topo = f"⏰ *{hora_fmt}* — *{item['nome_atendido']}*"
        else:
            data_curta = data_obj.strftime("%d/%m") if isinstance(data_obj, date) else str(data_obj)
            linha_topo = f"📅 {data_curta} • ⏰ *{hora_fmt}* — *{item['nome_atendido']}*"

        if mesmo_barbeiro:
            linha_det = f"   ✂️ {servicos_txt}"
        else:
            linha_det = f"   ✂️ {servicos_txt} • 💈 {barbeiro_txt}"

        blocos.append(f"{linha_topo}\n{linha_det}")

    partes: List[str] = []
    if cabecalho:
        partes.append("\n".join(cabecalho))
    partes.append("\n\n".join(blocos))
    return "\n\n".join(partes)


async def obter_ids_irmaos_grupo(db: AsyncSession, agendamento_id: int) -> set[int]:
    """Retorna IDs dos demais agendamentos pertencentes ao mesmo grupo familiar (somente leitura)."""
    from sqlalchemy.exc import OperationalError, ProgrammingError

    try:
        async with db.begin_nested():
            grupo_id = await db.scalar(
                select(AgendamentoGrupoItem.grupo_id).where(
                    AgendamentoGrupoItem.agendamento_id == agendamento_id
                )
            )
            if grupo_id is None:
                return set()
            rows = (
                await db.execute(
                    select(AgendamentoGrupoItem.agendamento_id).where(
                        AgendamentoGrupoItem.grupo_id == grupo_id,
                        AgendamentoGrupoItem.agendamento_id != agendamento_id,
                    )
                )
            ).scalars().all()
            return set(rows)
    except (OperationalError, ProgrammingError):
        return set()


def _primeiro_nome_seguro(nome: Optional[str]) -> str:
    partes = (nome or "").strip().split()
    return partes[0] if partes else "Cliente"


def formatar_confirmacao_grupo_cliente(
    cliente_nome: str,
    itens_criados: Sequence[Dict],
    nome_barbearia: str = "Barbearia",
) -> str:
    """Formata 1 única mensagem consolidada de confirmação para o titular no WhatsApp."""
    primeiro_nome = _primeiro_nome_seguro(cliente_nome)
    cabecalho_barbearia = (nome_barbearia or "Barbearia").strip()
    corpo = _fmt_bloco_itens_grupo(itens_criados)
    return (
        f"✅ *AGENDAMENTO EM FAMÍLIA CONFIRMADO!* 💈\n\n"
        f"Olá, *{primeiro_nome}*! Seus horários na *{cabecalho_barbearia}* foram reservados:\n\n"
        f"{corpo}\n\n"
        f"Chegue com 5 minutos de antecedência. Te esperamos! ✨"
    )


def formatar_confirmacao_grupo_barbearia(
    cliente_nome: str,
    cliente_telefone: Optional[str],
    itens_criados: Sequence[Dict],
) -> str:
    """Formata 1 única mensagem consolidada avisando a barbearia sobre o agendamento em família."""
    corpo = _fmt_bloco_itens_grupo(itens_criados)
    tel = cliente_telefone or "Não informado"
    return (
        f"📅 *NOVO AGENDAMENTO EM FAMÍLIA* ({len(itens_criados)} horários)\n\n"
        f"👤 *Titular:* {cliente_nome}\n"
        f"📞 *Telefone:* {tel}\n\n"
        f"{corpo}"
    )


def formatar_lembrete_grupo_cliente(
    cliente_nome: str,
    tipo_lembrete: str,
    itens_grupo: Sequence[Dict],
) -> str:
    """Formata 1 única mensagem consolidada de lembrete (24h/1h/30min) para agendamentos do mesmo grupo."""
    primeiro_nome = _primeiro_nome_seguro(cliente_nome)
    titulos = {
        "24h": "📅 *LEMBRETE: Seus horários em família são amanhã!*",
        "1h": "⏰ *LEMBRETE: Seus horários em família são em ~1 hora!*",
        "30min": "🚨 *FALTA POUCO: Seus horários em família são em ~30 minutos!*",
    }
    titulo = titulos.get(tipo_lembrete, "📅 *LEMBRETE DE AGENDAMENTO EM FAMÍLIA*")
    corpo = _fmt_bloco_itens_grupo(itens_grupo)
    return (
        f"{titulo}\n\n"
        f"Olá, *{primeiro_nome}*! 👋\n\n"
        f"Confira os horários reservados para você e sua família:\n\n"
        f"{corpo}\n\n"
        f"Te esperamos! 💈✨"
    )
