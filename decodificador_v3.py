"""
DECODIFICADOR v3 - CORRIGIDO PARA GARANTIR VIABILIDADE

PROBLEMAS RESOLVIDOS:
1. Pares coleta-entrega NUNCA sao separados entre rotas
2. Divisao de rotas respeita precedencia
3. Violacoes calculadas corretamente
4. Solucao viavel possivel com instancia ajustada
"""

from typing import List, Dict, Optional
from dataclasses import dataclass
from utilidades import obter_distancia, obter_tempo_viagem
from src.passenger_service_metrics import calculate_passenger_service_metrics
from src.prefix_reuse_route_score import PrefixRouteScorer
from src.route_schedule_optimizer import optimize_route_schedule


@dataclass
class InfoRota:
    """Informacoes sobre uma rota unica."""
    nos: List[int]
    distancia: float
    tempo_total: float
    perfil_carga_veiculo: List[int]
    perfil_tempo: List[float]
    tempos_servico: List[float]
    violacoes_janela_tempo: List[float]
    violacao_janela_tempo_total: float
    tempos_coleta: Dict[int, float]
    tempos_atendimento: Dict[int, float]
    violacoes_tempo_atendimento_total: float
    violacao_duracao_rota: float
    violacoes_precedencia: int
    violacoes_capacidade: int
    tempo_espera_total: float = 0.0
    ocupacao_media: float = 0.0
    distancia_com_carga: float = 0.0


@dataclass
class SolucaoDecodificada:
    """Solucao decodificada com todas as metricas."""
    rotas: List[InfoRota]
    distancia_total: float
    violacoes_janela_tempo_total: float
    violacoes_precedencia_total: int
    violacoes_tempo_atendimento_total: float
    violacoes_duracao_rota_total: float
    num_rotas_usadas: int
    violacoes_capacidade_total: int
    violacoes_frota_total: int
    total_violacoes: float
    eh_viavel: bool
    decoder_mode: str = "legacy"


# ======================== ALGORITMO INTELIGENTE ========================

def reparar_precedencia(cromossomo: List[int], instancia) -> List[int]:
    """
    Repara violacoes de precedencia: garante que coletas ocorrem antes entregas.
    
    NOVO: Nao faz mais nada porque decodificador v3 ja garante isso via _agrupar_pares
    """
    # O novo decoder ja garante precedencia, entao apenas retorna cromossomo
    return cromossomo

def _agrupar_pares(cromossomo: List[int], instancia) -> List[List[int]]:
    """
    Agrupa cromossomo respeitando pares coleta-entrega.
    
    IMPORTANTE: Garante que coleta e entrega do mesmo cliente ficam JUNTAS
    no mesmo "bloco", nao violando separacao de rotas.
    
    CORRIGIDO: Agora funciona com multiplos pickups para mesma entrega (ex: triplas)
    
    Retorna lista de "blocos" onde cada bloco = [coleta1, entrega1, coleta2, entrega2, ...]
    """
    # Mapa: indice coleta  indice entrega
    mapa_pares = {}
    
    # Primeiro, identifica todos os pickups e suas entregas
    pickups_indices = {}  # pickup_no  idx em cromossomo
    entregas_indices = {}  # delivery_no  lista de idx em cromossomo
    
    for idx, no in enumerate(cromossomo):
        if instancia.eh_coleta(no):
            pickups_indices[no] = idx
        elif instancia.eh_entrega(no):
            if no not in entregas_indices:
                entregas_indices[no] = []
            entregas_indices[no].append(idx)
    
    # Agora agrupa pickups com suas entregas correspondentes
    blocos = []
    pickups_usados = set()
    
    # Processa em ordem para garantir consistencia
    for idx_pickup in sorted(pickups_indices.values()):
        no_pickup = cromossomo[idx_pickup]
        
        if no_pickup in pickups_usados:
            continue
        
        # Obtem entrega correspondente
        entrega_no = instancia.pares_coleta_entrega[no_pickup]
        
        # Verifica se entrega esta no cromossomo
        if entrega_no not in entregas_indices:
            # Entrega nao esta no cromossomo - pula este pickup
            continue
        
        # Obtem indice de entrega (pega o primeiro disponivel)
        idx_entrega = entregas_indices[entrega_no][0]
        
        # Cria bloco
        blocos.append([no_pickup, cromossomo[idx_entrega]])
        pickups_usados.add(no_pickup)
    
    return blocos


def _flatten_blocos(blocos: List[List[int]]) -> List[int]:
    sequencia = []
    for bloco in blocos:
        sequencia.extend(bloco)
    return sequencia


