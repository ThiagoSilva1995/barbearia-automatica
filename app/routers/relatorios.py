from fastapi import APIRouter, Request, Depends, status, Query, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timedelta, date
import pytz

from app.database import get_db
from app.core.auth import has_management_access
from app.services.relatorio_financeiro_service import consultar_relatorio_financeiro

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")
tz_br = pytz.timezone("America/Sao_Paulo")


@router.get("/estatisticas", response_class=HTMLResponse)
async def estatisticas(
    request: Request,
    db: AsyncSession = Depends(get_db),
    inicio: str = Query(None),
    fim: str = Query(None),
):
    # Segurança: administração e superadministração, conforme regra aprovada
    if not has_management_access(request):
        return RedirectResponse(
            url="/login?erro=Acesso+restrito+apenas+para+Administradores",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    hoje = datetime.now(tz_br).date()

    # Datas base para cálculos automáticos
    inicio_semana = hoje - timedelta(days=hoje.weekday())
    inicio_mes = hoje.replace(day=1)
    inicio_ano = hoje.replace(month=1, day=1)

    # Lógica de Seleção de Período
    periodo_atual = "mes"
    data_ini = inicio_mes
    data_fim = hoje

    if inicio and fim:
        try:
            data_ini = datetime.strptime(inicio, "%Y-%m-%d").date()
            data_fim = datetime.strptime(fim, "%Y-%m-%d").date()
            periodo_atual = "personalizado"
        except ValueError:
            pass
    else:
        tipo = request.query_params.get("tipo", "mes")
        if tipo == "hoje":
            data_ini = hoje
            data_fim = hoje
            periodo_atual = "hoje"
        elif tipo == "semana":
            data_ini = inicio_semana
            data_fim = hoje
            periodo_atual = "semana"
        elif tipo == "ano":
            data_ini = inicio_ano
            data_fim = hoje
            periodo_atual = "ano"

    try:
        financeiro = await consultar_relatorio_financeiro(
            db, periodos={"periodo": (data_ini, data_fim), "semana": (inicio_semana, hoje),
                          "mes": (inicio_mes, hoje)},
            historico_habilitado=(getattr(request.app.state,"registro_financeiro",None) is not None
                or getattr(request.app.state,"promocoes_caixa",None) is not None),
            **({"promocoes_habilitadas":True} if getattr(request.app.state,"promocoes_caixa",None) is not None else {}),
        )
    except Exception:
        raise HTTPException(status_code=503, detail="Não foi possível consultar o relatório financeiro. Tente novamente.") from None
    selecionado = financeiro["periodo"]
    # Compatibilidade com a tela atual: totais combinados nos nomes existentes.
    # A distinção e os valores exatos estão no novo contexto financeiro.
    cortes = float(selecionado["registrado"]["servicos"] + selecionado["estimado"]["servicos"])
    prods = float(selecionado["registrado"]["produtos"] + selecionado["estimado"]["produtos"])
    total_geral = float(selecionado["total"])
    qtd_atendimentos = selecionado["atendimentos"]
    total_sem = float(financeiro["semana"]["total"])
    total_mes = float(financeiro["mes"]["total"])
    desempenho_barbeiros = {}
    for profissional in financeiro["barbeiros"]:
        valores = desempenho_barbeiros.setdefault(profissional["barbeiro_nome"], {"semana": 0.0, "mes": 0.0})
        for periodo in ("semana", "mes"):
            valores[periodo] += float(profissional[periodo]["total"])

    return templates.TemplateResponse(
        "estatisticas.html",
        {
            "request": request,
            "financeiro": financeiro,
            "exibir_promocoes_relatorio":getattr(request.app.state,"promocoes_caixa",None) is not None,
            "hoje": hoje,
            "inicio_semana": inicio_semana,
            "inicio_mes": inicio_mes,
            "inicio_ano": inicio_ano,
            # Totais do Período Selecionado
            "periodo_atual": periodo_atual,
            "data_ini_display": data_ini.strftime("%d/%m/%Y"),
            "data_fim_display": data_fim.strftime("%d/%m/%Y"),
            "cortes_periodo": cortes,
            "prods_periodo": prods,
            "total_periodo": total_geral,
            "qtd_atendimentos": qtd_atendimentos,
            # Totais Fixos (Visão Geral)
            "total_semana": total_sem,
            "total_mes": total_mes,
            # Tabela de Barbeiros (Apenas Cortes)
            "desempenho_barbeiros": desempenho_barbeiros,
        },
    )
