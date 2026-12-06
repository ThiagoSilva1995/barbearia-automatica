"""Gerador de Banner Automático Editorial (1080x1080 PNG) com Fundo Cinematográfico 3D e Logo RGBA."""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import re
import threading
from typing import TYPE_CHECKING, Any, Sequence

if TYPE_CHECKING:
    from PIL import Image, ImageDraw, ImageFont

from app.services.alerta_diario_promocoes_service import (
    _campo,
    _extrair_entrada_formatacao,
    _fmt_faixa_horario,
    _fmt_percentual,
    _fmt_reais,
)

LARGURA = 1080
ALTURA = 1080
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
FONTS_DIR = STATIC_DIR / "fonts"
LOGO_BARBEARIA_PATH = STATIC_DIR / "img" / "logo_barbearia.png"
FUNDO_BARBEARIA_PATH = STATIC_DIR / "img" / "banner_fundo_barbearia.jpg"

DIAS_SEMANA_PT = (
    "SEGUNDA",
    "TERÇA",
    "QUARTA",
    "QUINTA",
    "SEXTA",
    "SÁBADO",
    "DOMINGO",
)

ENDERECO_PLACEHOLDER = "rua exemplo, 123 - centro"

# Paleta Oficial Editorial: Preto Carbono + Prata Metálico Cromado + Branco Puro
COR_FUNDO_BORDA = (10, 11, 14)
COR_FUNDO_CENTRO = (26, 29, 35)
COR_BRANCO = (255, 255, 255)
COR_PRATA_BRILHO = (234, 240, 247)
COR_PRATA_CLARO = (214, 222, 232)
COR_PRATA_MEDIO = (176, 186, 200)
COR_PRATA_SUAVE = (148, 158, 174)
COR_PRETO_TEXTO = (9, 11, 14)

# Gradientes metálicos cromados (Chrome Reflection multi-stop)
GRAD_CTA_PRATA = (
    (0.00, (255, 255, 255)),
    (0.35, (238, 242, 247)),
    (0.54, (216, 224, 234)),
    (0.80, (200, 209, 220)),
    (1.00, (180, 189, 201)),
)
GRAD_TEXTO_CROMO = (
    (0.00, (255, 255, 255)),
    (0.38, (230, 235, 242)),
    (0.48, (157, 167, 182)),
    (0.55, (166, 176, 190)),
    (0.64, (226, 231, 238)),
    (0.92, (191, 199, 211)),
    (1.00, (148, 158, 173)),
)


def _alpha_composite_seguro(
    base_rgba: Image.Image,
    camada: Image.Image,
    dest_x: int,
    dest_y: int,
) -> None:
    """Compõe `camada` sobre `base_rgba` recortando automaticamente bordas negativas ou fora da tela."""
    src_x0 = max(0, -dest_x)
    src_y0 = max(0, -dest_y)
    dx = max(0, dest_x)
    dy = max(0, dest_y)
    max_w = base_rgba.width - dx
    max_h = base_rgba.height - dy
    if max_w <= 0 or max_h <= 0:
        return
    src_x1 = min(camada.width, src_x0 + max_w)
    src_y1 = min(camada.height, src_y0 + max_h)
    if src_x1 <= src_x0 or src_y1 <= src_y0:
        return
    if src_x0 == 0 and src_y0 == 0 and src_x1 == camada.width and src_y1 == camada.height:
        base_rgba.alpha_composite(camada, (dx, dy))
    else:
        recorte = camada.crop((src_x0, src_y0, src_x1, src_y1))
        base_rgba.alpha_composite(recorte, (dx, dy))


def _sanitizar_texto(texto: Any) -> str:
    if texto is None:
        return ""
    limpo = re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", str(texto))
    return re.sub(r"\s+", " ", limpo).strip()


@lru_cache(maxsize=64)
def _carregar_fonte(nome_arquivo: str, tamanho: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    from PIL import ImageFont

    caminho = FONTS_DIR / nome_arquivo
    if caminho.is_file():
        try:
            return ImageFont.truetype(str(caminho), tamanho)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=tamanho)
    except TypeError:
        return ImageFont.load_default()


def _medir_texto(
    draw: ImageDraw.ImageDraw,
    texto: str,
    font: ImageFont.ImageFont,
) -> tuple[int, int, int, int]:
    bbox = draw.textbbox((0, 0), texto, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1], bbox[0], bbox[1]


def _medir_texto_espacado(
    draw: ImageDraw.ImageDraw,
    texto: str,
    font: ImageFont.ImageFont,
    tracking: int,
) -> tuple[int, int]:
    if not texto:
        return 0, 0
    if tracking <= 0:
        w, h, _, _ = _medir_texto(draw, texto, font)
        return w, h
    largura = 0
    altura_max = 0
    for idx, ch in enumerate(texto):
        cw = int(round(draw.textlength(ch, font=font)))
        _, ch_h, _, _ = _medir_texto(draw, ch, font)
        largura += cw + (tracking if idx + 1 < len(texto) else 0)
        if ch_h > altura_max:
            altura_max = ch_h
    return largura, max(altura_max, _medir_texto(draw, "Ag", font)[1])


def _desenhar_texto_espacado(
    draw: ImageDraw.ImageDraw,
    texto: str,
    x_inicio: int,
    y_topo: int,
    font: ImageFont.ImageFont,
    cor: tuple[int, ...],
    tracking: int,
) -> int:
    if not texto:
        return 0
    _, alt_ref, _, oy_ref = _medir_texto(draw, texto, font)
    if tracking <= 0:
        draw.text((x_inicio, y_topo - oy_ref), texto, font=font, fill=cor)
        return alt_ref
    x_cur = x_inicio
    for idx, ch in enumerate(texto):
        draw.text((x_cur, y_topo - oy_ref), ch, font=font, fill=cor)
        x_cur += int(round(draw.textlength(ch, font=font))) + (tracking if idx + 1 < len(texto) else 0)
    return alt_ref


def _desenhar_centralizado(
    draw: ImageDraw.ImageDraw,
    texto: str,
    centro_x: int,
    y_topo: int,
    font: ImageFont.ImageFont,
    cor: tuple[int, ...],
    *,
    tracking: int = 0,
    sombra: bool = False,
) -> int:
    if tracking > 0:
        larg, _ = _medir_texto_espacado(draw, texto, font, tracking)
        x0 = centro_x - larg // 2
        if sombra:
            _desenhar_texto_espacado(draw, texto, x0, y_topo + 3, font, (0, 0, 0, 175), tracking)
        return _desenhar_texto_espacado(draw, texto, x0, y_topo, font, cor, tracking)
    larg, alt, ox, oy = _medir_texto(draw, texto, font)
    tx = centro_x - larg // 2 - ox
    ty = y_topo - oy
    if sombra:
        draw.text((tx, ty + 3), texto, font=font, fill=(0, 0, 0, 180))
    draw.text((tx, ty), texto, font=font, fill=cor)
    return alt


def _truncar_linha(
    draw: ImageDraw.ImageDraw,
    texto: str,
    font: ImageFont.ImageFont,
    largura_max: int,
) -> str:
    if not texto:
        return ""
    if _medir_texto(draw, texto, font)[0] <= largura_max:
        return texto
    sufixo = "..."
    texto_limpo = texto.rstrip()
    if not texto_limpo or _medir_texto(draw, sufixo, font)[0] > largura_max:
        return sufixo
    lo, hi = 0, len(texto_limpo)
    melhor = ""
    while lo <= hi:
        meio = (lo + hi) // 2
        candidato = texto_limpo[:meio].rstrip()
        if _medir_texto(draw, candidato + sufixo, font)[0] <= largura_max:
            melhor = candidato
            lo = meio + 1
        else:
            hi = meio - 1
    return (melhor + sufixo) if melhor else sufixo