def _pruned_delivery_positions(
    com_pickup: List[int],
    pos_pickup: int,
    delivery: int,
    instancia,
    limit: int,
) -> set[int]:
    """Preselect insertion positions using cheap distance/time compatibility."""
    positions = list(range(pos_pickup + 1, len(com_pickup) + 1))
    if len(positions) <= limit:
        return set(positions)

    depot_start = getattr(instancia, "start_depot_id", 0)
    depot_end = getattr(instancia, "end_depot_id", depot_start)
    matrix = instancia.distance_matrix
    delivery_midpoint = sum(instancia.janelas_tempo[delivery]) / 2.0
    scored = []
    for position in positions:
        previous = com_pickup[position - 1] if position > 0 else depot_start
        following = com_pickup[position] if position < len(com_pickup) else depot_end
        distance_delta = (
            float(matrix[previous][delivery])
            + float(matrix[delivery][following])
            - float(matrix[previous][following])
        )
        temporal_neighbors = [
            node
            for node in (previous, following)
            if node in instancia.janelas_tempo
        ]
        temporal_cost = sum(
            abs(delivery_midpoint - sum(instancia.janelas_tempo[node]) / 2.0)
            for node in temporal_neighbors
        ) / max(1, len(temporal_neighbors))
        scored.append((distance_delta + 0.02 * temporal_cost, position))

    mandatory = {pos_pickup + 1, len(com_pickup)}
    first_delivery = next(
        (
            index
            for index in range(pos_pickup + 1, len(com_pickup))
            if instancia.eh_entrega(com_pickup[index])
        ),
        None,
    )
    if first_delivery is not None:
        mandatory.update({first_delivery, first_delivery + 1})
    selected = set(mandatory)
    for _, position in sorted(scored):
        if len(selected) >= limit:
            break
        selected.add(position)
    return selected


def _melhor_insercao_pickup_delivery(
    rota_atual: List[int],
    pickup: int,
    delivery: int,
    instancia,
    capacity_aware: bool = False,
    feasibility_first: bool = False,
    feasibility_qos_weight: float = 0.0,
    feasibility_position_limit: int | None = None,
    score_candidate_limit: int | None = None,
    score_prefilter_mode: str = "distance",
    use_prefix_reuse: bool = False,
) -> tuple[object, List[int]]:
    """Insere pickup e delivery na mesma rota preservando precedencia.

    Diferente da versao em blocos adjacentes, esta rotina permite que outras
    coletas/entregas fiquem entre o pickup e sua entrega. Isso preserva a
    semantica do DARP de Cordeau, onde pares nao precisam ser atendidos de
    forma consecutiva.
    """
    melhor_score = (
        (1, float("inf"), float("inf"), float("inf"), float("inf"), float("inf"), float("inf"))
        if feasibility_first
        else float("inf")
    )
    melhor_rota: List[int] = rota_atual + [pickup, delivery]

    candidatas_prefiltro: List[tuple[object, List[int]]] = []
    matriz_distancia = (
        instancia.obter_matriz_distancia()
        if score_candidate_limit is not None
        else None
    )
    deposito_inicial = getattr(instancia, "start_depot_id", 0)
    deposito_final = getattr(instancia, "end_depot_id", deposito_inicial)
    prefix_scorer = (
        PrefixRouteScorer(instancia, rota_atual) if use_prefix_reuse else None
    )

    for pos_pickup in range(len(rota_atual) + 1):
        com_pickup = rota_atual[:pos_pickup] + [pickup] + rota_atual[pos_pickup:]
        if feasibility_first:
            if feasibility_position_limit is None:
                delivery_positions = set(
                    range(pos_pickup + 1, len(com_pickup) + 1)
                )
            else:
                delivery_positions = _pruned_delivery_positions(
                    com_pickup,
                    pos_pickup,
                    delivery,
                    instancia,
                    feasibility_position_limit,
                )
        else:
            # Posicoes relevantes evitam enumeracao completa em instancias grandes.
            delivery_positions = {pos_pickup + 1, len(com_pickup)}
            first_delivery = next(
                (
                    idx for idx in range(pos_pickup + 1, len(com_pickup))
                    if instancia.eh_entrega(com_pickup[idx])
                ),
                None,
            )
            if first_delivery is not None:
                delivery_positions.add(first_delivery)
                delivery_positions.add(first_delivery + 1)
        for pos_delivery in sorted(delivery_positions):
            candidata = com_pickup[:pos_delivery] + [delivery] + com_pickup[pos_delivery:]
            if score_candidate_limit is not None and not feasibility_first:
                custo_barato = (
                    _cheap_insertion_rank(candidata, instancia)
                    if score_prefilter_mode == "feasibility"
                    else sum(
                        matriz_distancia[origem][destino]
                        for origem, destino in zip(
                            [deposito_inicial] + candidata,
                            candidata + [deposito_final],
                        )
                    )
                )
                candidatas_prefiltro.append((custo_barato, candidata))
                continue
            score = (
                _feasibility_rank(
                    candidata,
                    instancia,
                    qos_weight=feasibility_qos_weight,
                )
                if feasibility_first
                else (
                    prefix_scorer.score_insertion(
                        pickup,
                        delivery,
                        pos_pickup,
                        pos_delivery,
                    )
                    if prefix_scorer is not None
                    else _score_rota(
                        candidata,
                        instancia,
                        capacity_aware=capacity_aware,
                    )
                )
            )
            if score < melhor_score:
                melhor_score = score
                melhor_rota = candidata

    if score_candidate_limit is not None and not feasibility_first:
        candidatas_prefiltro.sort(key=lambda item: item[0])
        for _, candidata in candidatas_prefiltro[: max(1, score_candidate_limit)]:
            score = _score_rota(
                candidata,
                instancia,
                capacity_aware=capacity_aware,
            )
            if score < melhor_score:
                melhor_score = score
                melhor_rota = candidata

    return melhor_score, melhor_rota


