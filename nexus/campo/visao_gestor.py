"""A Visão do gestor (Usinas 360°, 30/11/2026): contas puras sobre as linhas da Visão do responsável, sem banco nem
rede. O raio-x por usina: PR contra o previsto, OS, zeladoria pela nota e os dois alertas do Levi."""
from __future__ import annotations

# os tipos de OS que "mapeiam" um PR baixo: há alguém indo olhar (Levi, 30/11/2026). `tipos_abertos` não traz o tipo da
# OS em verificação (trabalho feito, esperando a aprovação): ela não mapeia a perda, de propósito
TIPOS_QUE_MAPEIAM = ("corretiva", "corretiva_emergencial", "religamento", "religamento_remoto")
# campo não executando: tantas OS atrasadas numa usina com PR baixo (Levi, 30/11/2026: 5)
OS_ATRASADAS_CAMPO = 5


def cor_da_nota(n: int | None) -> str:
    """Sujidade e vegetação, nota de 1 a 5. Levi, 30/11/2026: "no 2 já fica amarelo, a partir do 3 para frente já fica
    vermelho". Não é a régua das Rondas (`visao.criticidade`, 4/5), que segue no Painel. Sem nota, neutro."""
    if n is None:
        return "neutro"
    return "ok" if n <= 1 else ("alerta" if n == 2 else "critico")


def _linha(u: dict) -> dict:
    m = u.get("meta") or {}
    man, lim = u.get("manutencao") or {}, u.get("limpeza") or {}
    pr, prev = m.get("pr"), m.get("pr_meta")
    sem_dado = pr is None or not prev
    pr_baixo = None if sem_dado else pr < prev
    tipos, atras = man.get("tipos_abertos") or (), man.get("atrasadas_os") or 0
    # dois alertas INDEPENDENTES (Levi, 30/11/2026): a usina pode ter os dois juntos
    alertas = []
    if pr_baixo and not any(t in TIPOS_QUE_MAPEIAM for t in tipos):
        alertas.append("ofensor")     # PR baixo e nenhuma OS que o mapeie: ninguém foi olhar
    if pr_baixo and atras >= OS_ATRASADAS_CAMPO:
        alertas.append("campo")       # PR baixo e o campo não executa as OS atrasadas
    suj, veg = lim.get("sujidade"), lim.get("vegetacao")
    return {"usina_id": u.get("usina_id"), "usina": u.get("usina"), "cliente": u.get("cliente") or "",
            "equipe": u.get("equipe") or "", "pr": pr, "pr_meta": prev, "pr_baixo": pr_baixo,
            "os_abertas": man.get("os_abertas") or 0, "atrasadas": atras,
            "sujidade": suj, "sujidade_cor": cor_da_nota(suj), "vegetacao": veg, "vegetacao_cor": cor_da_nota(veg),
            "alertas": alertas, "alerta": alertas[0] if alertas else "", "sem_dado": sem_dado}


def raio_x(usinas: list[dict]) -> dict:
    """Uma linha por usina. Ordem: PR baixo primeiro (a pior razão PR/previsto em cima), depois as outras, sem dado no
    fim (nome como desempate)."""
    linhas = [_linha(u) for u in usinas]

    def chave(l):
        if l["sem_dado"]:
            return (2, 0, l["usina"] or "")
        return (0 if l["pr_baixo"] else 1, l["pr"] / l["pr_meta"], l["usina"] or "")
    linhas.sort(key=chave)
    return {"linhas": linhas, "n_pr_baixo": sum(1 for l in linhas if l["pr_baixo"]),
            "n_ofensor": sum(1 for l in linhas if "ofensor" in l["alertas"]),
            "n_campo": sum(1 for l in linhas if "campo" in l["alertas"]),
            "os_abertas": sum(l["os_abertas"] for l in linhas), "atrasadas": sum(l["atrasadas"] for l in linhas)}