def _quebrar_linhas(
    draw: ImageDraw.ImageDraw,
    texto: str,
    font: ImageFont.ImageFont,
    largura_max: int,
    max_linhas: int,
) -> tuple[list[str], bool]:
    """Quebra texto em até `max_linhas` medindo pixels reais. Retorna `(linhas, truncado)`."""
    limpo = _sanitizar_texto(texto)
    if not limpo or max_linhas < 1:
        return [], False

    palavras = limpo.split(" ")
    linhas: list[str] = []
    atual = ""
    truncado = False

    i = 0
    while i < len(palavras):
        palavra = palavras[i]
        candidato = f"{atual} {palavra}".strip() if atual else palavra
        if _medir_texto(draw, candidato, font)[0] <= largura_max:
            atual = candidato
            i += 1
            continue

        if atual:
            if len(linhas) + 1 >= max_linhas:
                resto = " ".join([atual, *palavras[i:]])
                linhas.append(_truncar_linha(draw, resto, font, largura_max))
                truncado = True
                atual = ""
                break
            linhas.append(atual)
            atual = ""
        else:
            if len(linhas) + 1 >= max_linhas:
                linhas.append(_truncar_linha(draw, " ".join(palavras[i:]), font, largura_max))
                truncado = True
                break
            corte = palavra
            while len(corte) > 1 and _medir_texto(draw, corte, font)[0] > largura_max:
                corte = corte[:-1]
            linhas.append(corte)
            restante = palavra[len(corte):]
            if restante:
                palavras[i] = restante
            else:
                i += 1

    if atual and len(linhas) < max_linhas:
        linhas.append(atual)
    return linhas, truncado


def _ajustar_fonte_texto(
    draw: ImageDraw.ImageDraw,
    texto: str,
    nome_fonte: str,
    tam_max: int,
    tam_min: int,
    largura_max: int,
    max_linhas: int,
    passo: int = 2,
) -> tuple[ImageFont.ImageFont, list[str]]:
    tam = tam_max
    while tam >= tam_min:
        font = _carregar_fonte(nome_fonte, tam)
        linhas, truncado = _quebrar_linhas(draw, texto, font, largura_max, max_linhas)
        if not truncado:
            return font, linhas
        tam -= passo
    font = _carregar_fonte(nome_fonte, tam_min)
    linhas, _ = _quebrar_linhas(draw, texto, font, largura_max, max_linhas)
    return font, linhas


def _fmt_beneficio_banner(tipo_desconto: str, valor_beneficio: Decimal | int | str) -> str:
    if tipo_desconto == "PRECO_FIXO":
        return f"R$ {_fmt_reais(valor_beneficio)}"
    if tipo_desconto == "PERCENTUAL":
        return f"{_fmt_percentual(valor_beneficio)}% OFF"
    if tipo_desconto == "VALOR_DESCONTO":
        return f"-R$ {_fmt_reais(valor_beneficio)}"
    return _sanitizar_texto(valor_beneficio) or "OFERTA"


def _etiqueta_categoria(tipo_alvo: str, escopo_produtos: str | None) -> str:
    if tipo_alvo == "COMBO":
        return "COMBO EXCLUSIVO"
    if tipo_alvo == "SERVICO":
        return "SERVIÇO EM OFERTA"
    if tipo_alvo == "PRODUTO":
        return "PRODUTOS EM OFERTA" if escopo_produtos == "TODOS" else "PRODUTO EM OFERTA"
    return "OFERTA ESPECIAL"


def _fmt_itens_editorial(tipo_alvo: str, escopo_produtos: str | None, itens: Sequence[str]) -> str:
    if tipo_alvo == "PRODUTO" and escopo_produtos == "TODOS":
        return "Todos os produtos da barbearia"
    if itens:
        return "  •  ".join(itens)
    if tipo_alvo == "COMBO":
        return "Combo especial de serviços"
    if tipo_alvo == "PRODUTO":
        return "Produtos selecionados"
    return "Atendimento promocional"


def _preparar_item_banner(entrada: Any) -> dict[str, Any]:
    if isinstance(entrada, dict) and entrada.get("_item_banner_pronto") is True:
        return entrada
    promo, itens, barbeiros = _extrair_entrada_formatacao(entrada)
    titulo = _sanitizar_texto(_campo(promo, "titulo", "")) or "Oferta Especial"
    tipo_alvo = _campo(promo, "tipo_alvo", "")
    tipo_desconto = _campo(promo, "tipo_desconto", "")
    valor_beneficio = _campo(promo, "valor_beneficio", Decimal("0.00"))
    escopo_produtos = _campo(promo, "escopo_produtos", None)
    escopo_barbeiros = _campo(promo, "escopo_barbeiros", "TODOS")
    hora_inicio = _campo(promo, "hora_inicio", None)
    hora_fim = _campo(promo, "hora_fim", None)
    descricao = _sanitizar_texto(_campo(promo, "descricao", ""))

    itens_limpos = [_sanitizar_texto(i) for i in itens if _sanitizar_texto(i)]
    barbeiros_limpos = [_sanitizar_texto(b) for b in barbeiros if _sanitizar_texto(b)]
    categoria = _etiqueta_categoria(tipo_alvo, escopo_produtos)
    itens_txt = _fmt_itens_editorial(tipo_alvo, escopo_produtos, itens_limpos)
    beneficio_txt = _fmt_beneficio_banner(tipo_desconto, valor_beneficio)

    meta_partes: list[str] = []
    faixa = _fmt_faixa_horario(hora_inicio, hora_fim)
    if faixa:
        meta_partes.append(f"Horário: {faixa}")
    if escopo_barbeiros == "SELECIONADOS" and barbeiros_limpos:
        meta_partes.append(f"Profissionais: {', '.join(barbeiros_limpos)}")
    meta_txt = "  •  ".join(meta_partes)

    return {
        "_item_banner_pronto": True,
        "titulo": titulo,
        "categoria": categoria,
        "tipo_alvo": tipo_alvo,
        "tipo_desconto": tipo_desconto,
        "valor_beneficio": valor_beneficio,
        "beneficio": beneficio_txt,
        "itens": itens_txt,
        "meta": meta_txt,
        "descricao": descricao,
    }


def _interpolar_cor(
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * t)),
        int(round(c1[1] + (c2[1] - c1[1]) * t)),
        int(round(c1[2] + (c2[2] - c1[2]) * t)),
    )


def _criar_gradiente_vertical_multistop(
    larg: int,
    alt: int,
    paradas: Sequence[tuple[float, tuple[int, int, int]]],
) -> Image.Image:
    from PIL import Image

    faixa = Image.new("RGB", (1, max(1, alt)))
    px = faixa.load()
    denom = max(1, alt - 1)
    for y in range(alt):
        pos = y / denom
        cor = paradas[-1][1]
        for idx in range(len(paradas) - 1):
            p0, c0 = paradas[idx]
            p1, c1 = paradas[idx + 1]
            if p0 <= pos <= p1:
                t = (pos - p0) / max(1e-6, p1 - p0)
                cor = _interpolar_cor(c0, c1, t)
                break
        px[0, y] = cor
    return faixa.resize((max(1, larg), max(1, alt)), Image.Resampling.BILINEAR)


def _criar_gradiente_vertical_rgba(
    larg: int,
    alt: int,
    cor_topo: tuple[int, int, int, int],
    cor_base: tuple[int, int, int, int],
) -> Image.Image:
    from PIL import Image

    faixa = Image.new("RGBA", (1, max(1, alt)))
    px = faixa.load()
    denom = max(1, alt - 1)
    for y in range(alt):
        t = y / denom
        px[0, y] = (
            int(round(cor_topo[0] + (cor_base[0] - cor_topo[0]) * t)),
            int(round(cor_topo[1] + (cor_base[1] - cor_topo[1]) * t)),
            int(round(cor_topo[2] + (cor_base[2] - cor_topo[2]) * t)),
            int(round(cor_topo[3] + (cor_base[3] - cor_topo[3]) * t)),
        )
    return faixa.resize((max(1, larg), max(1, alt)), Image.Resampling.BILINEAR)