def _obter_rotas_por_insercao_precedente(
    blocos: List[List[int]],
    instancia,
    capacity_aware: bool = False,
    feasibility_first: bool = False,
    feasibility_qos_weight: float = 0.0,
    feasibility_position_limit: int | None = None,
    score_candidate_limit: int | None = None,
    score_prefilter_mode: str = "distance",
    use_prefix_reuse: bool = False,
) -> List[List[int]]:
    """Distribui requisicoes usando insercao pickup-delivery nao adjacente."""
    max_rotas = max(1, int(getattr(instancia, "num_veiculos", 1)))
    rotas: List[List[int]] = [[] for _ in range(max_rotas)]

    for bloco in blocos:
        if len(bloco) != 2:
            # Fallback conservador para algum formato legado inesperado.
            pickup, delivery = bloco[0], bloco[-1]
        else:
            pickup, delivery = bloco

        melhor_score = (
            (1, float("inf"), float("inf"), float("inf"), float("inf"), float("inf"), float("inf"))
            if feasibility_first
            else float("inf")
        )
        melhor_rota_idx = 0
        melhor_rota = rotas[0] + [pickup, delivery]
        insercoes_por_rota: Dict[tuple[int, ...], tuple[object, List[int]]] = {}

        for rota_idx, rota_atual in enumerate(rotas):
            chave_rota = tuple(rota_atual)
            cached = insercoes_por_rota.get(chave_rota)
            if cached is None:
                cached = _melhor_insercao_pickup_delivery(
                    rota_atual,
                    pickup,
                    delivery,
                    instancia,
                    capacity_aware=capacity_aware,
                    feasibility_first=feasibility_first,
                    feasibility_qos_weight=feasibility_qos_weight,
                    feasibility_position_limit=feasibility_position_limit,
                    score_candidate_limit=score_candidate_limit,
                    score_prefilter_mode=score_prefilter_mode,
                    use_prefix_reuse=use_prefix_reuse,
                )
                insercoes_por_rota[chave_rota] = cached
            score, candidata = cached
            if score < melhor_score:
                melhor_score = score
                melhor_rota_idx = rota_idx
                melhor_rota = candidata

        rotas[melhor_rota_idx] = melhor_rota

    return [rota for rota in rotas if rota]


def _violacoes_rota(info_rota: InfoRota) -> float:
    return (
        info_rota.violacao_janela_tempo_total +
        info_rota.violacoes_precedencia * 100 +
        info_rota.violacoes_tempo_atendimento_total +
        info_rota.violacao_duracao_rota +
        info_rota.violacoes_capacidade * 10
    )


