"""Radar de eletrônicos: classificação do aparelho e da CONDIÇÃO do lote, em três faixas.

1. NOVO — evidência positiva (novo, lacrado, na caixa, sem uso, queima de estoque...) e nenhum
   sinal de uso. É o coração do radar.
2. SEMINOVO / REEMBALADO — o próprio lote diz seminovo, reembalado, open box, caixa aberta,
   vitrine/mostruário, recondicionado ou "testado e funcionando", e o leiloeiro NÃO o vende
   "no estado" / "sem garantia de funcionamento" / "não testado".
3. ALTO RISCO — devoluções de loja (logística reversa) e lotes vendidos "no estado", sem garantia.
   Só entram itens de valor (mercado >= R$ 1.000) com desconto >= 70% (ver `keep_risco`).

Qualquer sinal concreto de defeito NO PRÓPRIO LOTE (quebrado, tela trincada, não liga, com
avaria, sucata, bloqueado, para peças...) elimina o lote em qualquer faixa. Avisos genéricos do
leiloeiro ("os itens podem apresentar avarias, podendo ser sucata") não contam como defeito do
lote: por isso as fontes separam o texto específico do lote (`specific`) das condições gerais.
"""
from __future__ import annotations

import re
import unicodedata


def _n(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


KINDS = [  # (tipo, padrão no texto normalizado) — ordem importa
    ("celular", r"\b(celular|smartphone|iphone|galaxy (?:[asmz]\d+|note|z ?flip|z ?fold)|redmi|xiaomi|motorola moto|moto [ge]\d|poco)\b"),
    ("notebook", r"\b(notebook|laptop|macbook|chromebook|ultrabook|thinkpad|elitebook|latitude|vivobook|ideapad)\b"),
    ("tablet", r"\b(tablet|ipad|galaxy tab)\b"),
    ("computador", r"\b(computador|desktop|pc gamer|all[- ]in[- ]one|mini ?pc|imac|mac mini|workstation)\b"),
    ("monitor", r"\b(monitor)\b"),
    ("tv", r"\b(smart ?tv|televisor|televisao|\btv\b|\d{2} ?polegadas)\b"),
    ("console", r"\b(playstation|ps5|ps4|xbox|nintendo|switch oled|console)\b"),
    ("relogio", r"\b(smartwatch|apple watch|galaxy watch|relogio inteligente)\b"),
    ("audio", r"\b(fone|headphone|headset|airpods|caixa de som|soundbar|jbl|home theater)\b"),
    ("camera", r"\b(camera|gopro|drone|dji)\b"),
    ("impressora", r"\b(impressora|multifuncional)\b"),
    ("componente", r"\b(placa de video|placa-mae|placa mae|processador|ssd|memoria ram|gpu|rtx|geforce)\b"),
]

NOT_ELECTRONIC = r"\b(cadeira|mesa|armario|colchao|sofa|talha|inversor|string box|painel solar|bebedouro|poltrona)\b"

NEW_SIGNS = [
    (r"\blacrad[oa]s?\b", "lacrado"),
    (r"\bna caixa\b|\bcaixa original\b|\bembalagem original\b", "na caixa/embalagem original"),
    (r"\bsem uso\b|\bnunca usad", "sem uso"),
    (r"\bnov[oa]s?\b(?! (?:hamburgo|lima|friburgo|iguacu|serrana|venecia|era))", "descrito como novo"),
    (r"\bqueima de estoque\b|\bestoque (?:de fabrica|parado)\b|\bfora de linha\b", "queima de estoque de fábrica/varejo"),
    (r"\bmercadorias? apreendidas?\b.*\bnov", "mercadoria apreendida nova"),
]
USED_SIGNS = [
    r"\blogistica reversa\b", r"\bno estado\b", r"\bseminov", r"\busad[oa]s?\b", r"\brecondicionad",
    r"\brefurbish", r"\bvitrine\b", r"\bmostruario\b", r"\bdefeito", r"\bavaria", r"\bsucata", r"\bdanificad",
    r"\bquebrad", r"\bsem garantia de funcionamento\b", r"\bnao testad", r"\bpara retirada de pecas\b",
    r"\bbloquead", r"\bsem bateria\b", r"\btela trincad", r"\binservive",
]


SEMI_SIGNS = [
    (r"\bseminov", "seminovo"),
    (r"\breembalad|\bopen ?box\b|\bcaixa aberta\b|\bembalagem (?:aberta|violada)\b", "reembalado / caixa aberta"),
    (r"\bvitrine\b|\bmostruario\b|\bexpositor\b", "de vitrine/mostruário"),
    (r"\brecondicionad|\brefurbish|\bgrade a\b", "recondicionado"),
    (r"\btestad[oa]s? e funcionando\b|\bem (?:perfeito )?funcionamento\b|\bfuncionando (?:perfeitamente|normalmente)\b",
     "testado e funcionando"),
    (r"\bpouco uso\b|\b(?:otimo|excelente|bom) estado\b", "pouco uso / bom estado"),
]
# vendido sem garantia: impede a faixa "seminovo", leva para "alto risco"
AS_IS_SIGNS = [
    (r"\blogistica reversa\b", "devolução de loja (logística reversa)"),
    (r"\bno estado\b|\bsem garantia de funcionamento\b|\bnao testad", "vendido no estado, sem garantia"),
    (r"\busad[oa]s?\b", "usado, sem garantia"),
]
# defeito concreto descrito NO LOTE: elimina sempre
HARD_BAD = [
    r"\bsucata", r"\bquebrad", r"\btrincad", r"\bnao liga\b", r"\bnao funciona", r"\bcom (?:defeito|avaria)",
    r"\bdefeituos", r"\bavariad", r"\bpara (?:retirada de )?pecas\b", r"\binservive", r"\bdanificad",
    r"\bbloquead", r"\bsem bateria\b", r"\bqueimad",
]

RISCO_MIN_MERCADO = 1000.0   # alto risco: só itens de valor...
RISCO_MIN_DESCONTO = 70.0    # ...e com desconto grande o bastante para compensar o risco

CONDITION_LABEL = {"novo": "Novo", "seminovo": "Seminovo / reembalado", "risco": "Alto risco"}


def condition_of(specific: str, general: str = "") -> tuple[str | None, str]:
    """(condição, motivo). `specific`: título + descrição do lote; `general`: condições gerais
    do leiloeiro (avisos-padrão). Condição: 'novo', 'seminovo', 'risco' ou None (fora)."""
    sp, allt = _n(specific), _n(specific + " " + general)
    for pat in HARD_BAD:
        m = re.search(pat, sp)
        if m:
            return None, f"defeito no lote: '{m.group(0)}'"
    is_new, why = new_evidence(specific, general)
    if is_new:
        return "novo", why
    as_is = next((label for pat, label in AS_IS_SIGNS if re.search(pat, allt)), None)
    semi = next((label for pat, label in SEMI_SIGNS if re.search(pat, sp)), None)
    if semi and not as_is:
        return "seminovo", semi
    if as_is:
        return "risco", as_is + (f"; lote diz '{semi}'" if semi else "")
    return None, why


def keep_risco(market: float | None, bid: float | None) -> bool:
    """Faixa de alto risco só para itens de valor com desconto alto sobre o valor de mercado."""
    if not market or not bid or market < RISCO_MIN_MERCADO:
        return False
    return (1 - bid / market) * 100 >= RISCO_MIN_DESCONTO


def kind_of(text: str) -> str | None:
    t = _n(text)
    singular = re.sub(r"\b(\w{4,}?)(?:es|s)\b", r"\1", t)  # "monitores" -> "monitor", "celulares" -> "celular"
    if re.search(NOT_ELECTRONIC, t) or re.search(NOT_ELECTRONIC, singular):
        return None
    for kind, pat in KINDS:
        if re.search(pat, t) or re.search(pat, singular):
            return kind
    return None


def new_evidence(*texts: str) -> tuple[bool, str]:
    """(é_novo, motivo). Exige sinal positivo e nenhum sinal de uso."""
    t = _n(" ".join(x for x in texts if x))
    for pat in USED_SIGNS:
        m = re.search(pat, t)
        if m:
            return False, f"sinal de usado: '{m.group(0)}'"
    for pat, label in NEW_SIGNS:
        if re.search(pat, t):
            return True, label
    return False, "sem evidência de que é novo"


KIND_LABEL = {"celular": "Celular", "notebook": "Notebook", "tablet": "Tablet", "computador": "Computador",
              "monitor": "Monitor", "tv": "TV", "console": "Videogame", "relogio": "Smartwatch", "audio": "Áudio",
              "camera": "Câmera/drone", "impressora": "Impressora", "componente": "Componente de PC"}