def _desenhar_pilula_cromada(
    base_rgba: Image.Image,
    caixa: tuple[int, int, int, int],
    *,
    raio: int,
    paradas: Sequence[tuple[float, tuple[int, int, int]]] = GRAD_CTA_PRATA,
    cor_borda: tuple[int, int, int, int] = (248, 250, 252, 235),
    largura_borda: int = 2,
    com_glow: bool = True,
) -> None:
    """Desenha plaqueta metálica escovada multi-stop com borda dupla chanfrada e glow suave."""
    from PIL import Image, ImageDraw, ImageFilter

    x0, y0, x1, y1 = caixa
    larg = max(1, x1 - x0)
    alt = max(1, y1 - y0)

    # Glow externo prateado bem suave + sombra projetada profunda
    pad_s = 26
    if com_glow:
        glow = Image.new("RGBA", (larg + pad_s * 2, alt + pad_s * 2), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        gdraw.rounded_rectangle(
            (pad_s - 2, pad_s - 2, pad_s + larg + 1, pad_s + alt + 1),
            radius=raio + 2,
            fill=(220, 230, 245, 42),
        )
        glow = glow.filter(ImageFilter.GaussianBlur(radius=14))
        base_rgba.alpha_composite(glow, (x0 - pad_s, y0 - pad_s))

    sombra = Image.new("RGBA", (larg + pad_s * 2, alt + pad_s * 2), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(sombra)
    sdraw.rounded_rectangle(
        (pad_s, pad_s + 6, pad_s + larg - 1, pad_s + alt + 5),
        radius=raio,
        fill=(0, 0, 0, 190),
    )
    sombra = sombra.filter(ImageFilter.GaussianBlur(radius=8))
    base_rgba.alpha_composite(sombra, (x0 - pad_s, y0 - pad_s))

    # Gradiente metálico escovado multi-stop
    grad = _criar_gradiente_vertical_multistop(larg, alt, paradas).convert("RGBA")

    escala = 2
    mask_hi = Image.new("L", (larg * escala, alt * escala), 0)
    mdraw = ImageDraw.Draw(mask_hi)
    mdraw.rounded_rectangle((0, 0, larg * escala - 1, alt * escala - 1), radius=raio * escala, fill=255)
    mask = mask_hi.resize((larg, alt), Image.Resampling.LANCZOS)

    camada = Image.new("RGBA", (larg, alt), (0, 0, 0, 0))
    camada.paste(grad, (0, 0), mask)
    bdraw = ImageDraw.Draw(camada)
    if largura_borda > 0:
        bdraw.rounded_rectangle((0, 0, larg - 1, alt - 1), radius=raio, outline=cor_borda, width=largura_borda)
    # Borda dupla fina: chanfro branco interno 1px no topo
    bdraw.rounded_rectangle(
        (2, 2, larg - 3, alt - 3),
        radius=max(1, raio - 2),
        outline=(255, 255, 255, 160),
        width=1,
    )
    base_rgba.alpha_composite(camada, (x0, y0))


def _desenhar_flare_borda(
    base_rgba: Image.Image,
    centro_x: int,
    y: int,
    meia_largura: int,
    *,
    alpha_max: int = 215,
) -> None:
    """Desenha flare luminoso fino (2px + glow 6px) centralizado na borda do card lapidado."""
    from PIL import Image, ImageDraw, ImageFilter

    larg = meia_largura * 2 + 1
    pad = 12
    camada_glow = Image.new("RGBA", (larg + pad * 2, 1 + pad * 2), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(camada_glow)
    camada_linha = Image.new("RGBA", (larg, 2), (0, 0, 0, 0))
    ldraw = ImageDraw.Draw(camada_linha)

    for dx in range(-meia_largura, meia_largura + 1):
        fator = 1.0 - abs(dx) / max(1, meia_largura)
        a_linha = int(round(alpha_max * (fator ** 1.5)))
        a_glow = int(round((alpha_max * 0.72) * (fator ** 1.3)))
        px = dx + meia_largura
        ldraw.line([(px, 0), (px, 1)], fill=(255, 255, 255, a_linha))
        gdraw.line([(pad + px, pad - 1), (pad + px, pad + 1)], fill=(235, 243, 255, a_glow))

    camada_glow = camada_glow.filter(ImageFilter.GaussianBlur(radius=6))
    base_rgba.alpha_composite(camada_glow, (centro_x - meia_largura - pad, y - pad))
    base_rgba.alpha_composite(camada_linha, (centro_x - meia_largura, y))


def _desenhar_card_glass(
    base_rgba: Image.Image,
    caixa: tuple[int, int, int, int],
    *,
    raio: int,
    fill_topo_rgba: tuple[int, int, int, int],
    fill_base_rgba: tuple[int, int, int, int],
    borda_rgba: tuple[int, int, int, int],
    largura_borda: int = 2,
    reflexo_diagonal: bool = True,
    flare_topo: bool = False,
    flare_base: bool = False,
    barra_esquerda: bool = False,
    com_sombra: bool = True,
) -> None:
    """Desenha painel glassmorphism 'vidro fumê lapidado' com gradiente, reflexo especular e flares."""
    from PIL import Image, ImageDraw, ImageFilter

    x0, y0, x1, y1 = caixa
    larg = max(1, x1 - x0)
    alt = max(1, y1 - y0)

    if com_sombra:
        pad = 24
        sombra = Image.new("RGBA", (larg + pad * 2, alt + pad * 2), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(sombra)
        sdraw.rounded_rectangle(
            (pad, pad + 7, pad + larg - 1, pad + alt + 6),
            radius=raio,
            fill=(0, 0, 0, 175),
        )
        sombra = sombra.filter(ImageFilter.GaussianBlur(radius=11))
        base_rgba.alpha_composite(sombra, (x0 - pad, y0 - pad))

    # Máscara arredondada com supersampling 2x
    escala = 2
    mask_hi = Image.new("L", (larg * escala, alt * escala), 0)
    mdraw = ImageDraw.Draw(mask_hi)
    mdraw.rounded_rectangle((0, 0, larg * escala - 1, alt * escala - 1), radius=raio * escala, fill=255)
    mask = mask_hi.resize((larg, alt), Image.Resampling.LANCZOS)

    # Preenchimento vidro fumê com gradiente vertical translúcido
    grad_fill = _criar_gradiente_vertical_rgba(larg, alt, fill_topo_rgba, fill_base_rgba)

    # Reflexo diagonal especular ultra-sutil no canto superior esquerdo, recortado pela máscara
    if reflexo_diagonal:
        espec = Image.new("RGBA", (larg, alt), (0, 0, 0, 0))
        edraw = ImageDraw.Draw(espec)
        edraw.polygon(
            [(0, 0), (int(larg * 0.56), 0), (int(larg * 0.24), alt), (0, alt)],
            fill=(255, 255, 255, 11),
        )
        edraw.polygon(
            [(0, 0), (int(larg * 0.30), 0), (0, int(alt * 0.65))],
            fill=(255, 255, 255, 9),
        )
        grad_fill = Image.alpha_composite(grad_fill, espec)

    camada = Image.new("RGBA", (larg, alt), (0, 0, 0, 0))
    camada.paste(grad_fill, (0, 0), mask)

    # Borda metálica + fino chanfro interno superior
    cdraw = ImageDraw.Draw(camada)
    if largura_borda > 0:
        cdraw.rounded_rectangle(
            (0, 0, larg - 1, alt - 1),
            radius=raio,
            outline=borda_rgba,
            width=largura_borda,
        )

    if barra_esquerda:
        bh = max(12, alt - 34)
        barra_grad = _criar_gradiente_vertical_multistop(5, bh, GRAD_TEXTO_CROMO).convert("RGBA")
        camada.alpha_composite(barra_grad, (15, 17))

    base_rgba.alpha_composite(camada, (x0, y0))

    # Flares luminosos nas bordas superior e inferior
    mx = (x0 + x1) // 2
    meia_flare = min(210, larg // 3)
    if flare_topo:
        _desenhar_flare_borda(base_rgba, mx, y0, meia_flare, alpha_max=215)
    if flare_base:
        _desenhar_flare_borda(base_rgba, mx, y1 - 2, int(meia_flare * 0.85), alpha_max=165)


def _desenhar_texto_metalico(
    base_rgba: Image.Image,
    pecas: Sequence[tuple[str, ImageFont.ImageFont, int, int]],
    *,
    centro_x: int | None = None,
    x_esquerda: int | None = None,
    y_topo: int,
    largura_total: int,
    altura_total: int,
    sombra_offset_y: int = 10,
    sombra_blur: int = 16,
    com_glow: bool = False,
) -> None:
    """Renderiza tipografia com curva Cromo Real multi-stop, drop-shadow profundo e glow radial suave."""
    from PIL import Image, ImageDraw, ImageFilter

    pad = 44 if com_glow else 28
    w_box = max(1, largura_total) + pad * 2
    h_box = max(1, altura_total) + pad * 2

    if centro_x is not None:
        dest_x = centro_x - largura_total // 2 - pad
    else:
        dest_x = (x_esquerda or 0) - pad
    dest_y = y_topo - pad

    # Glow radial prateado bem suave no fundo logo atrás do preço para fazê-lo saltar do card
    if com_glow:
        glow = Image.new("RGBA", (w_box, h_box), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        gdraw.ellipse(
            (pad - 18, pad - 10, pad + largura_total + 18, pad + altura_total + 14),
            fill=(220, 230, 246, 36),
        )
        glow = glow.filter(ImageFilter.GaussianBlur(radius=30))
        _alpha_composite_seguro(base_rgba, glow, dest_x, dest_y)

    mascara = Image.new("L", (w_box, h_box), 0)
    mdraw = ImageDraw.Draw(mascara)
    for texto, font, px, py in pecas:
        _, _, ox, oy = _medir_texto(mdraw, texto, font)
        mdraw.text((pad + px - ox, pad + py - oy), texto, font=font, fill=255)

    # Drop-shadow escuro profundo a partir da máscara do texto
    sombra = Image.new("RGBA", (w_box, h_box), (0, 0, 0, 0))
    preto_solido = Image.new("RGBA", (w_box, h_box), (0, 0, 0, 235))
    sombra.paste(preto_solido, (0, sombra_offset_y), mascara)
    sombra = sombra.filter(ImageFilter.GaussianBlur(radius=sombra_blur))

    # Curva metálica Cromo Real aplicada estritamente sobre o texto
    grad = _criar_gradiente_vertical_multistop(
        max(1, largura_total), max(1, altura_total), GRAD_TEXTO_CROMO
    ).convert("RGBA")
    camada_grad = Image.new("RGBA", (w_box, h_box), (0, 0, 0, 0))
    camada_grad.paste(grad, (pad, pad))

    texto_metal = Image.new("RGBA", (w_box, h_box), (0, 0, 0, 0))
    texto_metal.paste(camada_grad, (0, 0), mascara)

    composto = Image.alpha_composite(sombra, texto_metal)
    _alpha_composite_seguro(base_rgba, composto, dest_x, dest_y)


def _montar_pecas_vitrine_preco(
    draw: ImageDraw.ImageDraw,
    item: dict[str, Any],
    largura_max: int,
) -> tuple[list[tuple[str, ImageFont.ImageFont, int, int]], int, int, str | None]:
    """Monta peças tipográficas com kerning óptico preciso para o preço/desconto no Hero."""
    tipo = item["tipo_desconto"]
    valor = item["valor_beneficio"]

    if tipo in ("PRECO_FIXO", "VALOR_DESCONTO"):
        reais_str = _fmt_reais(valor)
        parte_int, parte_cent = reais_str.split(",")
        prefixo = "R$" if tipo == "PRECO_FIXO" else "-R$"
        cent_str = f",{parte_cent}"

        tam_int = 158 if tipo == "PRECO_FIXO" else 138
        while tam_int >= 70:
            escala = tam_int / 158.0
            f_pref = _carregar_fonte("Montserrat-Bold.ttf", max(26, int(round(46 * escala))))
            f_int = _carregar_fonte("Montserrat-ExtraBold.ttf", tam_int)
            f_cent = _carregar_fonte("Montserrat-Bold.ttf", max(28, int(round(56 * escala))))

            w_p, h_p, _, _ = _medir_texto(draw, prefixo, f_pref)
            w_i, h_i, _, _ = _medir_texto(draw, parte_int, f_int)
            w_c, h_c, _, _ = _medir_texto(draw, cent_str, f_cent)
            gap_l = max(6, int(round(10 * escala)))
            gap_r = max(3, int(round(4 * escala)))
            larg_tot = w_p + gap_l + w_i + gap_r + w_c
            if larg_tot <= largura_max or tam_int <= 70:
                y_pref = max(6, int(round(20 * escala)))
                y_cent = max(4, int(round(16 * escala)))
                pecas = [
                    (prefixo, f_pref, 0, y_pref),
                    (parte_int, f_int, w_p + gap_l, 0),
                    (cent_str, f_cent, w_p + gap_l + w_i + gap_r, y_cent),
                ]
                sub = "DE DESCONTO" if tipo == "VALOR_DESCONTO" else None
                return pecas, larg_tot, max(h_i, y_pref + h_p, y_cent + h_c), sub
            tam_int -= 6

    if tipo == "PERCENTUAL":
        pct_str = f"{_fmt_percentual(valor)}%"
        off_str = "OFF"
        tam_pct = 146
        while tam_pct >= 70:
            escala = tam_pct / 146.0
            f_pct = _carregar_fonte("Montserrat-ExtraBold.ttf", tam_pct)
            f_off = _carregar_fonte("Montserrat-ExtraBold.ttf", max(28, int(round(56 * escala))))
            w_p, h_p, _, _ = _medir_texto(draw, pct_str, f_pct)
            w_o, h_o, _, _ = _medir_texto(draw, off_str, f_off)
            gap = max(8, int(round(12 * escala)))
            larg_tot = w_p + gap + w_o
            if larg_tot <= largura_max or tam_pct <= 70:
                y_off = max(0, h_p - h_o - int(round(h_p * 0.06)))
                pecas = [
                    (pct_str, f_pct, 0, 0),
                    (off_str, f_off, w_p + gap, y_off),
                ]
                return pecas, larg_tot, max(h_p, y_off + h_o), None
            tam_pct -= 6

    # Fallback genérico seguro
    texto = item["beneficio"] or "OFERTA"
    font, linhas = _ajustar_fonte_texto(draw, texto, "Montserrat-ExtraBold.ttf", 88, 42, largura_max, max_linhas=1)
    w, h, _, _ = _medir_texto(draw, linhas[0], font)
    return [(linhas[0], font, 0, 0)], w, h, None


@lru_cache(maxsize=4)
def _carregar_fundo_base(caminho_str: str) -> Image.Image | None:
    caminho = Path(caminho_str)
    if not caminho.is_file():
        return None
    from PIL import Image

    try:
        with Image.open(caminho) as aberta:
            foto = aberta.convert("RGB")
            if foto.size != (LARGURA, ALTURA):
                foto = foto.resize((LARGURA, ALTURA), Image.Resampling.LANCZOS)
            return foto.copy()
    except OSError:
        return None


def _criar_fundo_procedural_carbono() -> Image.Image:
    """Fallback procedural preto carbono quando a fotografia de estúdio não está disponível."""
    from PIL import Image, ImageDraw

    grad_l = Image.radial_gradient("L").resize((LARGURA, ALTURA), Image.Resampling.BILINEAR)
    img_centro = Image.new("RGB", (LARGURA, ALTURA), COR_FUNDO_CENTRO)
    img_borda = Image.new("RGB", (LARGURA, ALTURA), COR_FUNDO_BORDA)
    base = Image.composite(img_borda, img_centro, grad_l).convert("RGBA")

    tile = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    td.rectangle((0, 0, 3, 1), fill=(255, 255, 255, 9))
    td.rectangle((4, 4, 7, 5), fill=(255, 255, 255, 9))
    td.rectangle((0, 2, 3, 3), fill=(0, 0, 0, 12))
    td.rectangle((4, 6, 7, 7), fill=(0, 0, 0, 12))

    bloco = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    for bx in range(0, 64, 8):
        for by in range(0, 64, 8):
            bloco.paste(tile, (bx, by))
    textura = Image.new("RGBA", (LARGURA, ALTURA), (0, 0, 0, 0))
    for tx in range(0, LARGURA, 64):
        for ty in range(0, ALTURA, 64):
            textura.paste(bloco, (tx, ty))
    return Image.alpha_composite(base, textura)


def _criar_fundo_editorial(fundo_path: Path | None = None) -> Image.Image:
    """Carrega fundo cinematográfico 3D com controle suave do holofote no topo/centro."""
    from PIL import Image, ImageDraw, ImageFilter

    caminho = FUNDO_BARBEARIA_PATH if fundo_path is None else fundo_path
    foto = _carregar_fundo_base(str(caminho))
    if foto is None:
        return _criar_fundo_procedural_carbono()

    base = foto.convert("RGBA")

    # Controle suave de contraste no topo/centro para domar o holofote sem apagar navalha, cadeira e fumaça
    overlay = Image.new("RGBA", (LARGURA, ALTURA), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    # Véu escuro suave no topo-centro atrás da logo
    odraw.ellipse((230, -40, 850, 360), fill=(6, 8, 12, 130))
    # Suave vinheta central atrás da área editorial
    odraw.ellipse((150, 260, 930, 890), fill=(6, 8, 12, 75))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=60))
    return Image.alpha_composite(base, overlay)


def _desenhar_moldura_sutil(base_rgba: Image.Image) -> None:
    """Moldura ultra-sutil prata semitransparente nas extremidades sem competir com a foto."""
    from PIL import Image, ImageDraw

    camada = Image.new("RGBA", (LARGURA, ALTURA), (0, 0, 0, 0))
    draw = ImageDraw.Draw(camada)
    draw.rectangle((26, 26, LARGURA - 27, ALTURA - 27), outline=(210, 216, 224, 90), width=1)

    comp = 26
    for cx, cy, sx, sy in (
        (26, 26, 1, 1),
        (LARGURA - 27, 26, -1, 1),
        (26, ALTURA - 27, 1, -1),
        (LARGURA - 27, ALTURA - 27, -1, -1),
    ):
        draw.line([(cx, cy), (cx + sx * comp, cy)], fill=(230, 236, 244, 175), width=2)
        draw.line([(cx, cy), (cx, cy + sy * comp)], fill=(230, 236, 244, 175), width=2)
    base_rgba.alpha_composite(camada)


def _aplicar_logo_flutuante(
    base_rgba: Image.Image,
    caminho: Path,
    *,
    centro_x: int,
    y_topo: int,
    altura_alvo: int,
) -> int | None:
    """Cola a logo RGBA transparente flutuando sobre o fundo com drop-shadow real e halo sutil."""
    if not caminho.is_file():
        return None
    from PIL import Image, ImageDraw, ImageFilter

    try:
        with Image.open(caminho) as aberta:
            logo = aberta.convert("RGBA")
    except OSError:
        return None

    escala = altura_alvo / max(1, logo.height)
    nova_larg = max(1, int(round(logo.width * escala)))
    altura_efetiva = altura_alvo
    max_larg = LARGURA - 120
    if nova_larg > max_larg:
        escala = max_larg / max(1, logo.width)
        nova_larg = max_larg
        altura_efetiva = max(1, int(round(logo.height * escala)))
    logo_redim = logo.resize((nova_larg, altura_efetiva), Image.Resampling.LANCZOS)

    pad = 42
    cw = nova_larg + pad * 2
    ch = altura_efetiva + pad * 2

    # Halo radial prateado muito discreto + halo escuro atrás para separar com brilho de estúdio
    halo_prata = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    hpdraw = ImageDraw.Draw(halo_prata)
    hpdraw.ellipse((pad - 20, pad - 12, pad + nova_larg + 20, pad + altura_efetiva + 16), fill=(220, 230, 245, 38))
    halo_prata = halo_prata.filter(ImageFilter.GaussianBlur(radius=28))

    # Drop-shadow suave gerado a partir do próprio canal alpha da logo
    alpha = logo_redim.getchannel("A")
    sombra = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    preto = Image.new("RGBA", (nova_larg, altura_efetiva), (0, 0, 0, 225))
    sombra.paste(preto, (pad, pad + 7), alpha)
    sombra = sombra.filter(ImageFilter.GaussianBlur(radius=12))

    composto = Image.alpha_composite(halo_prata, sombra)
    composto.alpha_composite(logo_redim, (pad, pad))

    _alpha_composite_seguro(base_rgba, composto, centro_x - cw // 2, y_topo - pad)
    return y_topo + altura_efetiva


def _desenhar_linha_gradiente_horizontal(
    base_rgba: Image.Image,
    x0: int,
    x1: int,
    y: int,
    *,
    desvanecer_esquerda: bool = True,
    desvanecer_direita: bool = True,
    alpha_max: int = 165,
    espessura: int = 2,
) -> None:
    from PIL import Image, ImageDraw

    larg = max(1, x1 - x0)
    camada = Image.new("RGBA", (larg, espessura), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(camada)
    for dx in range(larg):
        t = dx / max(1, larg - 1)
        if desvanecer_esquerda and desvanecer_direita:
            fator = 1.0 - abs(t - 0.5) * 2.0
        elif desvanecer_esquerda:
            fator = t
        elif desvanecer_direita:
            fator = 1.0 - t
        else:
            fator = 1.0
        alpha = int(round(alpha_max * max(0.0, fator) ** 0.9))
        cdraw.line([(dx, 0), (dx, espessura - 1)], fill=(224, 232, 242, alpha))
    base_rgba.alpha_composite(camada, (x0, y))


def _desenhar_cabecalho_editorial(
    base_rgba: Image.Image,
    draw: ImageDraw.ImageDraw,
    nome_barbearia: str,
    data_local: date,
    qtd_promocoes: int,
    *,
    logo_path: Path | None = None,
) -> int:
    cx = LARGURA // 2
    caminho_logo = LOGO_BARBEARIA_PATH if logo_path is None else logo_path
    altura_logo = 228 if qtd_promocoes == 1 else 188
    y_logo_topo = 60 if qtd_promocoes == 1 else 54

    y_fim_logo = _aplicar_logo_flutuante(
        base_rgba,
        caminho_logo,
        centro_x=cx,
        y_topo=y_logo_topo,
        altura_alvo=altura_logo,
    )

    if y_fim_logo is None:
        # Fallback tipográfico elegante caso a logo não exista
        nome_limpo = _sanitizar_texto(nome_barbearia) or "Barbearia"
        font_nome, linhas_nome = _ajustar_fonte_texto(
            draw, nome_limpo, "PlayfairDisplay-Bold.ttf", 54, 34, 820, max_linhas=1
        )
        alt_nome = _desenhar_centralizado(draw, linhas_nome[0], cx, 82, font_nome, COR_PRATA_BRILHO, sombra=True)
        y_faixa = 82 + alt_nome + 34
    else:
        y_faixa = y_fim_logo + (26 if qtd_promocoes == 1 else 20)

    # Faixa editorial da data: linhas suaves + losangos + texto com letter-spacing
    dia_pt = DIAS_SEMANA_PT[data_local.weekday()]
    prefixo = "OFERTA DE HOJE" if qtd_promocoes == 1 else "OFERTAS DE HOJE"
    texto_data = f"{prefixo}  •  {dia_pt}, {data_local.strftime('%d/%m')}"
    font_data = _carregar_fonte("Montserrat-Bold.ttf", 20 if qtd_promocoes == 1 else 19)
    tracking = 3
    larg_txt, alt_txt = _medir_texto_espacado(draw, texto_data, font_data, tracking)

    _desenhar_centralizado(
        draw,
        texto_data,
        cx,
        y_faixa,
        font_data,
        COR_PRATA_BRILHO,
        tracking=tracking,
        sombra=True,
    )

    y_meio = y_faixa + alt_txt // 2
    x_txt_esq = cx - larg_txt // 2
    x_txt_dir = cx + larg_txt // 2
    los_esq = x_txt_esq - 18
    los_dir = x_txt_dir + 18

    for lx in (los_esq, los_dir):
        draw.polygon(
            [(lx, y_meio - 4), (lx + 4, y_meio), (lx, y_meio + 4), (lx - 4, y_meio)],
            fill=(226, 234, 244, 220),
        )

    linha_esq_x0 = max(120, los_esq - 135)
    linha_dir_x1 = min(LARGURA - 120, los_dir + 135)
    if los_esq - 10 > linha_esq_x0:
        _desenhar_linha_gradiente_horizontal(
            base_rgba, linha_esq_x0, los_esq - 10, y_meio, desvanecer_esquerda=True, desvanecer_direita=False
        )
    if linha_dir_x1 > los_dir + 10:
        _desenhar_linha_gradiente_horizontal(
            base_rgba, los_dir + 10, linha_dir_x1, y_meio, desvanecer_esquerda=False, desvanecer_direita=True
        )

    return y_faixa + alt_txt


def _desenhar_layout_hero_editorial(
    base_rgba: Image.Image,
    draw: ImageDraw.ImageDraw,
    item: dict[str, Any],
    y_topo_area: int,
    y_base_area: int,
) -> None:
    cx = LARGURA // 2
    larg_card = 804
    card_x0 = cx - larg_card // 2
    card_x1 = cx + larg_card // 2
    largura_interna = larg_card - 96

    # Medição prévia dos elementos para dimensionar o painel Glassmorphism de forma proporcional e compacta
    font_cat = _carregar_fonte("Montserrat-Bold.ttf", 18)
    _, alt_cat = _medir_texto_espacado(draw, item["categoria"], font_cat, 4)

    font_titulo, linhas_titulo = _ajustar_fonte_texto(
        draw, item["titulo"], "PlayfairDisplay-Bold.ttf", 62, 38, largura_interna, max_linhas=2
    )
    alt_linha_titulo = _medir_texto(draw, "Ag", font_titulo)[1]
    esp_titulo = 10
    alt_bloco_titulo = len(linhas_titulo) * alt_linha_titulo + max(0, len(linhas_titulo) - 1) * esp_titulo

    pecas_preco, larg_preco, alt_preco, sub_preco = _montar_pecas_vitrine_preco(
        draw, item, largura_interna - 16
    )
    font_sub_preco = _carregar_fonte("Montserrat-Bold.ttf", 18)
    alt_sub_preco = _medir_texto(draw, sub_preco, font_sub_preco)[1] if sub_preco else 0

    font_itens, linhas_itens = _ajustar_fonte_texto(
        draw, item["itens"], "Montserrat-SemiBold.ttf", 26, 20, largura_interna, max_linhas=2
    )
    alt_linha_itens = _medir_texto(draw, "Ag", font_itens)[1]
    alt_bloco_itens = len(linhas_itens) * alt_linha_itens + max(0, len(linhas_itens) - 1) * 8

    font_meta = _carregar_fonte("Montserrat-SemiBold.ttf", 20)
    linhas_meta: list[str] = []
    alt_bloco_meta = 0
    if item["meta"]:
        linhas_meta, _ = _quebrar_linhas(draw, item["meta"], font_meta, largura_interna, max_linhas=2)
        alt_lm = _medir_texto(draw, "Ag", font_meta)[1]
        alt_bloco_meta = len(linhas_meta) * alt_lm + max(0, len(linhas_meta) - 1) * 6

    font_desc = _carregar_fonte("Montserrat-Regular.ttf", 19)
    linhas_desc: list[str] = []
    alt_bloco_desc = 0
    if item["descricao"]:
        linhas_desc, _ = _quebrar_linhas(draw, item["descricao"], font_desc, largura_interna - 24, max_linhas=2)
        alt_ld = _medir_texto(draw, "Ag", font_desc)[1]
        alt_bloco_desc = len(linhas_desc) * alt_ld + max(0, len(linhas_desc) - 1) * 6

    # Soma das alturas internas + espaçamentos equilibrados
    gap_cat_tit = 14
    gap_tit_preco = 22
    gap_preco_div = 24
    gap_div_itens = 22
    altura_conteudo = (
        alt_cat
        + gap_cat_tit
        + alt_bloco_titulo
        + gap_tit_preco
        + alt_preco
        + (8 + alt_sub_preco if sub_preco else 0)
        + gap_preco_div
        + 2
        + gap_div_itens
        + alt_bloco_itens
    )
    if linhas_meta:
        altura_conteudo += 16 + alt_bloco_meta
    if linhas_desc:
        altura_conteudo += 12 + alt_bloco_desc

    espaco_disp = y_base_area - y_topo_area
    pad_v = 44
    altura_card = min(espaco_disp - 24, max(370, altura_conteudo + pad_v * 2))
    card_y0 = y_topo_area + max(12, (espaco_disp - altura_card) // 2)
    card_y1 = card_y0 + altura_card

    _desenhar_card_glass(
        base_rgba,
        (card_x0, card_y0, card_x1, card_y1),
        raio=24,
        fill_topo_rgba=(16, 20, 27, 178),
        fill_base_rgba=(8, 10, 14, 212),
        borda_rgba=(220, 228, 238, 132),
        largura_borda=2,
        reflexo_diagonal=True,
        flare_topo=True,
        flare_base=True,
    )

    y_cur = card_y0 + max(24, (altura_card - altura_conteudo) // 2)

    # 1) Etiqueta de categoria
    _desenhar_centralizado(draw, item["categoria"], cx, y_cur, font_cat, (168, 178, 192, 240), tracking=4)
    y_cur += alt_cat + gap_cat_tit

    # 2) Título em branco puro com sombra suave
    for idx, linha in enumerate(linhas_titulo):
        _desenhar_centralizado(draw, linha, cx, y_cur, font_titulo, (*COR_BRANCO, 255), sombra=True)
        y_cur += alt_linha_titulo + (esp_titulo if idx + 1 < len(linhas_titulo) else 0)
    y_cur += gap_tit_preco

    # 3) Vitrine editorial do preço/desconto em Cromo Real + glow radial + drop-shadow profundo
    _desenhar_texto_metalico(
        base_rgba,
        pecas_preco,
        centro_x=cx,
        y_topo=y_cur,
        largura_total=larg_preco,
        altura_total=alt_preco,
        sombra_offset_y=10,
        sombra_blur=16,
        com_glow=True,
    )
    y_cur += alt_preco
    if sub_preco:
        y_cur += 8
        _desenhar_centralizado(draw, sub_preco, cx, y_cur, font_sub_preco, (206, 214, 226, 240), tracking=4)
        y_cur += alt_sub_preco

    # 4) Linha luminosa prata separadora
    y_cur += gap_preco_div
    _desenhar_linha_gradiente_horizontal(
        base_rgba, cx - 220, cx + 220, y_cur, desvanecer_esquerda=True, desvanecer_direita=True, alpha_max=170
    )
    y_cur += 2 + gap_div_itens

    # 5) Itens com separador " • " (sem prefixo redundante)
    for idx, linha in enumerate(linhas_itens):
        _desenhar_centralizado(draw, linha, cx, y_cur, font_itens, (236, 239, 244, 255), sombra=True)
        y_cur += alt_linha_itens + (8 if idx + 1 < len(linhas_itens) else 0)

    # 6) Horário / profissionais
    if linhas_meta:
        y_cur += 16
        alt_lm = _medir_texto(draw, "Ag", font_meta)[1]
        for idx, linha in enumerate(linhas_meta):
            _desenhar_centralizado(draw, linha, cx, y_cur, font_meta, (184, 194, 207, 245))
            y_cur += alt_lm + (6 if idx + 1 < len(linhas_meta) else 0)

    # 7) Descrição curta
    if linhas_desc:
        y_cur += 12
        alt_ld = _medir_texto(draw, "Ag", font_desc)[1]
        for idx, linha in enumerate(linhas_desc):
            _desenhar_centralizado(draw, linha, cx, y_cur, font_desc, (162, 172, 186, 235))
            y_cur += alt_ld + (6 if idx + 1 < len(linhas_desc) else 0)


def _desenhar_card_empilhado_editorial(
    base_rgba: Image.Image,
    draw: ImageDraw.ImageDraw,
    item: dict[str, Any],
    caixa: tuple[int, int, int, int],
    *,
    compacto: bool,
) -> None:
    x0, y0, x1, y1 = caixa
    altura = y1 - y0
    raio = 18 if compacto else 20

    _desenhar_card_glass(
        base_rgba,
        caixa,
        raio=raio,
        fill_topo_rgba=(16, 20, 27, 182),
        fill_base_rgba=(8, 10, 14, 214),
        borda_rgba=(212, 220, 232, 122),
        largura_borda=2,
        reflexo_diagonal=True,
        flare_topo=True,
        flare_base=False,
        barra_esquerda=True,
    )

    # Selo vidro claro lapidado à direita com tipografia Cromo Real em destaque
    selo_w = 248 if compacto else 268
    selo_h = min(altura - 30, 88 if compacto else 114)
    sx1 = x1 - 24
    sx0 = sx1 - selo_w
    sy0 = y0 + (altura - selo_h) // 2
    sy1 = sy0 + selo_h

    _desenhar_card_glass(
        base_rgba,
        (sx0, sy0, sx1, sy1),
        raio=16,
        fill_topo_rgba=(255, 255, 255, 18),
        fill_base_rgba=(255, 255, 255, 8),
        borda_rgba=(226, 234, 245, 138),
        largura_borda=1,
        reflexo_diagonal=False,
        flare_topo=True,
        flare_base=False,
        com_sombra=False,
    )

    font_preco, linhas_preco = _ajustar_fonte_texto(
        draw,
        item["beneficio"],
        "Montserrat-ExtraBold.ttf",
        38 if compacto else 46,
        24,
        selo_w - 28,
        max_linhas=1,
    )
    txt_preco = linhas_preco[0]
    w_pr, h_pr, _, _ = _medir_texto(draw, txt_preco, font_preco)
    sub_selo = (
        "NO COMBO"
        if item["tipo_alvo"] == "COMBO"
        else ("DE DESCONTO" if item["tipo_desconto"] == "VALOR_DESCONTO" else None)
    )
    if compacto:
        sub_selo = None

    if sub_selo:
        font_sub = _carregar_fonte("Montserrat-Bold.ttf", 13)
        _, h_sub = _medir_texto_espacado(draw, sub_selo, font_sub, 2)
        bloco_h = h_pr + 10 + h_sub
        y_pr = sy0 + (selo_h - bloco_h) // 2
        _desenhar_texto_metalico(
            base_rgba,
            [(txt_preco, font_preco, 0, 0)],
            centro_x=(sx0 + sx1) // 2,
            y_topo=y_pr,
            largura_total=w_pr,
            altura_total=h_pr,
            sombra_offset_y=6,
            sombra_blur=10,
            com_glow=False,
        )
        _desenhar_centralizado(
            draw, sub_selo, (sx0 + sx1) // 2, y_pr + h_pr + 10, font_sub, (194, 204, 218, 235), tracking=2
        )
    else:
        y_pr = sy0 + (selo_h - h_pr) // 2
        _desenhar_texto_metalico(
            base_rgba,
            [(txt_preco, font_preco, 0, 0)],
            centro_x=(sx0 + sx1) // 2,
            y_topo=y_pr,
            largura_total=w_pr,
            altura_total=h_pr,
            sombra_offset_y=6,
            sombra_blur=10,
            com_glow=False,
        )

    # Coluna esquerda: categoria (não-compacto) + título branco puro + itens + horário/descrição
    tx0 = x0 + 38
    largura_texto = (sx0 - 22) - tx0

    font_cat = _carregar_fonte("Montserrat-Bold.ttf", 13)
    mostrar_cat = not compacto
    alt_cat = _medir_texto(draw, "AG", font_cat)[1] if mostrar_cat else 0

    font_titulo, linhas_titulo = _ajustar_fonte_texto(
        draw,
        item["titulo"],
        "PlayfairDisplay-Bold.ttf",
        29 if compacto else 37,
        22 if compacto else 25,
        largura_texto,
        max_linhas=1 if compacto else 2,
    )
    alt_t = _medir_texto(draw, "Ag", font_titulo)[1]

    font_itens = _carregar_fonte("Montserrat-SemiBold.ttf", 18 if compacto else 21)
    linhas_itens, _ = _quebrar_linhas(
        draw, item["itens"], font_itens, largura_texto, max_linhas=1 if compacto else 2
    )
    alt_i = _medir_texto(draw, "Ag", font_itens)[1]

    font_extra = _carregar_fonte("Montserrat-Regular.ttf", 16 if compacto else 18)
    alt_e = _medir_texto(draw, "Ag", font_extra)[1]
    linhas_meta: list[str] = []
    linhas_desc: list[str] = []
    if item["meta"]:
        linhas_meta, _ = _quebrar_linhas(draw, item["meta"], font_extra, largura_texto, max_linhas=1)
    if item["descricao"] and (not compacto or not linhas_meta):
        linhas_desc, _ = _quebrar_linhas(draw, item["descricao"], font_extra, largura_texto, max_linhas=1)

    gap_t = 6
    gap_bloco = 8 if compacto else 11
    altura_bloco = (
        (alt_cat + 8 if mostrar_cat else 0)
        + len(linhas_titulo) * alt_t
        + max(0, len(linhas_titulo) - 1) * gap_t
        + gap_bloco
        + len(linhas_itens) * alt_i
        + max(0, len(linhas_itens) - 1) * 5
    )
    if linhas_meta:
        altura_bloco += 8 + alt_e
    if linhas_desc:
        altura_bloco += 6 + alt_e

    y_cur = y0 + max(14, (altura - altura_bloco) // 2)
    if mostrar_cat:
        _desenhar_texto_espacado(draw, item["categoria"], tx0, y_cur, font_cat, (166, 176, 190, 235), 3)
        y_cur += alt_cat + 8

    for idx, linha in enumerate(linhas_titulo):
        _, _, ox, oy = _medir_texto(draw, linha, font_titulo)
        draw.text((tx0 - ox, y_cur - oy + 2), linha, font=font_titulo, fill=(0, 0, 0, 165))
        draw.text((tx0 - ox, y_cur - oy), linha, font=font_titulo, fill=(*COR_BRANCO, 255))
        y_cur += alt_t + (gap_t if idx + 1 < len(linhas_titulo) else 0)

    y_cur += gap_bloco
    for idx, linha in enumerate(linhas_itens):
        _, _, ox, oy = _medir_texto(draw, linha, font_itens)
        draw.text((tx0 - ox, y_cur - oy), linha, font=font_itens, fill=(224, 230, 238, 250))
        y_cur += alt_i + (5 if idx + 1 < len(linhas_itens) else 0)

    if linhas_meta:
        y_cur += 8
        _, _, ox, oy = _medir_texto(draw, linhas_meta[0], font_extra)
        draw.text((tx0 - ox, y_cur - oy), linhas_meta[0], font=font_extra, fill=(198, 208, 222, 245))
        y_cur += alt_e

    if linhas_desc:
        y_cur += 6
        _, _, ox, oy = _medir_texto(draw, linhas_desc[0], font_extra)
        draw.text((tx0 - ox, y_cur - oy), linhas_desc[0], font=font_extra, fill=(158, 168, 182, 235))


def _desenhar_layout_empilhado_editorial(
    base_rgba: Image.Image,
    draw: ImageDraw.ImageDraw,
    itens: Sequence[dict[str, Any]],
    y_topo_area: int,
    y_base_area: int,
) -> None:
    cx = LARGURA // 2
    larg_card = 816
    x0 = cx - larg_card // 2
    x1 = cx + larg_card // 2
    total = len(itens)
    exibidos = list(itens[:3])
    restantes = total - len(exibidos)

    area_y0 = y_topo_area + 20
    area_y1 = y_base_area - 14
    altura_total = area_y1 - area_y0

    if len(exibidos) == 2:
        gap = 22
        alt_card = min(252, (altura_total - gap) // 2)
        bloco_h = 2 * alt_card + gap
        y_cur = area_y0 + max(0, (altura_total - bloco_h) // 2)
        for item in exibidos:
            _desenhar_card_empilhado_editorial(
                base_rgba, draw, item, (x0, y_cur, x1, y_cur + alt_card), compacto=False
            )
            y_cur += alt_card + gap
        return

    # 3 cards (com ou sem faixa "+ N outra(s) oferta(s)")
    faixa_h = 46 if restantes > 0 else 0
    gap = 12 if restantes > 0 else 16
    espaco_faixa = (faixa_h + 12) if restantes > 0 else 0
    altura_cards = altura_total - espaco_faixa
    alt_card = (altura_cards - 2 * gap) // 3
    bloco_h = 3 * alt_card + 2 * gap + espaco_faixa
    y_cur = area_y0 + max(0, (altura_total - bloco_h) // 2)

    for item in exibidos:
        _desenhar_card_empilhado_editorial(
            base_rgba, draw, item, (x0, y_cur, x1, y_cur + alt_card), compacto=True
        )
        y_cur += alt_card + gap

    if restantes > 0:
        fy0 = y_cur
        fy1 = fy0 + faixa_h
        _desenhar_card_glass(
            base_rgba,
            (x0, fy0, x1, fy1),
            raio=15,
            fill_topo_rgba=(16, 20, 27, 178),
            fill_base_rgba=(8, 10, 14, 206),
            borda_rgba=(200, 210, 224, 120),
            largura_borda=1,
            reflexo_diagonal=False,
        )
        texto_extra = (
            "+ 1 outra oferta hoje na barbearia"
            if restantes == 1
            else f"+ {restantes} outras ofertas hoje na barbearia"
        )
        font_faixa = _carregar_fonte("Montserrat-SemiBold.ttf", 20)
        _, alt_f = _medir_texto_espacado(draw, texto_extra, font_faixa, 1)
        _desenhar_centralizado(
            draw, texto_extra, cx, fy0 + (faixa_h - alt_f) // 2, font_faixa, (*COR_PRATA_BRILHO, 250), tracking=1
        )


def _desenhar_rodape_flyer(
    base_rgba: Image.Image,
    draw: ImageDraw.ImageDraw,
    endereco: str | None,
) -> None:
    cx = LARGURA // 2
    end_limpo = _sanitizar_texto(endereco)
    tem_endereco = bool(end_limpo) and end_limpo.lower() != ENDERECO_PLACEHOLDER

    texto_cta = "AGENDE JÁ O SEU HORÁRIO  ›"
    font_cta = _carregar_fonte("Montserrat-ExtraBold.ttf", 22)
    tracking = 2
    larg_cta, alt_cta = _medir_texto_espacado(draw, texto_cta, font_cta, tracking)

    btn_w = max(476, larg_cta + 86)
    btn_h = 58
    bx0 = cx - btn_w // 2
    bx1 = cx + btn_w // 2
    by0 = 924 if tem_endereco else 946
    by1 = by0 + btn_h

    _desenhar_pilula_cromada(
        base_rgba,
        (bx0, by0, bx1, by1),
        raio=btn_h // 2,
        paradas=GRAD_CTA_PRATA,
        cor_borda=(255, 255, 255, 240),
        largura_borda=2,
        com_glow=True,
    )
    _desenhar_centralizado(
        draw,
        texto_cta,
        cx,
        by0 + (btn_h - alt_cta) // 2,
        font_cta,
        (*COR_PRETO_TEXTO, 255),
        tracking=tracking,
    )

    if tem_endereco:
        font_end = _carregar_fonte("Montserrat-Regular.ttf", 19)
        end_trunc = _truncar_linha(draw, end_limpo, font_end, 820)
        _desenhar_centralizado(draw, end_trunc, cx, by1 + 16, font_end, (192, 200, 212, 235), sombra=True)


def formatar_legenda_banner_dia(
    nome_barbearia: str,
    data_local: date,
    qtd_promocoes: int,
    *,
    novidade: bool = False,
) -> str:
    """Formata legenda curta enviada abaixo do banner no WhatsApp."""
    if not isinstance(data_local, date) or isinstance(data_local, datetime):
        raise ValueError("Informe uma data local válida.")
    if qtd_promocoes < 1:
        raise ValueError("Informe ao menos uma promoção para formatar a legenda do banner.")
    nome = _sanitizar_texto(nome_barbearia) or "Barbearia"
    if novidade:
        if qtd_promocoes == 1:
            return f"Novidade de hoje ({data_local:%d/%m/%Y}) na {nome}! Confira e agende já o seu horário!"
        return f"Novidades de hoje ({data_local:%d/%m/%Y}) na {nome}! Confira e agende já o seu horário!"
    if qtd_promocoes == 1:
        return f"Bom dia! Confira a oferta de hoje ({data_local:%d/%m/%Y}) na {nome}. Agende já o seu horário!"
    return f"Bom dia! Confira as ofertas de hoje ({data_local:%d/%m/%Y}) na {nome}. Agende já o seu horário!"


_CACHE_BANNER_MAX = 8
_CACHE_BANNER_PNG: OrderedDict[str, bytes] = OrderedDict()
_CACHE_BANNER_LOCK = threading.Lock()


def _mtime_arquivo(caminho: Path) -> int | None:
    try:
        return caminho.stat().st_mtime_ns
    except OSError:
        return None


def _assinatura_banner(
    nome_barbearia: str,
    data_local: date,
    itens_banner: Sequence[dict[str, Any]],
    *,
    endereco: str | None = None,
    logo_path: Path | None = None,
    fundo_path: Path | None = None,
) -> str:
    lp = logo_path if logo_path is not None else LOGO_BARBEARIA_PATH
    fp = fundo_path if fundo_path is not None else FUNDO_BARBEARIA_PATH
    payload = {
        "v": 1,
        "nome": _sanitizar_texto(nome_barbearia),
        "data": data_local.isoformat(),
        "endereco": _sanitizar_texto(endereco),
        "logo": (str(lp), _mtime_arquivo(lp)),
        "fundo": (str(fp), _mtime_arquivo(fp)),
        "itens": [
            {
                k: (str(v) if isinstance(v, Decimal) else v)
                for k, v in sorted(item.items())
            }
            for item in itens_banner
        ],
    }
    bruto = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()


def _renderizar_banner_itens_puros(
    nome_barbearia: str,
    data_local: date,
    itens_banner: Sequence[dict[str, Any]],
    *,
    endereco: str | None = None,
    logo_path: Path | None = None,
    fundo_path: Path | None = None,
) -> bytes:
    chave = _assinatura_banner(
        nome_barbearia,
        data_local,
        itens_banner,
        endereco=endereco,
        logo_path=logo_path,
        fundo_path=fundo_path,
    )
    with _CACHE_BANNER_LOCK:
        cached = _CACHE_BANNER_PNG.get(chave)
        if cached is not None:
            _CACHE_BANNER_PNG.move_to_end(chave)
            return cached

    from PIL import ImageDraw

    base_rgba = _criar_fundo_editorial(fundo_path=fundo_path)
    _desenhar_moldura_sutil(base_rgba)
    draw = ImageDraw.Draw(base_rgba)

    y_fim_cabecalho = _desenhar_cabecalho_editorial(
        base_rgba,
        draw,
        nome_barbearia,
        data_local,
        len(itens_banner),
        logo_path=logo_path,
    )

    y_base_area = 910
    if len(itens_banner) == 1:
        _desenhar_layout_hero_editorial(base_rgba, draw, itens_banner[0], y_fim_cabecalho, y_base_area)
    else:
        _desenhar_layout_empilhado_editorial(base_rgba, draw, itens_banner, y_fim_cabecalho, y_base_area)

    _desenhar_rodape_flyer(base_rgba, draw, endereco)

    buf = io.BytesIO()
    base_rgba.convert("RGB").save(buf, format="PNG", optimize=True)
    png_bytes = buf.getvalue()

    with _CACHE_BANNER_LOCK:
        _CACHE_BANNER_PNG[chave] = png_bytes
        _CACHE_BANNER_PNG.move_to_end(chave)
        while len(_CACHE_BANNER_PNG) > _CACHE_BANNER_MAX:
            _CACHE_BANNER_PNG.popitem(last=False)

    return png_bytes


def gerar_banner_promocoes_png(
    nome_barbearia: str,
    data_local: date,
    promocoes_com_itens: Sequence[Any],
    *,
    endereco: str | None = None,
    logo_path: Path | None = None,
    fundo_path: Path | None = None,
) -> bytes:
    """Gera banner editorial 1080x1080 RGB PNG sobre fundo 3D com logo RGBA e tipografia metálica."""
    if not isinstance(data_local, date) or isinstance(data_local, datetime):
        raise ValueError("Informe uma data local válida.")
    if not promocoes_com_itens:
        raise ValueError("Informe ao menos uma promoção para gerar o banner do dia.")

    itens_banner = [_preparar_item_banner(entrada) for entrada in promocoes_com_itens]
    return _renderizar_banner_itens_puros(
        nome_barbearia,
        data_local,
        itens_banner,
        endereco=endereco,
        logo_path=logo_path,
        fundo_path=fundo_path,
    )


async def gerar_banner_promocoes_png_async(
    nome_barbearia: str,
    data_local: date,
    promocoes_com_itens: Sequence[Any],
    *,
    endereco: str | None = None,
    logo_path: Path | None = None,
    fundo_path: Path | None = None,
) -> bytes:
    """Extrai dados puros no event loop e executa o Pillow em thread separada com cache LRU."""
    if not isinstance(data_local, date) or isinstance(data_local, datetime):
        raise ValueError("Informe uma data local válida.")
    if not promocoes_com_itens:
        raise ValueError("Informe ao menos uma promoção para gerar o banner do dia.")

    itens_banner = [_preparar_item_banner(entrada) for entrada in promocoes_com_itens]
    return await asyncio.to_thread(
        gerar_banner_promocoes_png,
        nome_barbearia,
        data_local,
        itens_banner,
        endereco=endereco,
        logo_path=logo_path,
        fundo_path=fundo_path,
    )