def _cheap_insertion_rank(sequencia_nos: List[int], instancia) -> tuple:
    """Limite barato para ordenar insercoes antes da avaliacao completa."""
    deposito_inicial = getattr(instancia, "start_depot_id", 0)
    deposito_final = getattr(instancia, "end_depot_id", deposito_inicial)
    matriz_distancia = instancia.obter_matriz_distancia()
    matriz_tempo = getattr(instancia, "obter_matriz_tempo", lambda: None)()
    metadata = getattr(instancia, "metadata", {}) or {}
    tempo_dedicado = matriz_tempo is not None and matriz_tempo is not matriz_distancia
    tempo_abstrato = metadata.get("time_model") == "benchmark_distance_units"
    fator_tempo = 60.0 / (
        float(metadata.get("default_speed_kmh", 40.0)) * 1000.0
    )
    servicos = getattr(instancia, "tempo_servico_segundos", {})
    servico_padrao = getattr(instancia, "tempo_servico", 0.0)
    tempo = float(instancia.janelas_tempo[deposito_inicial][0])
    inicio_rota = tempo
    carga = 0.0
    violacao = 0.0
    espera = 0.0
    distancia = 0.0
    partidas_pickup: Dict[int, float] = {}
    anterior = deposito_inicial

    for no in sequencia_nos + [deposito_final]:
        trecho = matriz_distancia[anterior][no]
        distancia += trecho
        duracao = (
            matriz_tempo[anterior][no]
            if tempo_dedicado
            else trecho if tempo_abstrato else trecho * fator_tempo
        )
        chegada = tempo + duracao
        inicio = max(chegada, float(instancia.janelas_tempo[no][0]))
        espera += max(0.0, inicio - chegada)
        violacao += max(0.0, inicio - float(instancia.janelas_tempo[no][1]))
        if no == deposito_final:
            tempo = inicio
            break

        servico = float(servicos.get(no, servico_padrao))
        carga += float(instancia.demandas[no])
        violacao += max(0.0, carga - float(instancia.capacidade))
        violacao += max(0.0, -carga)
        if instancia.eh_coleta(no):
            partidas_pickup[no] = inicio + servico
        elif instancia.eh_entrega(no):
            pickup = instancia.pares_entrega_coleta[no]
            partida = partidas_pickup.get(pickup)
            if partida is None:
                violacao += 1.0
            else:
                violacao += max(
                    0.0,
                    inicio - partida - float(instancia.tempo_max_atendimento),
                )
        tempo = inicio + servico
        anterior = no

    max_duracao = getattr(instancia, "tempo_maximo_rota_segundos", None)
    if max_duracao:
        violacao += max(0.0, tempo - inicio_rota - float(max_duracao))
    return (
        int(violacao > 1e-9),
        violacao,
        distancia,
        espera,
    )


def _score_rota(
    sequencia_nos: List[int],
    instancia,
    capacity_aware: bool = False,
) -> float:
    info_rota = _construir_rota(
        sequencia_nos,
        instancia,
        {},
        debug=False,
        delay_direct_pickup=not capacity_aware,
        optimize_departure=capacity_aware,
    )
    if info_rota is None:
        return float("inf")

    score = (
        _violacoes_rota(info_rota) * 100000.0 +
        info_rota.distancia +
        info_rota.tempo_total * 2.0 +
        info_rota.tempo_espera_total
    )

    if capacity_aware:
        # Premia rotas que transportam mais de uma requisicao simultaneamente,
        # sem superar restricoes (que continuam dominando o escore).
        capacidade = max(1.0, float(getattr(instancia, "capacidade", 1)))
        ocupacao_relativa = info_rota.ocupacao_media / capacidade
        score -= info_rota.distancia_com_carga * (0.25 + 0.75 * ocupacao_relativa)
        score -= max(info_rota.perfil_carga_veiculo, default=0) * 2.0

    return score


def _feasibility_rank(
    sequencia_nos: List[int],
    instancia,
    qos_weight: float = 0.0,
) -> tuple:
    """Rank insertion candidates lexicographically, without capacity rewards."""
    info_rota = _construir_rota(
        sequencia_nos,
        instancia,
        {},
        debug=False,
        delay_direct_pickup=True,
        optimize_departure=True,
    )
    if info_rota is None:
        return (
            1,
            float("inf"),
            float("inf"),
            float("inf"),
            float("inf"),
            float("inf"),
            float("inf"),
        )
    violations = _violacoes_rota(info_rota)
    qos = (
        calculate_passenger_service_metrics(instancia, [info_rota]).total_passenger_inconvenience
        if qos_weight > 0.0
        else 0.0
    )
    return (
        int(violations > 1e-9),
        violations,
        info_rota.distancia + qos_weight * qos,
        info_rota.distancia,
        qos,
        info_rota.tempo_total,
        info_rota.tempo_espera_total,
    )


def _obter_rotas_respeitando_pares(
    cromossomo: List[int],
    instancia,
    decoder_mode: str = "legacy",
) -> List[List[int]]:
    """
    Divide cromossomo em rotas respeitando:
    1. Capacidade do veiculo
    2. Pares coleta-entrega (NUNCA separados)
    """
    
    # Primeiro, agrupa pares
    blocos = _agrupar_pares(cromossomo, instancia)
    usar_insercao_precedente = (
        decoder_mode in {
            "capacity_aware",
            "capacity_schedule_optimizer",
            "feasibility_first_schedule_optimizer",
            "feasibility_balanced_schedule_optimizer",
            "feasibility_balanced_pruned_schedule_optimizer",
            "incremental_score_schedule_optimizer",
            "incremental_score_safe_schedule_optimizer",
            "incremental_feasibility_score_schedule_optimizer",
        }
        or getattr(instancia, "metadata", {}).get("instance_family") == "cordeau"
    )
    if usar_insercao_precedente:
        return _obter_rotas_por_insercao_precedente(
            blocos,
            instancia,
            capacity_aware=decoder_mode
            in {"capacity_aware", "capacity_schedule_optimizer"},
            feasibility_first=decoder_mode
            in {
                "feasibility_first_schedule_optimizer",
                "feasibility_balanced_schedule_optimizer",
                "feasibility_balanced_pruned_schedule_optimizer",
            },
            feasibility_qos_weight=(
                0.35
                if decoder_mode == "feasibility_balanced_schedule_optimizer"
                or decoder_mode == "feasibility_balanced_pruned_schedule_optimizer"
                else 0.0
            ),
            feasibility_position_limit=(
                8
                if decoder_mode == "feasibility_balanced_pruned_schedule_optimizer"
                else None
            ),
            score_candidate_limit=(
                {
                    "incremental_score_schedule_optimizer": 12,
                    "incremental_score_safe_schedule_optimizer": 48,
                    "incremental_feasibility_score_schedule_optimizer": 12,
                }.get(decoder_mode)
            ),
            score_prefilter_mode=(
                "feasibility"
                if decoder_mode == "incremental_feasibility_score_schedule_optimizer"
                else "distance"
            ),
            use_prefix_reuse=decoder_mode == "prefix_reuse_schedule_optimizer",
        )
    
    # Depois, distribui blocos em no maximo num_vehicles rotas.
    # Cada rota representa um veiculo disponivel na instancia.
    max_rotas = max(1, int(getattr(instancia, "num_veiculos", 1)))
    rotas_blocos: List[List[List[int]]] = [[] for _ in range(max_rotas)]
    
    for bloco in blocos:
        melhor_score = float("inf")
        melhor_rota_idx = 0
        melhor_pos = 0

        for rota_idx, rota_blocos in enumerate(rotas_blocos):
            for pos in range(len(rota_blocos) + 1):
                candidata = rota_blocos[:pos] + [bloco] + rota_blocos[pos:]
                sequencia = _flatten_blocos(candidata)
                score = _score_rota(sequencia, instancia)
                if score < melhor_score:
                    melhor_score = score
                    melhor_rota_idx = rota_idx
                    melhor_pos = pos

        rotas_blocos[melhor_rota_idx].insert(melhor_pos, bloco)

    return [_flatten_blocos(rota_blocos) for rota_blocos in rotas_blocos if rota_blocos]


def decodificar_solucao(
    cromossomo: List[int],
    instancia,
    debug: bool = False,
    decoder_mode: str = "legacy",
) -> SolucaoDecodificada:
    """
    NOVO DECODIFICADOR v3 - Garante pares coleta-entrega juntos.
    """
    
    if debug:
        print(f"\n[DEBUG] Decodificando cromossomo: {cromossomo}")
    
    # Obtem rotas respeitando pares
    if decoder_mode not in {
        "legacy",
        "schedule_aware",
        "capacity_aware",
        "hybrid_capacity",
        "route_schedule_optimizer",
        "capacity_schedule_optimizer",
        "feasibility_first_schedule_optimizer",
        "feasibility_balanced_schedule_optimizer",
        "feasibility_balanced_pruned_schedule_optimizer",
        "incremental_score_schedule_optimizer",
        "incremental_score_safe_schedule_optimizer",
        "incremental_feasibility_score_schedule_optimizer",
        "prefix_reuse_schedule_optimizer",
    }:
        raise ValueError(f"Modo de decodificacao desconhecido: {decoder_mode}")
    if decoder_mode == "hybrid_capacity":
        candidates = [
            decodificar_solucao(cromossomo, instancia, debug=debug, decoder_mode=mode)
            for mode in ("schedule_aware", "capacity_aware")
        ]
        return min(
            candidates,
            key=lambda solution: (
                not solution.eh_viavel,
                solution.total_violacoes,
                solution.distancia_total
                + 0.10 * sum(route.tempo_espera_total for route in solution.rotas),
            ),
        )
    rotas_sequencias = _obter_rotas_respeitando_pares(
        cromossomo,
        instancia,
        decoder_mode=decoder_mode,
    )
    
    if debug:
        print(f"[DEBUG] Rotas obtidas ({len(rotas_sequencias)}):")
        for i, seq in enumerate(rotas_sequencias):
            print(f"  Rota {i+1}: {seq}")
    
    rotas = []
    for sequencia_nos in rotas_sequencias:
        info_rota = _construir_rota(
            sequencia_nos,
            instancia,
            {},
            debug=debug,
            delay_direct_pickup=decoder_mode in {"legacy", "schedule_aware"},
            optimize_departure=decoder_mode != "legacy",
            use_route_schedule_optimizer=decoder_mode
            in {
                "route_schedule_optimizer",
                "capacity_schedule_optimizer",
                "feasibility_first_schedule_optimizer",
                "feasibility_balanced_schedule_optimizer",
                "feasibility_balanced_pruned_schedule_optimizer",
                "incremental_score_schedule_optimizer",
                "incremental_score_safe_schedule_optimizer",
                "incremental_feasibility_score_schedule_optimizer",
                "prefix_reuse_schedule_optimizer",
            },
        )
        
        if info_rota:
            rotas.append(info_rota)
    
    # Agregacao de metricas
    distancia_total = sum(r.distancia for r in rotas)
    viol_janela_total = sum(r.violacao_janela_tempo_total for r in rotas)
    viol_precedencia_total = sum(r.violacoes_precedencia for r in rotas)
    viol_atendimento_total = sum(r.violacoes_tempo_atendimento_total for r in rotas)
    viol_duracao_total = sum(r.violacao_duracao_rota for r in rotas)
    violacoes_capacidade_total = sum(r.violacoes_capacidade for r in rotas)
    violacoes_frota_total = max(0, len(rotas) - max(1, int(getattr(instancia, "num_veiculos", 1))))
    
    # Total ponderado
    total_violacoes = (
        viol_janela_total +
        viol_precedencia_total * 100 +
        viol_atendimento_total +
        viol_duracao_total +
        violacoes_capacidade_total * 10 +
        violacoes_frota_total * 1000
    )
    
    eh_viavel = (
        viol_janela_total < 0.01 and
        viol_precedencia_total == 0 and
        viol_atendimento_total < 0.01 and
        viol_duracao_total < 0.01 and
        violacoes_capacidade_total == 0 and
        violacoes_frota_total == 0
    )
    
    if debug:
        print(f"[DEBUG] Viavel: {eh_viavel}, Violacoes: {total_violacoes:.2f}")
    
    return SolucaoDecodificada(
        rotas=rotas,
        distancia_total=distancia_total,
        violacoes_janela_tempo_total=viol_janela_total,
        violacoes_precedencia_total=viol_precedencia_total,
        violacoes_tempo_atendimento_total=viol_atendimento_total,
        violacoes_duracao_rota_total=viol_duracao_total,
        num_rotas_usadas=len(rotas),
        violacoes_capacidade_total=violacoes_capacidade_total,
        violacoes_frota_total=violacoes_frota_total,
        total_violacoes=total_violacoes,
        eh_viavel=eh_viavel,
        decoder_mode=decoder_mode,
    )


def _latest_feasible_departure(sequencia_nos: List[int], instancia) -> float:
    """Atrasa a partida ate o limite viavel para absorver esperas em rota."""
    deposito_inicial = getattr(instancia, "start_depot_id", 0)
    deposito_final = getattr(instancia, "end_depot_id", deposito_inicial)
    lower, upper = instancia.janelas_tempo[deposito_inicial]

    def feasible(departure: float) -> bool:
        current = departure
        previous = deposito_inicial
        pickup_departures: Dict[int, float] = {}
        for node in sequencia_nos:
            arrival = current + obter_tempo_viagem(instancia, previous, node)
            earliest, latest = instancia.janelas_tempo[node]
            start = max(arrival, earliest)
            if arrival > latest + 1e-9:
                return False
            service = getattr(instancia, "tempo_servico_segundos", {}).get(
                node, getattr(instancia, "tempo_servico", 0.0)
            )
            current = start + service
            if instancia.eh_coleta(node):
                pickup_departures[node] = current
            elif instancia.eh_entrega(node):
                pickup = instancia.pares_entrega_coleta[node]
                if pickup not in pickup_departures:
                    return False
                if start - pickup_departures[pickup] > instancia.tempo_max_atendimento + 1e-9:
                    return False
            previous = node

        arrival_depot = current + obter_tempo_viagem(instancia, previous, deposito_final)
        if arrival_depot > instancia.janelas_tempo[deposito_final][1] + 1e-9:
            return False
        max_duration = getattr(instancia, "tempo_maximo_rota_segundos", None)
        return not max_duration or arrival_depot - departure <= max_duration + 1e-9

    if not feasible(lower):
        return lower
    for _ in range(32):
        middle = (lower + upper) / 2.0
        if feasible(middle):
            lower = middle
        else:
            upper = middle
    return lower


def _construir_rota(sequencia_nos: List[int],
                   instancia,
                   tempos_coleta_global: Dict[int, float],
                   debug: bool = False,
                   delay_direct_pickup: bool = True,
                   optimize_departure: bool = False,
                   use_route_schedule_optimizer: bool = False) -> Optional[InfoRota]:
    """
    Constroi rota com sequencia de nos dada.
    """
    
    deposito_inicial = getattr(instancia, "start_depot_id", 0)
    deposito_final = getattr(instancia, "end_depot_id", deposito_inicial)
    nos_rota = [deposito_inicial] + sequencia_nos + [deposito_final]
    num_nos = len(nos_rota)

    # As matrizes sao imutaveis durante a avaliacao. Resolve-las uma vez evita
    # milhoes de chamadas de acesso enquanto candidatos de insercao sao testados.
    matriz_distancia = instancia.obter_matriz_distancia()
    matriz_tempo = getattr(instancia, "obter_matriz_tempo", lambda: None)()
    metadata = getattr(instancia, "metadata", {}) or {}
    janelas_tempo = instancia.janelas_tempo
    demandas = instancia.demandas
    capacidade = instancia.capacidade
    pares_coleta_entrega = instancia.pares_coleta_entrega
    pares_entrega_coleta = instancia.pares_entrega_coleta
    eh_coleta = instancia.eh_coleta
    eh_entrega = instancia.eh_entrega
    servicos = getattr(instancia, "tempo_servico_segundos", {})
    servico_padrao = getattr(instancia, "tempo_servico", 0.0)
    tempo_max_atendimento = instancia.tempo_max_atendimento
    max_duracao_rota = getattr(instancia, "tempo_maximo_rota_segundos", None)
    tempo_dedicado = matriz_tempo is not None and matriz_tempo is not matriz_distancia
    tempo_abstrato = metadata.get("time_model") == "benchmark_distance_units"
    velocidade_kmh = float(metadata.get("default_speed_kmh", 40.0))
    fator_tempo = 60.0 / (velocidade_kmh * 1000.0)

    def tempo_viagem(origem: int, destino: int) -> float:
        if tempo_dedicado:
            return matriz_tempo[origem][destino]
        distancia = matriz_distancia[origem][destino]
        return distancia if tempo_abstrato else distancia * fator_tempo
    
    perfil_tempo = [0.0] * num_nos
    tempos_servico = [0.0] * num_nos
    carga_veiculo = [0] * num_nos
    violacoes_janela_tempo = [0.0] * num_nos
    
    tempo_atual = float(janelas_tempo[deposito_inicial][0])
    carga_atual = 0
    violacoes_precedencia = 0
    violacoes_tempo_atendimento = 0
    tempos_coleta_local = {}
    tempos_atendimento = {}
    violacoes_capacidade = 0
    
    optimized_profile = None
    if use_route_schedule_optimizer and sequencia_nos:
        baseline_route = _construir_rota(
            sequencia_nos,
            instancia,
            {},
            debug=False,
            delay_direct_pickup=True,
            optimize_departure=True,
            use_route_schedule_optimizer=False,
        )
        optimized_profile = optimize_route_schedule(
            instancia,
            nos_rota,
            initial_profile=baseline_route.perfil_tempo if baseline_route else None,
        ).profile
        tempo_atual = optimized_profile[0]
    elif optimize_departure and sequencia_nos:
        tempo_atual = _latest_feasible_departure(sequencia_nos, instancia)

    perfil_tempo[0] = tempo_atual
    tempos_servico[0] = 0
    min_tempo_inicial, max_tempo_inicial = janelas_tempo[deposito_inicial]
    violacoes_janela_tempo[0] = (
        max(0.0, min_tempo_inicial - tempo_atual)
        + max(0.0, tempo_atual - max_tempo_inicial)
    )
    
    # Processa cada no (exceto deposito inicial e final)
    tempo_espera_rota = 0.0  #  NOVO: Acumula tempo de espera
    for pos in range(1, num_nos - 1):
        no = nos_rota[pos]
        no_anterior = nos_rota[pos - 1]
        
        # Viagem
        duracao_viagem = tempo_viagem(no_anterior, no)
        apresentacao_bruta = tempo_atual + duracao_viagem

        tempo_servico_no = servicos.get(no, servico_padrao)
        
        # Janela de tempo
        min_tempo, max_tempo = janelas_tempo[no]
        if delay_direct_pickup and eh_coleta(no) and pos + 1 < num_nos - 1:
            proximo_no = nos_rota[pos + 1]
            if pares_coleta_entrega.get(no) == proximo_no:
                entrega_earliest, _ = janelas_tempo[proximo_no]
                viagem_ate_entrega = tempo_viagem(no, proximo_no)
                inicio_mais_tarde_sem_espera_embarcado = entrega_earliest - tempo_servico_no - viagem_ate_entrega
                if inicio_mais_tarde_sem_espera_embarcado <= max_tempo:
                    min_tempo = max(min_tempo, inicio_mais_tarde_sem_espera_embarcado)
        tempo_chegada = (
            optimized_profile[pos]
            if optimized_profile is not None
            else max(apresentacao_bruta, min_tempo)
        )
        
        #  NOVO: Calcula tempo de espera (se chegou cedo)
        espera_no = max(0, tempo_chegada - apresentacao_bruta)
        tempo_espera_rota += espera_no
        
        # Violacao-
        if tempo_chegada > max_tempo:
            violacao_jt = tempo_chegada - max_tempo
        else:
            violacao_jt = 0.0
        
        tempo_saida = tempo_chegada + tempo_servico_no
        
        # Capacidade
        demanda = demandas[no]
        carga_atual += demanda
        
        if carga_atual < 0:
            violacoes_capacidade += 1
            if debug:
                print(f"      [ERRO] Carga negativa no no {no}: {carga_atual}")
        
        # Precedencia e atendimento
        if carga_atual > capacidade:
            violacoes_capacidade += 1
            if debug:
                print(f"      [ERRO] Capacidade excedida no no {no}: {carga_atual} > {capacidade}")

        if eh_entrega(no):
            no_coleta = pares_entrega_coleta[no]
            
            if no_coleta not in tempos_coleta_global:
                violacoes_precedencia += 1
                if debug:
                    print(f"      [ERRO] No {no} e entrega mas {no_coleta} nao foi coletado")
            else:
                tempo_coleta_chegada = tempos_coleta_global[no_coleta]
                tempo_servico_coleta = servicos.get(no_coleta, servico_padrao)
                tempo_saida_coleta = tempo_coleta_chegada + tempo_servico_coleta
                tempo_atendimento_val = tempo_chegada - tempo_saida_coleta
                tempos_atendimento[no] = tempo_atendimento_val
                
                if tempo_atendimento_val > tempo_max_atendimento:
                    violacao_ta = tempo_atendimento_val - tempo_max_atendimento
                    violacoes_tempo_atendimento += violacao_ta
        
        elif eh_coleta(no):
            tempos_coleta_local[no] = tempo_chegada
            tempos_coleta_global[no] = tempo_chegada
        
        # Registra
        perfil_tempo[pos] = tempo_chegada
        tempos_servico[pos] = tempo_servico_no
        carga_veiculo[pos] = carga_atual
        violacoes_janela_tempo[pos] = violacao_jt
        
        tempo_atual = tempo_saida
    
    # Retorno ao deposito
    ultimo_no = nos_rota[-2]
    tempo_viagem_final = tempo_viagem(ultimo_no, deposito_final)
    chegada_deposito_bruta = tempo_atual + tempo_viagem_final
    
    min_tempo_dep, max_tempo_dep = janelas_tempo[deposito_final]
    chegada_deposito = (
        optimized_profile[-1]
        if optimized_profile is not None
        else max(chegada_deposito_bruta, min_tempo_dep)
    )
    
    violacao_janela_dep = 0
    if chegada_deposito > max_tempo_dep:
        violacao_janela_dep = chegada_deposito - max_tempo_dep
    
    perfil_tempo[-1] = chegada_deposito
    tempos_servico[-1] = 0
    carga_veiculo[-1] = 0
    violacoes_janela_tempo[-1] = violacao_janela_dep
    
    # Distancia e utilizacao efetiva da capacidade.
    distancia_rota = 0.0
    distancia_com_carga = 0.0
    for i in range(len(nos_rota) - 1):
        trecho = matriz_distancia[nos_rota[i]][nos_rota[i + 1]]
        distancia_rota += trecho
        if carga_veiculo[i] > 0:
            distancia_com_carga += trecho

    perfis_com_servico = carga_veiculo[1:-1]
    ocupacao_media = (
        sum(max(0, carga) for carga in perfis_com_servico) / len(perfis_com_servico)
        if perfis_com_servico else 0.0
    )
    
    violacao_janela_total = sum(violacoes_janela_tempo)
    tempo_total = perfil_tempo[-1] - perfil_tempo[0]
    violacao_duracao_rota = (
        max(0.0, tempo_total - max_duracao_rota)
        if max_duracao_rota
        else 0.0
    )
    
    return InfoRota(
        nos=nos_rota,
        distancia=distancia_rota,
        tempo_total=tempo_total,
        perfil_carga_veiculo=carga_veiculo,
        perfil_tempo=perfil_tempo,
        tempos_servico=tempos_servico,
        violacoes_janela_tempo=violacoes_janela_tempo,
        violacao_janela_tempo_total=violacao_janela_total,
        tempos_coleta=tempos_coleta_local,
        tempos_atendimento=tempos_atendimento,
        violacoes_tempo_atendimento_total=violacoes_tempo_atendimento,
        violacao_duracao_rota=violacao_duracao_rota,
        violacoes_precedencia=violacoes_precedencia,
        violacoes_capacidade=violacoes_capacidade,
        tempo_espera_total=tempo_espera_rota,
        ocupacao_media=ocupacao_media,
        distancia_com_carga=distancia_com_carga,
    )
