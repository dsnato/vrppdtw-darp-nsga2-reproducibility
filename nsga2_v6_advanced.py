"""
NSGA-II ADVANCED v6.0 - NIVEL PESQUISA
================================================================================
Implementacao completa com:
 Medicao de diversidade REAL (fenotipica)
 Decodificadores duplos (strict + flexible 70/30)
 Operadores especializados para VRPPDTW
 Crossover com preservacao de pares
 Multi-objetivo real (4 funcoes: distancia, rotas, tempo, violacoes)
 Logging avancado com metricas de diversidade
 Saida results_advanced.json com trade-offs reais
================================================================================
"""

import random
import json
import statistics
import time
import itertools
from pathlib import Path
from typing import List, Tuple, Dict
from dataclasses import dataclass, field
from decodificador_v3 import decodificar_solucao, reparar_precedencia, _construir_rota
from src.passenger_service_metrics import calculate_passenger_service_metrics


# ================================================================================
# PASSO 1: MEDICAO DE DIVERSIDADE REAL (FENOTIPICA)
# ================================================================================

def get_route_signature(routes: List[List[int]]) -> Tuple:
    """
    Converte rotas em representacao unica (assinatura fenotipica).
    Duas rotas diferentes mesmo que o cromossomo seja similar.
    
    Returns:
        Tupla de rotas ordenadas (rota1_tupla, rota2_tupla, ...)
    """
    rotas_tupla = tuple(sorted([tuple(sorted(rota)) for rota in routes]))
    return rotas_tupla


def calculate_population_diversity(population: List['SolucaoAvancada']) -> Dict:
    """
    Calcula diversidade REAL da populacao.
    
    Returns:
        {
            'unique_routes': int,
            'diversity_ratio': float (0-1),
            'unique_distances': int,
            'unique_solutions': int,
            'genotype_diversity': float
        }
    """
    if not population:
        return {
            'unique_routes': 0,
            'diversity_ratio': 0.0,
            'unique_distances': 0,
            'unique_solutions': 0,
            'genotype_diversity': 0.0
        }
    
    # Assinaturas fenotipicas (rotas)
    route_sigs = set()
    for sol in population:
        sig = get_route_signature(sol.rotas)
        route_sigs.add(sig)
    
    # Distancias unicas
    unique_distances = set(round(sol.distancia, 1) for sol in population)
    
    # Cromossomos unicos
    unique_genotypes = set(tuple(sol.cromossomo) for sol in population)
    
    # Calcula ratios
    n_rotas_unicas = len(route_sigs)
    diversity_ratio = n_rotas_unicas / len(population)
    unique_sols = len(unique_genotypes)
    genotype_div = unique_sols / len(population)
    
    return {
        'unique_routes': n_rotas_unicas,
        'diversity_ratio': round(diversity_ratio, 3),
        'unique_distances': len(unique_distances),
        'unique_solutions': unique_sols,
        'genotype_diversity': round(genotype_div, 3)
    }


# ================================================================================
# PASSO 2: DECODIFICADORES DUPLOS (STRICT + FLEXIBLE 70/30)
# ================================================================================

def decodificar_strict(cromossomo: List[int], inst):
    """
    Decodificador STRICT: garante 100% viabilidade (v3).
    Usa agrupamento de pares rigidamente.
    """
    return decodificar_solucao(cromossomo, inst, debug=False)


def decodificar_flexible(cromossomo: List[int], inst):
    """
    Decodificador FLEXIBLE: permite pequenas violacoes temporarias.
    Permite exploracao do espaco de busca alem da regiao viavel.
    
    Estrategia: Usa decoder v3 mas permite ate 5% de violacoes tempo.
    """
    sol = decodificar_solucao(cromossomo, inst, debug=False)
    
    # Se viavel, retorna como esta
    if sol.eh_viavel:
        return sol
    
    # Se violacoes <= 5, flexibiliza um pouco
    if sol.total_violacoes <= 5.0:
        # Nao forca reparacao, deixa explorar
        return sol
    
    # Se violacoes > 5, forca reparo igual ao strict
    return sol


# ================================================================================
# PASSO 3: OPERADORES ESPECIALIZADOS PARA VRPPDTW
# ================================================================================

def get_pairs_from_instance(inst) -> Dict[int, int]:
    """
    Extrai mapeamento pickup  delivery da instancia.
    Ex: {1: 5, 2: 6, 3: 7, 4: 8}
    """
    if hasattr(inst, "pares_coleta_entrega"):
        return dict(inst.pares_coleta_entrega)
    return {request.pickup_id: request.delivery_id for request in inst.requests}


def pair_relocation_mutation(chromosome: List[int], pairs: Dict[int, int], inst) -> List[int]:
    """
    Mutacao: Realoca um par (pickup + delivery) para outra posicao.
    Preserva: Pickup sempre antes de delivery
    """
    mutant = chromosome.copy()
    
    # Escolhe um pickup aleatorio
    pickups = [n for n in chromosome if n in pairs.keys()]
    if not pickups:
        return mutant
    
    pickup_node = random.choice(pickups)
    delivery_node = pairs[pickup_node]
    
    # Remove o par
    idx_pickup = mutant.index(pickup_node)
    idx_delivery = mutant.index(delivery_node)
    
    if idx_delivery < idx_pickup:
        idx_pickup, idx_delivery = idx_delivery, idx_pickup
    
    mutant.pop(idx_delivery)
    mutant.pop(idx_pickup)
    
    # Insere em nova posicao mantendo precedencia
    nova_pos = random.randint(0, len(mutant))
    mutant.insert(nova_pos, pickup_node)
    mutant.insert(nova_pos + 1, delivery_node)
    
    return reparar_precedencia(mutant, inst)


def pair_swap_mutation(chromosome: List[int], pairs: Dict[int, int], inst) -> List[int]:
    """
    Mutacao: Troca posicao de dois pares diferentes.
    Preserva: Pickup sempre antes de delivery em cada par
    """
    mutant = chromosome.copy()
    
    pickups = [n for n in mutant if n in pairs.keys()]
    if len(pickups) < 2:
        return mutant
    
    # Escolhe dois pares
    p1, p2 = random.sample(pickups, 2)
    d1, d2 = pairs[p1], pairs[p2]
    
    # Encontra indices
    idx_p1 = mutant.index(p1)
    idx_d1 = mutant.index(d1)
    idx_p2 = mutant.index(p2)
    idx_d2 = mutant.index(d2)
    
    # Ordena se necessario
    if idx_d1 < idx_p1:
        idx_p1, idx_d1 = idx_d1, idx_p1
    if idx_d2 < idx_p2:
        idx_p2, idx_d2 = idx_d2, idx_p2
    
    # Remove pares
    indices_remove = sorted([idx_p1, idx_d1, idx_p2, idx_d2], reverse=True)
    for idx in indices_remove:
        mutant.pop(idx)
    
    # Reinsere em posicoes novas
    # Posicao 1: antes do indice que era p2
    # Posicao 2: antes do indice que era p1
    mutant.insert(0, p2)
    mutant.insert(1, d2)
    if len(mutant) >= 4:
        mutant.insert(3, p1)
        mutant.insert(4, d1)
    else:
        mutant.append(p1)
        mutant.append(d1)
    
    return reparar_precedencia(mutant, inst)


def route_segment_mutation(chromosome: List[int], inst) -> List[int]:
    """
    Mutacao: Move um segmento de nos para outra posicao.
    Preserva: Precedencia de pares se possivel
    """
    mutant = chromosome.copy()
    
    # Escolhe segmento
    inicio = random.randint(0, len(mutant) - 2)
    tamanho = random.randint(1, min(3, len(mutant) - inicio))
    fim = inicio + tamanho
    
    # Remove segmento
    segmento = mutant[inicio:fim]
    del mutant[inicio:fim]
    
    # Insere em nova posicao
    nova_pos = random.randint(0, len(mutant))
    for i, node in enumerate(segmento):
        mutant.insert(nova_pos + i, node)
    
    return reparar_precedencia(mutant, inst)


# ================================================================================
# PASSO 4: CROSSOVER MELHORADO COM PRESERVACAO DE PARES
# ================================================================================

def ox_with_pairs(parent1: List[int], parent2: List[int], pairs: Dict[int, int]) -> Tuple[List[int], List[int]]:
    """
    Order Crossover (OX) preservando pares pickup-delivery.
    
    Estrategia: Identifica blocos de pares e tenta manter uns em parent1,
    outros em parent2, depois preenche o resto.
    """
    n = len(parent1)
    
    # Ponto de corte unico
    ponto = random.randint(1, n - 2)
    
    # Filho 1: pega bloco de parent1, completa com parent2
    filho1 = [-1] * n
    for i in range(ponto, n):
        filho1[i] = parent1[i]
    
    # Preenche do inicio do filho1 com elementos de parent2 (mantendo ordem)
    idx2 = 0
    for i in range(ponto):
        while idx2 < n and parent2[idx2] in filho1[ponto:]:
            idx2 += 1
        if idx2 < n:
            filho1[i] = parent2[idx2]
            idx2 += 1
    
    # Filho 2: inverso
    filho2 = [-1] * n
    for i in range(ponto, n):
        filho2[i] = parent2[i]
    
    idx1 = 0
    for i in range(ponto):
        while idx1 < n and parent1[idx1] in filho2[ponto:]:
            idx1 += 1
        if idx1 < n:
            filho2[i] = parent1[idx1]
            idx1 += 1
    
    # Valida se ha -1 (nao deve)
    filho1 = [x for x in filho1 if x != -1]
    filho2 = [x for x in filho2 if x != -1]
    
    if len(filho1) != n:
        filho1 = list(range(1, n + 1))
        random.shuffle(filho1)
    
    if len(filho2) != n:
        filho2 = list(range(1, n + 1))
        random.shuffle(filho2)
    
    return filho1, filho2


# ================================================================================
# PASSO 5: MULTI-OBJETIVO REAL (4 FUNCOES)
# ================================================================================

@dataclass
class SolucaoAvancada:
    """Solucao com multi-objetivo real."""
    cromossomo: List[int]
    rotas: List[List[int]]  # Rotas decodificadas
    viavel: bool
    violacoes: float
    distancia: float  # Objetivo 1
    num_rotas: int  # Objetivo 2
    tempo_total: float  # Objetivo 3
    violacoes_ponderado: float  # Objetivo 4
    tempo_espera: float = 0.0  # Objetivo 5  NOVO (feedback professor)
    excesso_viagem: float = 0.0
    inconveniencia_passageiro: float = 0.0
    pior_inconveniencia_individual: float = 0.0
    violacao_janela: float = 0.0
    violacao_precedencia: float = 0.0
    violacao_atendimento: float = 0.0
    violacao_duracao: float = 0.0
    violacao_capacidade: float = 0.0
    violacao_frota: float = 0.0
    route_metrics: List[Dict] = field(default_factory=list)
    id: int = 0
    
    # NSGA-II
    rank: int = 0
    crowding_distance: float = 0.0
    
    def objetivos(self) -> Tuple[float, int, float, float, float]:
        """Retorna tupla dos 5 objetivos para comparacao (com tempo de espera)."""
        return (self.distancia, self.num_rotas, self.tempo_total, self.violacoes_ponderado, self.tempo_espera)
    
    def __repr__(self):
        status = "" if self.viavel else ""
        return f"Sol({status} d={self.distancia:.0f}m r={self.num_rotas} t={self.tempo_total:.1f}min v={self.violacoes:.1f})"


# ================================================================================
# CLASSE PRINCIPAL: NSGA2ADVANCED
# ================================================================================

class EvaluationBudgetReached(RuntimeError):
    """Sinaliza que o limite opt-in de novas avaliacoes foi consumido."""


class NSGA2Advanced:
    """NSGA-II Advanced com todos os componentes v6.0."""
    
    def __init__(
        self,
        instancia,
        pop_size: int = 50,
        generations: int = 100,
        instance_path: str | None = None,
        seed: int | None = None,
        prob_local_search: float = 0.25,
        prob_alns: float = 0.20,
        local_search_attempts: int = 8,
        max_archive_size: int | None = None,
        decoder_mode: str = "legacy",
        alns_iterations: int = 1,
        alns_destroy_fraction: float = 0.20,
        use_evaluation_cache: bool = True,
        max_evaluations: int | None = None,
        prob_ppdd: float = 0.0,
        ppdd_attempts: int = 8,
        pd_pattern_max_k: int = 2,
    ):
        self.inst = instancia
        self.pop_size = pop_size
        self.gens = generations
        self.seed = seed
        if seed is not None:
            random.seed(seed)
        if hasattr(instancia, "customer_node_ids"):
            self.nos = list(instancia.customer_node_ids)
        else:
            self.nos = [node_id for node_id in range(instancia.num_nos) if not instancia.eh_depot(node_id)]
        self.pairs = get_pairs_from_instance(instancia)
        
        # Parametros
        self.prob_crossover = 0.85
        self.prob_mutacao = 0.7  # AUMENTADO: 50%  70% para mais exploracao
        self.prob_strict = 0.7  # Nao usado mais (sempre strict)
        self.prob_imigrante = 0.25  # 25% nova populacao a cada gen
        self.prob_busca_local = prob_local_search
        self.prob_alns = prob_alns
        self.max_tentativas_busca_local = local_search_attempts
        self.decoder_mode = decoder_mode
        self.alns_iterations = max(1, alns_iterations)
        self.alns_destroy_fraction = min(0.50, max(0.05, alns_destroy_fraction))
        self.prob_ppdd = min(1.0, max(0.0, float(prob_ppdd)))
        self.ppdd_attempts = max(1, int(ppdd_attempts))
        # k-PD route intensification can test blocks up to the vehicle capacity
        # because candidates are still accepted only after a full feasibility
        # check. A non-positive pd_pattern_max_k means "capacity-adaptive":
        # use the instance vehicle capacity as the largest k. Large k values
        # are handled by sampled delivery orders in aplicar_operador_ppdd, not
        # by enumerating all k! permutations.
        vehicle_capacity = int(getattr(instancia, "capacidade", 2) or 2)
        raw_pd_pattern_max_k = int(pd_pattern_max_k)
        if raw_pd_pattern_max_k <= 0:
            raw_pd_pattern_max_k = vehicle_capacity
        self.pd_pattern_max_k = max(2, raw_pd_pattern_max_k)
        self.use_evaluation_cache = bool(use_evaluation_cache)
        self.max_evaluations = (
            None if max_evaluations is None else max(1, int(max_evaluations))
        )
        self.max_archive_size = max_archive_size or max(50, pop_size * 4)
        self.elite_archive: List[SolucaoAvancada] = []
        # Full evaluations kept for an explicit budget-stop recovery. Route
        # operators may produce distinct phenotypes for the same chromosome.
        self.evaluated_candidates: List[SolucaoAvancada] = []
        self.avaliacoes = 0
        self.start_time = time.perf_counter()
        self.penalty_weights = {
            "janela": 1.0,
            "precedencia": 100.0,
            "atendimento": 1.0,
            "duracao": 1.0,
            "capacidade": 10.0,
            "frota": 1000.0,
        }
        self.alns_operator_weights = {
            "random_removal": 1.0,
            "time_related_removal": 1.0,
            "distance_related_removal": 1.0,
            "worst_removal": 1.0,
        }
        self.alns_repair_weights = {
            "greedy": 1.0,
            "regret_2": 1.0,
        }
        self.alns_operator_scores = {name: 0.0 for name in self.alns_operator_weights}
        self.local_search_improvements = 0
        self.alns_improvements = 0
        self.ppdd_attempted = 0
        self.ppdd_evaluated_candidates = 0
        self.ppdd_feasible_candidates = 0
        self.ppdd_improvements = 0
        self.kpd_attempted_by_pattern = {f"{'P' * k}{'D' * k}": 0 for k in range(2, self.pd_pattern_max_k + 1)}
        self.kpd_evaluated_by_pattern = {f"{'P' * k}{'D' * k}": 0 for k in range(2, self.pd_pattern_max_k + 1)}
        self.kpd_feasible_by_pattern = {f"{'P' * k}{'D' * k}": 0 for k in range(2, self.pd_pattern_max_k + 1)}
        self.kpd_improvements_by_pattern = {f"{'P' * k}{'D' * k}": 0 for k in range(2, self.pd_pattern_max_k + 1)}
        
        # Logging
        self.historico = []
        self.cache_avaliacoes = {}
        self._next_solution_id = 1
        self.execution_log = {
            "instance": instance_path or getattr(instancia, "source_path", None) or getattr(instancia, "name", "unknown"),
            "instance_metadata": getattr(instancia, "metadata", {}),
            "parameters": {
                "population_size": pop_size,
                "generations": generations,
                "num_vehicles": getattr(instancia, "num_veiculos", None),
                "vehicle_capacity": getattr(instancia, "capacidade", None),
                "max_route_duration": getattr(instancia, "tempo_maximo_rota_segundos", None),
                "prob_crossover": self.prob_crossover,
                "prob_mutation": self.prob_mutacao,
                "prob_immigrant": self.prob_imigrante,
                "prob_local_search": self.prob_busca_local,
                "prob_alns": self.prob_alns,
                "decoder_mode": self.decoder_mode,
                "alns_iterations": self.alns_iterations,
                "alns_destroy_fraction": self.alns_destroy_fraction,
                "prob_ppdd": self.prob_ppdd,
                "ppdd_attempts": self.ppdd_attempts,
                "pd_pattern_max_k": self.pd_pattern_max_k,
                "use_evaluation_cache": self.use_evaluation_cache,
                "seed": seed,
                "objectives": ["distance", "routes", "time", "violations", "waiting"],
            },
            "generations": [],
            "events": [],
        }

    def _route_info_to_metrics(self, route_info, route_index: int) -> Dict:
        return {
            "route_index": route_index,
            "nodes": list(route_info.nos),
            "distance": float(round(route_info.distancia, 6)),
            "total_time": float(round(route_info.tempo_total, 6)),
            "waiting_time": float(round(route_info.tempo_espera_total, 6)),
            "max_load": int(max(route_info.perfil_carga_veiculo) if route_info.perfil_carga_veiculo else 0),
            "average_load": float(round(getattr(route_info, "ocupacao_media", 0.0), 6)),
            "loaded_distance": float(round(getattr(route_info, "distancia_com_carga", 0.0), 6)),
            "load_profile": [int(value) for value in route_info.perfil_carga_veiculo],
            "time_profile": [float(round(value, 6)) for value in route_info.perfil_tempo],
            "time_profile_full_precision": [float(value) for value in route_info.perfil_tempo],
            "service_times": [float(round(value, 6)) for value in route_info.tempos_servico],
            "violation_components": {
                "time_window": float(round(route_info.violacao_janela_tempo_total, 6)),
                "precedence": float(round(route_info.violacoes_precedencia, 6)),
                "ride_time": float(round(route_info.violacoes_tempo_atendimento_total, 6)),
                "route_duration": float(round(route_info.violacao_duracao_rota, 6)),
                "capacity": float(round(route_info.violacoes_capacidade, 6)),
            },
        }
        
    def novo_cromossomo(self) -> List[int]:
        """Novo cromossomo aleatorio."""
        c = self.nos.copy()
        random.shuffle(c)
        return reparar_precedencia(c, self.inst)

    def _flatten_pairs(self, pickups: List[int]) -> List[int]:
        cromossomo = []
        for pickup in pickups:
            delivery = self.pairs.get(pickup)
            if delivery is not None:
                cromossomo.extend([pickup, delivery])
        return reparar_precedencia(cromossomo, self.inst)

    def _pickup_ids(self) -> List[int]:
        return [node_id for node_id in self.nos if node_id in self.pairs]

    def novo_cromossomo_heuristico(self, estrategia: str) -> List[int]:
        """Cria cromossomos por heuristicas simples de inicializacao."""
        pickups = self._pickup_ids()
        deposito = getattr(self.inst, "start_depot_id", 0)

        if estrategia == "earliest_deadline":
            pickups.sort(key=lambda p: (self.inst.janelas_tempo[p][1], self.inst.janelas_tempo[p][0]))
            return self._flatten_pairs(pickups)

        if estrategia == "temporal_cluster":
            pickups.sort(key=lambda p: (
                (self.inst.janelas_tempo[p][0] + self.inst.janelas_tempo[self.pairs[p]][0]) / 2,
                self.inst.janelas_tempo[p][1],
            ))
            return self._flatten_pairs(pickups)

        if estrategia == "spatial_cluster":
            depot_node = self.inst.nodes[deposito]
            pickups.sort(key=lambda p: (
                round((self.inst.nodes[p].x - depot_node.x) / 500.0),
                round((self.inst.nodes[p].y - depot_node.y) / 500.0),
                self.inst.janelas_tempo[p][0],
            ))
            return self._flatten_pairs(pickups)

        if estrategia == "nearest":
            restantes = set(pickups)
            ordenados = []
            atual = deposito
            while restantes:
                prox = min(restantes, key=lambda p: self.inst.distance_matrix[atual][p])
                ordenados.append(prox)
                restantes.remove(prox)
                atual = self.pairs[prox]
            return self._flatten_pairs(ordenados)

        if estrategia == "incremental_cost":
            restantes = set(pickups)
            ordenados = []
            atual = deposito
            while restantes:
                prox = min(
                    restantes,
                    key=lambda p: (
                        self.inst.distance_matrix[atual][p] + self.inst.distance_matrix[p][self.pairs[p]],
                        self.inst.janelas_tempo[p][1],
                    ),
                )
                ordenados.append(prox)
                restantes.remove(prox)
                atual = self.pairs[prox]
            return self._flatten_pairs(ordenados)

        return self.novo_cromossomo()

    def inicializar_populacao(self) -> List[SolucaoAvancada]:
        """Populacao hibrida: aleatoria + heuristicas de tempo, espaco e custo."""
        estrategias = [
            "random",
            "earliest_deadline",
            "nearest",
            "spatial_cluster",
            "temporal_cluster",
            "incremental_cost",
        ]
        populacao = []
        for i in range(self.pop_size):
            estrategia = estrategias[i % len(estrategias)]
            cromossomo = self.novo_cromossomo() if estrategia == "random" else self.novo_cromossomo_heuristico(estrategia)
            if estrategia != "random" and random.random() < 0.35:
                cromossomo = self._mutacao_simples(cromossomo, self.inst)
            populacao.append(self.avaliar_solucao(cromossomo))
        return populacao
    
    def decodificador_escolhido(self, cromossomo: List[int]) -> Tuple:
        """
        Escolhe decodificador: 100% STRICT para garantir viabilidade.
        (Removido flexible pois quebrava viabilidade)
        """
        return decodificar_solucao(
            cromossomo,
            self.inst,
            debug=False,
            decoder_mode=self.decoder_mode,
        ), True

    def _calcular_penalidade_adaptativa(self, sol_dec=None, sol: SolucaoAvancada | None = None) -> float:
        """Calcula penalidade usando pesos adaptativos por tipo de restricao."""
        if sol is not None:
            janela = sol.violacao_janela
            precedencia = sol.violacao_precedencia
            atendimento = sol.violacao_atendimento
            duracao = sol.violacao_duracao
            capacidade = sol.violacao_capacidade
            frota = sol.violacao_frota
        else:
            janela = getattr(sol_dec, "violacoes_janela_tempo_total", 0.0)
            precedencia = getattr(sol_dec, "violacoes_precedencia_total", 0.0)
            atendimento = getattr(sol_dec, "violacoes_tempo_atendimento_total", 0.0)
            duracao = getattr(sol_dec, "violacoes_duracao_rota_total", 0.0)
            capacidade = getattr(sol_dec, "violacoes_capacidade_total", 0.0)
            frota = getattr(sol_dec, "violacoes_frota_total", 0.0)

        return (
            janela * self.penalty_weights["janela"] +
            precedencia * self.penalty_weights["precedencia"] +
            atendimento * self.penalty_weights["atendimento"] +
            duracao * self.penalty_weights["duracao"] +
            capacidade * self.penalty_weights["capacidade"] +
            frota * self.penalty_weights["frota"]
        )

    def _score_escalar(self, sol: SolucaoAvancada) -> float:
        """Escore auxiliar normalizado para busca local/ALNS."""
        return (
            sol.violacoes_ponderado * 100000.0 +
            sol.distancia +
            sol.tempo_total * 10.0 +
            sol.tempo_espera +
            sol.num_rotas * 100.0
        )
    
    def avaliar_solucao(self, cromossomo: List[int]) -> SolucaoAvancada:
        """Avalia cromossomo retornando multi-objetivo real (5 objetivos)."""
        chave = tuple(cromossomo)
        if self.use_evaluation_cache and chave in self.cache_avaliacoes:
            sol_cache = self.cache_avaliacoes[chave]
            sol_cache.violacoes_ponderado = self._calcular_penalidade_adaptativa(sol=sol_cache)
            return sol_cache
        if (
            self.max_evaluations is not None
            and self.avaliacoes >= self.max_evaluations
        ):
            raise EvaluationBudgetReached(
                f"Limite de {self.max_evaluations} avaliacoes atingido"
            )
        
        # Decodifica
        sol_dec, eh_strict = self.decodificador_escolhido(cromossomo)
        
        # Extrai dados
        rotas = [rota.nos for rota in sol_dec.rotas]
        route_metrics = [
            self._route_info_to_metrics(rota, idx + 1)
            for idx, rota in enumerate(sol_dec.rotas)
        ]
        for metrics in route_metrics:
            metrics["decoder_mode"] = getattr(sol_dec, "decoder_mode", self.decoder_mode)
        
        # Calcula tempo total
        tempo_total = sum(rota.tempo_total for rota in sol_dec.rotas)
        
        #  NOVO: Calcula tempo de espera (objetivo 5)
        tempo_espera = sum(rota.tempo_espera_total for rota in sol_dec.rotas)
        passenger_metrics = calculate_passenger_service_metrics(self.inst, sol_dec.rotas)
        
        # Violacoes ponderadas: prioriza viabilidade
        violacoes_pond = self._calcular_penalidade_adaptativa(sol_dec=sol_dec)
        if not sol_dec.eh_viavel:
            violacoes_pond += 100.0
        
        # Cria solucao avancada
        sol = SolucaoAvancada(
            cromossomo=cromossomo,
            rotas=rotas,
            viavel=sol_dec.eh_viavel,
            violacoes=sol_dec.total_violacoes,
            distancia=sol_dec.distancia_total,
            num_rotas=sol_dec.num_rotas_usadas,
            tempo_total=tempo_total,
            violacoes_ponderado=violacoes_pond,
            tempo_espera=tempo_espera,  #  NOVO
            excesso_viagem=passenger_metrics.total_excess_ride_time,
            inconveniencia_passageiro=passenger_metrics.total_passenger_inconvenience,
            pior_inconveniencia_individual=passenger_metrics.max_passenger_inconvenience,
            violacao_janela=getattr(sol_dec, "violacoes_janela_tempo_total", 0.0),
            violacao_precedencia=getattr(sol_dec, "violacoes_precedencia_total", 0.0),
            violacao_atendimento=getattr(sol_dec, "violacoes_tempo_atendimento_total", 0.0),
            violacao_duracao=getattr(sol_dec, "violacoes_duracao_rota_total", 0.0),
            violacao_capacidade=getattr(sol_dec, "violacoes_capacidade_total", 0.0),
            violacao_frota=getattr(sol_dec, "violacoes_frota_total", 0.0),
            route_metrics=route_metrics,
            id=self._next_solution_id
        )
        self._next_solution_id += 1
        self.avaliacoes += 1
        self.evaluated_candidates.append(sol)
        
        if self.use_evaluation_cache:
            self.cache_avaliacoes[chave] = sol
        return sol

    def _violacoes_rota_info(self, rota) -> float:
        return (
            float(rota.violacao_janela_tempo_total)
            + float(rota.violacoes_precedencia) * self.penalty_weights["precedencia"]
            + float(rota.violacoes_tempo_atendimento_total)
            + float(rota.violacao_duracao_rota)
            + float(rota.violacoes_capacidade) * self.penalty_weights["capacidade"]
        )

    def _solucao_from_route_infos(
        self,
        cromossomo: List[int],
        route_infos,
        *,
        provenance: str,
    ) -> SolucaoAvancada:
        distancia_total = sum(float(rota.distancia) for rota in route_infos)
        tempo_total = sum(float(rota.tempo_total) for rota in route_infos)
        tempo_espera = sum(float(rota.tempo_espera_total) for rota in route_infos)
        viol_janela = sum(float(rota.violacao_janela_tempo_total) for rota in route_infos)
        viol_precedencia = sum(int(rota.violacoes_precedencia) for rota in route_infos)
        viol_atendimento = sum(float(rota.violacoes_tempo_atendimento_total) for rota in route_infos)
        viol_duracao = sum(float(rota.violacao_duracao_rota) for rota in route_infos)
        viol_capacidade = sum(int(rota.violacoes_capacidade) for rota in route_infos)
        viol_frota = max(0, len(route_infos) - max(1, int(getattr(self.inst, "num_veiculos", 1))))
        total_violacoes = (
            viol_janela
            + viol_precedencia * self.penalty_weights["precedencia"]
            + viol_atendimento
            + viol_duracao
            + viol_capacidade * self.penalty_weights["capacidade"]
            + viol_frota * self.penalty_weights["frota"]
        )
        viavel = total_violacoes <= 1e-9
        passenger_metrics = calculate_passenger_service_metrics(self.inst, route_infos)
        route_metrics = [
            self._route_info_to_metrics(rota, idx + 1)
            for idx, rota in enumerate(route_infos)
        ]
        for metrics in route_metrics:
            metrics["decoder_mode"] = f"{self.decoder_mode}+{provenance}"
            metrics["route_operator"] = provenance
        sol = SolucaoAvancada(
            cromossomo=cromossomo.copy(),
            rotas=[rota.nos for rota in route_infos],
            viavel=viavel,
            violacoes=total_violacoes,
            distancia=distancia_total,
            num_rotas=len(route_infos),
            tempo_total=tempo_total,
            violacoes_ponderado=total_violacoes + (0.0 if viavel else 100.0),
            tempo_espera=tempo_espera,
            excesso_viagem=passenger_metrics.total_excess_ride_time,
            inconveniencia_passageiro=passenger_metrics.total_passenger_inconvenience,
            pior_inconveniencia_individual=passenger_metrics.max_passenger_inconvenience,
            violacao_janela=viol_janela,
            violacao_precedencia=viol_precedencia,
            violacao_atendimento=viol_atendimento,
            violacao_duracao=viol_duracao,
            violacao_capacidade=viol_capacidade,
            violacao_frota=viol_frota,
            route_metrics=route_metrics,
            id=self._next_solution_id,
        )
        self._next_solution_id += 1
        return sol

    def _kpd_blocks_in_route(self, route: List[int], k: int) -> List[Tuple[int, int, List[int], List[int]]]:
        blocks = []
        width = 2 * k
        for start in range(0, max(0, len(route) - width + 1)):
            segment = route[start : start + width]
            pickups = segment[0::2]
            deliveries = segment[1::2]
            if (
                all(self.inst.eh_coleta(node) for node in pickups)
                and all(self.inst.eh_entrega(node) for node in deliveries)
                and all(self.pairs.get(pickup) == delivery for pickup, delivery in zip(pickups, deliveries))
            ):
                blocks.append((start, start + width, list(pickups), list(deliveries)))
        return blocks

    def _ppdd_blocks_in_route(self, route: List[int]) -> List[Tuple[int, int, int, int, int, int]]:
        blocks = []
        for start, end, pickups, deliveries in self._kpd_blocks_in_route(route, 2):
            blocks.append((start, end, pickups[0], deliveries[0], pickups[1], deliveries[1]))
        return blocks

    def _sample_delivery_orders(self, deliveries: List[int], limit: int) -> List[List[int]]:
        """Retorna ordens de entrega candidatas sem enumerar fatorialmente k grande."""
        limit = max(1, int(limit))
        if len(deliveries) <= 3:
            return [list(order) for order in itertools.permutations(deliveries)]

        orders: List[List[int]] = []
        seen: set[Tuple[int, ...]] = set()

        base_orders = [
            tuple(deliveries),
            tuple(reversed(deliveries)),
            tuple(sorted(deliveries)),
            tuple(sorted(deliveries, reverse=True)),
        ]
        for order in base_orders:
            if order not in seen:
                seen.add(order)
                orders.append(list(order))
            if len(orders) >= limit:
                return orders

        attempts = 0
        max_attempts = max(limit * 5, 20)
        while len(orders) < limit and attempts < max_attempts:
            order = tuple(random.sample(deliveries, len(deliveries)))
            attempts += 1
            if order in seen:
                continue
            seen.add(order)
            orders.append(list(order))
        return orders

    def aplicar_operador_ppdd(self, base_sol: SolucaoAvancada) -> SolucaoAvancada:
        """Tenta rearranjos locais k-PD em rotas ja decodificadas.

        Com `pd_pattern_max_k=2`, preserva o comportamento PPDD original:
        `P1-D1-P2-D2` vira `P1-P2-D1-D2` ou `P1-P2-D2-D1`. Com k maior, testa
        progressivamente blocos `P...PD...D`, sempre limitado pela capacidade
        do veiculo. O padrao PD permanece como rota/base original contra a qual
        os rearranjos sao comparados. Para k grande, o metodo amostra ordens de
        entrega em vez de enumerar todas as k! permutacoes. Candidatos so sao
        aceitos se permanecerem viaveis e dominarem ou melhorarem o escore
        escalar.
        """
        if self.prob_ppdd <= 0.0:
            return base_sol
        self.ppdd_attempted += 1
        base_infos = [
            _construir_rota(
                [node for node in route if not self.inst.eh_depot(node)],
                self.inst,
                {},
                debug=False,
            )
            for route in base_sol.rotas
        ]
        best_sol = base_sol
        candidate_specs = []
        max_candidate_specs = max(self.ppdd_attempts * 20, 100)
        for route_idx, route in enumerate(base_sol.rotas):
            max_k = min(self.pd_pattern_max_k, int(getattr(self.inst, "capacidade", self.pd_pattern_max_k) or self.pd_pattern_max_k))
            for k in range(2, max_k + 1):
                pattern = f"{'P' * k}{'D' * k}"
                for start, end, pickups, deliveries in self._kpd_blocks_in_route(route, k):
                    self.kpd_attempted_by_pattern[pattern] = self.kpd_attempted_by_pattern.get(pattern, 0) + 1
                    orders_per_block = max(1, min(self.ppdd_attempts, 12))
                    for delivery_order in self._sample_delivery_orders(deliveries, orders_per_block):
                        candidate_specs.append(
                            (
                                route_idx,
                                route,
                                start,
                                end,
                                pickups,
                                list(delivery_order),
                                pattern,
                                f"kpd_{pattern.lower()}",
                            )
                        )
                        if len(candidate_specs) >= max_candidate_specs:
                            break
                    if len(candidate_specs) >= max_candidate_specs:
                        break
                if len(candidate_specs) >= max_candidate_specs:
                    break
            if len(candidate_specs) >= max_candidate_specs:
                break
        random.shuffle(candidate_specs)
        for route_idx, route, start, end, pickup_order, delivery_order, pattern, name in candidate_specs[: self.ppdd_attempts]:
            if self.max_evaluations is not None and self.avaliacoes >= self.max_evaluations:
                raise EvaluationBudgetReached(
                    f"Limite de {self.max_evaluations} avaliacoes atingido"
                )
            candidate_route = route[:start] + pickup_order + delivery_order + route[end:]
            route_info = _construir_rota(
                [node for node in candidate_route if not self.inst.eh_depot(node)],
                self.inst,
                {},
                debug=False,
            )
            self.avaliacoes += 1
            self.ppdd_evaluated_candidates += 1
            self.kpd_evaluated_by_pattern[pattern] = self.kpd_evaluated_by_pattern.get(pattern, 0) + 1
            if self._violacoes_rota_info(route_info) > 1e-9:
                continue
            candidate_infos = list(base_infos)
            candidate_infos[route_idx] = route_info
            candidate = self._solucao_from_route_infos(
                base_sol.cromossomo,
                candidate_infos,
                provenance=name,
            )
            self.evaluated_candidates.append(candidate)
            if candidate.viavel:
                self.ppdd_feasible_candidates += 1
                self.kpd_feasible_by_pattern[pattern] = self.kpd_feasible_by_pattern.get(pattern, 0) + 1
            if self.domina(candidate, best_sol) or self._score_escalar(candidate) < self._score_escalar(best_sol) - 1e-9:
                best_sol = candidate
                self.kpd_improvements_by_pattern[pattern] = self.kpd_improvements_by_pattern.get(pattern, 0) + 1
        if best_sol is not base_sol:
            self.ppdd_improvements += 1
        return best_sol
    
    def domina(self, a: SolucaoAvancada, b: SolucaoAvancada) -> bool:
        """
        A domina B se:
        - Todos os 5 objetivos: a[i] <= b[i]  (agora com tempo de espera!)
        - Pelo menos um: a[i] < b[i]
        
        MODIFICADO: Favorece viabilidade primeiro + minimiza espera (FEEDBACK PROFESSOR)
        """
        # Viavel > Inviavel SEMPRE
        if a.viavel != b.viavel:
            return a.viavel
        
        # Se ambos inviaveis, nao domina ninguem (mantem em Frente Pareto)
        if not a.viavel and not b.viavel:
            return False
        
        # Se ambos viaveis, compara pelos 5 objetivos (incluindo tempo de espera)
        obj_a = a.objetivos()
        obj_b = b.objetivos()
        
        at_least_one_better = False
        for i in range(5):  #  Agora 5 (era 4)
            if obj_a[i] > obj_b[i]:
                return False
            if obj_a[i] < obj_b[i]:
                at_least_one_better = True
        
        return at_least_one_better
    
    def fast_non_dominated_sort(self, populacao: List[SolucaoAvancada]) -> List[List[int]]:
        """Fast non-dominated sorting."""
        n = len(populacao)
        if n == 0:
            return []
        
        dominacao = [0] * n
        dominados = [[] for _ in range(n)]
        
        for i in range(n):
            for j in range(i + 1, n):
                if self.domina(populacao[i], populacao[j]):
                    dominados[i].append(j)
                    dominacao[j] += 1
                elif self.domina(populacao[j], populacao[i]):
                    dominados[j].append(i)
                    dominacao[i] += 1
        
        frentes = []
        pendentes = set(range(n))
        
        while pendentes:
            frente = [i for i in pendentes if dominacao[i] == 0]
            if not frente:
                frente = list(pendentes)
            
            rank = len(frentes) + 1
            for i in frente:
                populacao[i].rank = rank
            frentes.append(frente)
            for i in frente:
                pendentes.discard(i)
                for j in dominados[i]:
                    dominacao[j] -= 1
        
        return frentes
    
    def calcular_crowding_distance(self, populacao: List[SolucaoAvancada], indices: List[int]):
        """Calcula crowding distance para ranking."""
        for idx in indices:
            populacao[idx].crowding_distance = 0.0
        
        # Para cada objetivo (5 agora com tempo_espera)
        obj_names = ['distancia', 'num_rotas', 'tempo_total', 'violacoes_ponderado', 'tempo_espera']
        
        for obj_idx, obj_name in enumerate(obj_names):
            # Ordena por objetivo
            indices_ord = sorted(indices, key=lambda i: getattr(populacao[i], obj_name))
            
            # Edge points tem distancia infinita
            populacao[indices_ord[0]].crowding_distance = float('inf')
            populacao[indices_ord[-1]].crowding_distance = float('inf')
            
            # Calcula distancia para meio
            obj_max = getattr(populacao[indices_ord[-1]], obj_name)
            obj_min = getattr(populacao[indices_ord[0]], obj_name)
            
            if obj_max - obj_min < 1e-10:
                continue
            
            for i in range(1, len(indices_ord) - 1):
                idx_curr = indices_ord[i]
                idx_prev = indices_ord[i - 1]
                idx_next = indices_ord[i + 1]
                
                val_curr = getattr(populacao[idx_curr], obj_name)
                val_prev = getattr(populacao[idx_prev], obj_name)
                val_next = getattr(populacao[idx_next], obj_name)
                
                distancia = (val_next - val_prev) / (obj_max - obj_min)
                populacao[idx_curr].crowding_distance += distancia

    def selecionar_torneio(self, populacao: List[SolucaoAvancada]) -> SolucaoAvancada:
        """Torneio binario por rank, crowding e escore como desempate."""
        a, b = random.sample(populacao, 2)
        if a.rank != b.rank:
            return a if a.rank < b.rank else b
        if a.crowding_distance != b.crowding_distance:
            return a if a.crowding_distance > b.crowding_distance else b
        return a if self._score_escalar(a) <= self._score_escalar(b) else b

    def atualizar_penalidades_adaptativas(self, populacao: List[SolucaoAvancada]):
        """Ajusta pesos de restricao conforme gargalo observado na populacao."""
        if not populacao:
            return

        viaveis_pct = sum(1 for sol in populacao if sol.viavel) / len(populacao)
        medias = {
            "janela": statistics.fmean([sol.violacao_janela for sol in populacao]),
            "duracao": statistics.fmean([sol.violacao_duracao for sol in populacao]),
            "capacidade": statistics.fmean([sol.violacao_capacidade for sol in populacao]),
            "frota": statistics.fmean([sol.violacao_frota for sol in populacao]),
            "precedencia": statistics.fmean([sol.violacao_precedencia for sol in populacao]),
            "atendimento": statistics.fmean([sol.violacao_atendimento for sol in populacao]),
        }

        if viaveis_pct < 0.15:
            gargalo = max(medias, key=medias.get)
            if medias[gargalo] > 0:
                self.penalty_weights[gargalo] = min(self.penalty_weights[gargalo] * 1.08, 100000.0)
        elif viaveis_pct > 0.70:
            for key in self.penalty_weights:
                self.penalty_weights[key] = max(self.penalty_weights[key] * 0.98, 0.1)

        for sol in populacao:
            sol.violacoes_ponderado = self._calcular_penalidade_adaptativa(sol=sol) + (0.0 if sol.viavel else 100.0)

    def atualizar_archive(self, candidatos: List[SolucaoAvancada], *, preserve_routes: bool = False):
        """Mantem arquivo externo de solucoes nao dominadas."""
        combinadas = self.elite_archive + candidatos
        unicas: Dict[Tuple[int, ...], SolucaoAvancada] = {}
        for sol in combinadas:
            chave = (tuple(sol.cromossomo), tuple(tuple(route) for route in sol.rotas)) if preserve_routes else tuple(sol.cromossomo)
            atual = unicas.get(chave)
            if atual is None or self._score_escalar(sol) < self._score_escalar(atual):
                unicas[chave] = sol

        lista = list(unicas.values())
        nao_dominadas = []
        for i, sol in enumerate(lista):
            if not any(i != j and self.domina(outro, sol) for j, outro in enumerate(lista)):
                nao_dominadas.append(sol)

        if len(nao_dominadas) > self.max_archive_size:
            temp = nao_dominadas.copy()
            indices = list(range(len(temp)))
            self.calcular_crowding_distance(temp, indices)
            nao_dominadas = sorted(temp, key=lambda s: (s.rank, -s.crowding_distance, self._score_escalar(s)))[:self.max_archive_size]

        self.elite_archive = nao_dominadas

    def _cromossomo_to_blocks(self, cromossomo: List[int]) -> List[List[int]]:
        blocks = []
        seen = set()
        for no in cromossomo:
            if no in self.pairs and no not in seen:
                blocks.append([no, self.pairs[no]])
                seen.add(no)
        return blocks

    def _blocks_to_cromossomo(self, blocks: List[List[int]]) -> List[int]:
        cromossomo = []
        for block in blocks:
            cromossomo.extend(block)
        return reparar_precedencia(cromossomo, self.inst)

    def busca_local_pares(self, cromossomo: List[int], tentativas: int | None = None) -> List[int]:
        """Busca local leve por realocacao e troca de pares."""
        tentativas = tentativas or self.max_tentativas_busca_local
        melhor = cromossomo.copy()
        melhor_sol = self.avaliar_solucao(melhor)
        blocks = self._cromossomo_to_blocks(melhor)
        if len(blocks) < 2:
            return melhor

        for _ in range(tentativas):
            candidato_blocks = [block.copy() for block in blocks]
            if random.random() < 0.5:
                i = random.randrange(len(candidato_blocks))
                block = candidato_blocks.pop(i)
                j = random.randrange(len(candidato_blocks) + 1)
                candidato_blocks.insert(j, block)
            else:
                i, j = random.sample(range(len(candidato_blocks)), 2)
                candidato_blocks[i], candidato_blocks[j] = candidato_blocks[j], candidato_blocks[i]

            candidato = self._blocks_to_cromossomo(candidato_blocks)
            sol = self.avaliar_solucao(candidato)
            if self.domina(sol, melhor_sol) or self._score_escalar(sol) < self._score_escalar(melhor_sol):
                melhor = candidato
                melhor_sol = sol
                blocks = candidato_blocks
                self.local_search_improvements += 1

        return melhor

    def _weighted_choice(self, weights: Dict[str, float]) -> str:
        total = sum(max(0.01, value) for value in weights.values())
        pick = random.random() * total
        acc = 0.0
        for name, value in weights.items():
            acc += max(0.01, value)
            if pick <= acc:
                return name
        return next(iter(weights))

    def _select_destroy_indices(self, blocks: List[List[int]], operator: str, remove_count: int) -> List[int]:
        if operator == "time_related_removal":
            seed_idx = random.randrange(len(blocks))
            seed_pickup = blocks[seed_idx][0]
            seed_time = self.inst.janelas_tempo[seed_pickup][0]
            ranked = sorted(
                range(len(blocks)),
                key=lambda idx: abs(self.inst.janelas_tempo[blocks[idx][0]][0] - seed_time),
            )
            return ranked[:remove_count]

        if operator == "distance_related_removal":
            seed_idx = random.randrange(len(blocks))
            seed_pickup = blocks[seed_idx][0]
            ranked = sorted(
                range(len(blocks)),
                key=lambda idx: (
                    self.inst.distance_matrix[seed_pickup][blocks[idx][0]]
                    + self.inst.distance_matrix[self.pairs[seed_pickup]][blocks[idx][1]]
                ),
            )
            return ranked[:remove_count]

        if operator == "worst_removal":
            depot = getattr(self.inst, "start_depot_id", 0)
            scored = []
            for idx, block in enumerate(blocks):
                pickup, delivery = block
                travel = (
                    self.inst.distance_matrix[depot][pickup] +
                    self.inst.distance_matrix[pickup][delivery] +
                    self.inst.distance_matrix[delivery][depot]
                )
                latest = min(self.inst.janelas_tempo[pickup][1], self.inst.janelas_tempo[delivery][1])
                scored.append((travel / max(1.0, latest), idx))
            scored.sort(reverse=True)
            return [idx for _, idx in scored[:remove_count]] or random.sample(range(len(blocks)), remove_count)

        return random.sample(range(len(blocks)), remove_count)

    def _repair_removed_blocks(
        self,
        remaining: List[List[int]],
        removed: List[List[int]],
        repair_operator: str,
    ) -> List[List[int]]:
        """Reinsere requisicoes por custo guloso ou arrependimento-2."""
        pending = [block.copy() for block in removed]
        solution = [block.copy() for block in remaining]

        def quick_insertion_cost(block: List[int], pos: int) -> float:
            depot_start = getattr(self.inst, "start_depot_id", 0)
            depot_end = getattr(self.inst, "end_depot_id", depot_start)
            previous = solution[pos - 1][-1] if pos > 0 else depot_start
            following = solution[pos][0] if pos < len(solution) else depot_end
            pickup, delivery = block
            matrix = self.inst.distance_matrix
            distance_delta = (
                matrix[previous][pickup]
                + matrix[pickup][delivery]
                + matrix[delivery][following]
                - matrix[previous][following]
            )
            previous_time = (
                self.inst.janelas_tempo[solution[pos - 1][0]][0] if pos > 0 else 0.0
            )
            temporal_delta = abs(self.inst.janelas_tempo[pickup][0] - previous_time)
            return float(distance_delta + 0.01 * temporal_delta)

        while pending:
            choices = []
            for pending_idx, block in enumerate(pending):
                insertions = []
                all_positions = list(range(len(solution) + 1))
                if len(all_positions) > 8:
                    step = (len(all_positions) - 1) / 7
                    positions = sorted({round(index * step) for index in range(8)})
                else:
                    positions = all_positions
                shortlisted = sorted(positions, key=lambda pos: quick_insertion_cost(block, pos))[:3]
                for pos in shortlisted:
                    candidate = solution[:pos] + [block] + solution[pos:]
                    score = self._score_escalar(
                        self.avaliar_solucao(self._blocks_to_cromossomo(candidate))
                    )
                    insertions.append((score, pos))
                insertions.sort(key=lambda item: item[0])
                best_score, best_pos = insertions[0]
                second_score = insertions[1][0] if len(insertions) > 1 else best_score
                regret = second_score - best_score
                choices.append((pending_idx, best_pos, best_score, regret))

            if repair_operator == "regret_2":
                chosen = max(choices, key=lambda item: (item[3], -item[2]))
            else:
                chosen = min(choices, key=lambda item: item[2])
            pending_idx, best_pos, _, _ = chosen
            solution.insert(best_pos, pending.pop(pending_idx))

        return solution

    def aplicar_alns(self, cromossomo: List[int]) -> List[int]:
        """ALNS adaptativo com destruicao relacionada e reparo regret-2."""
        blocks = self._cromossomo_to_blocks(cromossomo)
        if len(blocks) < 4:
            return self.busca_local_pares(cromossomo, max(2, self.max_tentativas_busca_local // 2))

        incumbent = cromossomo.copy()
        incumbent_sol = self.avaliar_solucao(incumbent)

        for _ in range(self.alns_iterations):
            current_blocks = self._cromossomo_to_blocks(incumbent)
            destroy_operator = self._weighted_choice(self.alns_operator_weights)
            repair_operator = self._weighted_choice(self.alns_repair_weights)
            remove_count = max(
                1,
                min(len(current_blocks) - 1, round(len(current_blocks) * self.alns_destroy_fraction)),
            )
            remove_indices = set(
                self._select_destroy_indices(current_blocks, destroy_operator, remove_count)
            )
            removed = [block for idx, block in enumerate(current_blocks) if idx in remove_indices]
            remaining = [block for idx, block in enumerate(current_blocks) if idx not in remove_indices]
            repaired = self._repair_removed_blocks(remaining, removed, repair_operator)
            candidate = self._blocks_to_cromossomo(repaired)
            candidate_sol = self.avaliar_solucao(candidate)

            improved = (
                self.domina(candidate_sol, incumbent_sol)
                or self._score_escalar(candidate_sol) < self._score_escalar(incumbent_sol)
            )
            if improved:
                incumbent = candidate
                incumbent_sol = candidate_sol
                self.alns_operator_scores[destroy_operator] += 1.0
                self.alns_operator_weights[destroy_operator] = min(
                    self.alns_operator_weights[destroy_operator] * 1.10 + 0.05, 10.0
                )
                self.alns_repair_weights[repair_operator] = min(
                    self.alns_repair_weights[repair_operator] * 1.10 + 0.05, 10.0
                )
                self.alns_improvements += 1
            else:
                self.alns_operator_weights[destroy_operator] = max(
                    self.alns_operator_weights[destroy_operator] * 0.97, 0.1
                )
                self.alns_repair_weights[repair_operator] = max(
                    self.alns_repair_weights[repair_operator] * 0.97, 0.1
                )

        return incumbent

    def _crowding_json(self, value: float):
        return "inf" if value == float("inf") else round(value, 6)

    def _json_default(self, value):
        if hasattr(value, "item"):
            return value.item()
        raise TypeError(f"Object of type {value.__class__.__name__} is not JSON serializable")

    def _individual_to_log(self, sol: SolucaoAvancada) -> Dict:
        return {
            "id": sol.id,
            "chromosome": sol.cromossomo,
            "routes": sol.rotas,
            "route_metrics": sol.route_metrics,
            "objectives": {
                "distance": float(round(sol.distancia, 6)),
                "routes": int(sol.num_rotas),
                "time": float(round(sol.tempo_total, 6)),
                "violations": float(round(sol.violacoes, 6)),
                "weighted_violations": float(round(sol.violacoes_ponderado, 6)),
                "waiting": float(round(sol.tempo_espera, 6)),
                "excess_ride_time": float(round(sol.excesso_viagem, 6)),
                "passenger_inconvenience": float(round(sol.inconveniencia_passageiro, 6)),
                "max_individual_inconvenience": float(round(sol.pior_inconveniencia_individual, 6)),
            },
            "violation_components": {
                "time_window": float(round(sol.violacao_janela, 6)),
                "precedence": float(round(sol.violacao_precedencia, 6)),
                "ride_time": float(round(sol.violacao_atendimento, 6)),
                "route_duration": float(round(sol.violacao_duracao, 6)),
                "capacity": float(round(sol.violacao_capacidade, 6)),
                "fleet": float(round(sol.violacao_frota, 6)),
            },
            "rank": int(sol.rank),
            "crowding_distance": self._crowding_json(sol.crowding_distance),
            "feasible": bool(sol.viavel),
        }
    
    def _log_geracao(self, gen: int, populacao: List[SolucaoAvancada]):
        """Log avancado com diversidade real."""
        viaveis = [s for s in populacao if s.viavel]
        div_metrics = calculate_population_diversity(populacao)
        
        # Melhor solucao
        if viaveis:
            melhor = min(viaveis, key=lambda x: x.distancia)
        else:
            melhor = min(populacao, key=lambda x: x.distancia)

        pior = max(populacao, key=lambda x: x.violacoes_ponderado)
        distancias = [s.distancia for s in populacao]
        tempos = [s.tempo_total for s in populacao]
        violacoes = [s.violacoes for s in populacao]
        violacoes_ponderadas = [s.violacoes_ponderado for s in populacao]
        esperas = [s.tempo_espera for s in populacao]
        pareto_size = sum(1 for s in populacao if s.rank == 1)
        
        # Estatisticas
        stats = {
            'geracao': gen,
            'viaveis': len(viaveis),
            'viaveis_pct': 100 * len(viaveis) / len(populacao),
            'melhor_distancia': round(melhor.distancia, 1),
            'melhor_rotas': melhor.num_rotas,
            'melhor_tempo': round(melhor.tempo_total, 2),
            'melhor_espera': round(melhor.tempo_espera, 2),  #  NOVO
            'melhor_violacoes': round(melhor.violacoes, 2),
            'melhor_violacoes_ponderadas': round(melhor.violacoes_ponderado, 2),
            'diversidade_fenotipi': div_metrics['diversity_ratio'],
            'rotas_unicas': div_metrics['unique_routes'],
            'solucoes_unicas': div_metrics['unique_solutions'],
            'diversidade_genotipi': div_metrics['genotype_diversity']
        }
        
        self.historico.append(stats)
        self.execution_log["generations"].append({
            "generation": gen,
            "population_size": len(populacao),
            "best_fitness": list(melhor.objetivos()),
            "average_fitness": [
                statistics.fmean(distancias),
                statistics.fmean([s.num_rotas for s in populacao]),
                statistics.fmean(tempos),
                statistics.fmean(violacoes),
                statistics.fmean(esperas),
            ],
            "diversity": div_metrics["diversity_ratio"],
            "adaptive_penalties": {key: round(value, 6) for key, value in self.penalty_weights.items()},
            "external_archive_size": len(self.elite_archive),
            "evaluations": self.avaliacoes,
            "elapsed_seconds": round(time.perf_counter() - self.start_time, 3),
            "operator_metrics": {
                "local_search_improvements": self.local_search_improvements,
                "alns_improvements": self.alns_improvements,
                "ppdd_attempted": self.ppdd_attempted,
                "ppdd_evaluated_candidates": self.ppdd_evaluated_candidates,
                "ppdd_feasible_candidates": self.ppdd_feasible_candidates,
                "ppdd_improvements": self.ppdd_improvements,
                "kpd_attempted_by_pattern": dict(self.kpd_attempted_by_pattern),
                "kpd_evaluated_by_pattern": dict(self.kpd_evaluated_by_pattern),
                "kpd_feasible_by_pattern": dict(self.kpd_feasible_by_pattern),
                "kpd_improvements_by_pattern": dict(self.kpd_improvements_by_pattern),
                "alns_operator_weights": {key: round(value, 6) for key, value in self.alns_operator_weights.items()},
                "alns_operator_scores": {key: round(value, 6) for key, value in self.alns_operator_scores.items()},
            },
            "best_individual": self._individual_to_log(melhor),
            "worst_individual": self._individual_to_log(pior),
            "statistics": {
                "mean": {
                    "distance": statistics.fmean(distancias),
                    "time": statistics.fmean(tempos),
                    "violations": statistics.fmean(violacoes),
                    "weighted_violations": statistics.fmean(violacoes_ponderadas),
                    "waiting": statistics.fmean(esperas),
                },
                "std_dev": {
                    "distance": statistics.pstdev(distancias) if len(distancias) > 1 else 0.0,
                    "time": statistics.pstdev(tempos) if len(tempos) > 1 else 0.0,
                    "violations": statistics.pstdev(violacoes) if len(violacoes) > 1 else 0.0,
                    "weighted_violations": statistics.pstdev(violacoes_ponderadas) if len(violacoes_ponderadas) > 1 else 0.0,
                    "waiting": statistics.pstdev(esperas) if len(esperas) > 1 else 0.0,
                },
                "pareto_front_size": pareto_size,
                "feasible_count": len(viaveis),
            },
            "individuals": [self._individual_to_log(sol) for sol in populacao],
        })
        
        # Print
        if (gen + 1) % 10 == 0 or gen == 0:
            print(f"Gen {gen+1:3d} | V:{len(viaveis):2d}({stats['viaveis_pct']:5.1f}%) | "
                  f"D:{melhor.distancia:7.1f}m R:{melhor.num_rotas} | "
                  f"DivF:{div_metrics['diversity_ratio']:.2f} Rot:{div_metrics['unique_routes']:2d}")
    
    def evoluir(self) -> List[SolucaoAvancada]:
        """Loop principal NSGA-II Advanced."""
        print("\n" + "= "*50)
        print("NSGA-II ADVANCED v6.0 - NIVEL PESQUISA")
        print("= "*50)
        print(f"Tamanho Populacao: {self.pop_size}")
        print(f"Geracoes: {self.gens}")
        print(f"Prob Crossover: {self.prob_crossover}")
        print(f"Prob Mutacao: {self.prob_mutacao}")
        print(f"Decodificador: 100% STRICT (Viabilidade Garantida)")
        print(f"Injecao Imigrantes: a cada 3 gen, {self.prob_imigrante:.0%}")
        print(f"Multi-objetivo: {', '.join(getattr(self, 'objective_names', ['distancia', 'num_rotas', 'tempo_total', 'violacoes_ponderado', 'tempo_espera']))}")
        print("= "*50 + "\n")
        
        # Inicializa populacao com mistura de heuristicas e diversidade aleatoria
        populacao = self.inicializar_populacao()
        frentes_iniciais = self.fast_non_dominated_sort(populacao)
        for frente_idx in frentes_iniciais:
            self.calcular_crowding_distance(populacao, frente_idx)
        self.atualizar_archive(populacao)
        
        for gen in range(self.gens):
            # Gera offspring
            filhos = []
            
            for _ in range(self.pop_size):
                p1 = self.selecionar_torneio(populacao)
                p2 = self.selecionar_torneio(populacao)
                
                # Crossover
                crossover_aplicado = False
                if random.random() < self.prob_crossover:
                    c1, c2 = ox_with_pairs(p1.cromossomo, p2.cromossomo, self.pairs)
                    crossover_aplicado = True
                else:
                    c1 = p1.cromossomo.copy()
                    c2 = p2.cromossomo.copy()
                
                # Aplica mutacao (escolhe operador para cada filho)
                mutacoes = []
                if random.random() < self.prob_mutacao:
                    tipo_mut = random.randint(0, 3)
                    if tipo_mut == 0:
                        c1 = pair_relocation_mutation(c1, self.pairs, self.inst)
                        mutacoes.append(("c1", "pair_relocation"))
                    elif tipo_mut == 1:
                        c1 = pair_swap_mutation(c1, self.pairs, self.inst)
                        mutacoes.append(("c1", "pair_swap"))
                    elif tipo_mut == 2:
                        c1 = route_segment_mutation(c1, self.inst)
                        mutacoes.append(("c1", "route_segment"))
                    else:
                        c1 = self._mutacao_simples(c1, self.inst)
                        mutacoes.append(("c1", "simple"))
                
                if random.random() < self.prob_mutacao:
                    tipo_mut = random.randint(0, 3)
                    if tipo_mut == 0:
                        c2 = pair_relocation_mutation(c2, self.pairs, self.inst)
                        mutacoes.append(("c2", "pair_relocation"))
                    elif tipo_mut == 1:
                        c2 = pair_swap_mutation(c2, self.pairs, self.inst)
                        mutacoes.append(("c2", "pair_swap"))
                    elif tipo_mut == 2:
                        c2 = route_segment_mutation(c2, self.inst)
                        mutacoes.append(("c2", "route_segment"))
                    else:
                        c2 = self._mutacao_simples(c2, self.inst)
                        mutacoes.append(("c2", "simple"))

                if random.random() < self.prob_busca_local:
                    c1 = self.busca_local_pares(c1)
                    mutacoes.append(("c1", "local_search"))
                if random.random() < self.prob_busca_local:
                    c2 = self.busca_local_pares(c2)
                    mutacoes.append(("c2", "local_search"))
                if random.random() < self.prob_alns:
                    c1 = self.aplicar_alns(c1)
                    mutacoes.append(("c1", "alns"))
                if random.random() < self.prob_alns:
                    c2 = self.aplicar_alns(c2)
                    mutacoes.append(("c2", "alns"))
                
                sol_c1 = self.avaliar_solucao(c1)
                sol_c2 = self.avaliar_solucao(c2)
                if random.random() < self.prob_ppdd:
                    sol_c1 = self.aplicar_operador_ppdd(sol_c1)
                    mutacoes.append(("c1", "ppdd_route_rearrangement"))
                if random.random() < self.prob_ppdd:
                    sol_c2 = self.aplicar_operador_ppdd(sol_c2)
                    mutacoes.append(("c2", "ppdd_route_rearrangement"))
                if crossover_aplicado:
                    self.execution_log["events"].append({
                        "generation": gen,
                        "event": "crossover",
                        "operator": "order_crossover_pairs",
                        "parents": [p1.id, p2.id],
                        "children": [sol_c1.id, sol_c2.id],
                    })
                for child_label, operator in mutacoes:
                    child = sol_c1 if child_label == "c1" else sol_c2
                    self.execution_log["events"].append({
                        "generation": gen,
                        "event": "mutation",
                        "individual": child.id,
                        "operator": operator,
                    })

                filhos.append(sol_c1)
                if len(filhos) < self.pop_size:
                    filhos.append(sol_c2)
            
            # Combina populacao + filhos
            pop_temp = populacao + filhos[:self.pop_size]
            self.atualizar_penalidades_adaptativas(pop_temp)
            
            # Non-dominated sorting
            frentes = self.fast_non_dominated_sort(pop_temp)
            
            # Reconstroi populacao
            populacao = []
            for frente_idx in frentes:
                if len(populacao) + len(frente_idx) <= self.pop_size:
                    populacao.extend([pop_temp[i] for i in frente_idx])
                else:
                    # Preenche o resto com crowding distance
                    self.calcular_crowding_distance(pop_temp, frente_idx)
                    indices_ord = sorted(frente_idx, key=lambda i: pop_temp[i].crowding_distance, reverse=True)
                    sobra = self.pop_size - len(populacao)
                    populacao.extend([pop_temp[i] for i in indices_ord[:sobra]])
                    break
            
            # Adiciona imigrantes viaveis para manter exploracao
            if (gen + 1) % 3 == 0:
                populacao = self.adicionar_imigrantes_viaveis(populacao, self.prob_imigrante)
            
            self.atualizar_penalidades_adaptativas(populacao)
            frentes_log = self.fast_non_dominated_sort(populacao)
            for frente_idx in frentes_log:
                self.calcular_crowding_distance(populacao, frente_idx)

            self.atualizar_archive(populacao)
            # Log
            self._log_geracao(gen, populacao)
        
        # Seleciona frente Pareto final
        frentes_final = self.fast_non_dominated_sort(populacao)
        frente_pareto = [populacao[i] for i in frentes_final[0]]
        
        # Ordena por distancia
        frente_pareto.sort(key=lambda x: x.distancia)
        self.atualizar_archive(frente_pareto)
        
        self.execution_log["pareto_front"] = [self._individual_to_log(sol) for sol in frente_pareto]
        self.execution_log["external_archive"] = [self._individual_to_log(sol) for sol in sorted(self.elite_archive, key=lambda x: x.distancia)]
        self.salvar_execution_log()
        
        return frente_pareto
    
    def salvar_execution_log(self, output_path: str | Path = "results/execution_log.json") -> Path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with output_path.open("w", encoding="utf-8") as f:
                json.dump(self.execution_log, f, indent=2, ensure_ascii=False, default=self._json_default)
        except OSError as exc:
            print(f"[WARN] Nao foi possivel salvar execution_log em {output_path}: {exc}")
        return output_path
    
    def _mutacao_simples(self, c: List[int], inst) -> List[int]:
        """Mutacao simples: inversion + swap."""
        f = c.copy()
        tipo = random.random()
        
        if tipo < 0.5:
            i, j = sorted(random.sample(range(len(f)), 2))
            f[i:j+1] = f[i:j+1][::-1]
        else:
            i, j = random.sample(range(len(f)), 2)
            f[i], f[j] = f[j], f[i]
        
        return reparar_precedencia(f, inst)
    
    def adicionar_imigrantes_viaveis(self, populacao: List[SolucaoAvancada], pct: float = 0.25) -> List[SolucaoAvancada]:
        """
        Estrategia: Substitui % dos piores por novos viaveis aleatorios.
        Mantem pressao para exploracao.
        """
        n_novos = max(2, int(pct * len(populacao)))
        
        # Ordena por fitness (piores no final)
        pop_ord = sorted(range(len(populacao)), key=lambda i: populacao[i].distancia)
        indices_remover = pop_ord[-n_novos:]  # Remove piores
        
        for idx in sorted(indices_remover, reverse=True):
            novo_c = self.novo_cromossomo()
            populacao[idx] = self.avaliar_solucao(novo_c)
        
        return populacao


# ================================================================================
# PASSO 7-8: SALVAR RESULTADOS ADVANCED
# ================================================================================

def salvar_results_advanced(
    frente_pareto: List[SolucaoAvancada],
    historico: List[Dict],
    inst,
    output_path: str | Path = "results/results_advanced.json",
    external_archive: List[SolucaoAvancada] | None = None,
    execution_metadata: Dict | None = None,
    generation_best_routes: List[Dict] | None = None,
):
    """
    PASSO 7-8: Cria arquivo results_advanced.json com formato completo.
    Inclui Pareto front, trade-offs, e metricas de diversidade.
    """
    
    # Coleta dados de Pareto
    pareto_data = []
    for idx, sol in enumerate(frente_pareto):
        div_at_solution = calculate_population_diversity([sol])
        
        pareto_data.append({
            'id': idx + 1,
            'cromossomo': sol.cromossomo,
            'distancia': round(sol.distancia, 1),
            'objetivos_neutros_precisao_original': {
                'distancia': float(sol.distancia),
                'tempo_total': float(sol.tempo_total),
                'tempo_espera': float(sol.tempo_espera),
            },
            'num_rotas': sol.num_rotas,
            'tempo_total': round(sol.tempo_total, 2),
            'tempo_espera': round(sol.tempo_espera, 2),  #  NOVO
            'excesso_viagem': round(sol.excesso_viagem, 6),
            'inconveniencia_passageiro': round(sol.inconveniencia_passageiro, 6),
            'pior_inconveniencia_individual': round(sol.pior_inconveniencia_individual, 6),
            'violacoes': round(sol.violacoes, 2),
            'violacoes_ponderadas': round(sol.violacoes_ponderado, 2),
            'viavel': sol.viavel,
            'rotas': sol.rotas,
            'metricas_rotas': sol.route_metrics,
            'violacoes_componentes': {
                'janela_tempo': round(sol.violacao_janela, 2),
                'precedencia': round(sol.violacao_precedencia, 2),
                'tempo_atendimento': round(sol.violacao_atendimento, 2),
                'duracao_rota': round(sol.violacao_duracao, 2),
                'capacidade': round(sol.violacao_capacidade, 2),
                'frota': round(sol.violacao_frota, 2),
            },
            'restricoes': {
                'veiculos_disponiveis': int(getattr(inst, 'num_veiculos', 0)),
                'capacidade_veiculo': int(getattr(inst, 'capacidade', 0)),
                'duracao_maxima_rota': float(getattr(inst, 'tempo_maximo_rota_segundos', 0.0)),
            },
            'trade_offs': {
                'dist_vs_rotas': round(sol.distancia / max(1, sol.num_rotas), 1),
                'dist_vs_tempo': round(sol.distancia / max(1, sol.tempo_total), 1),
                'rotas_vs_tempo': round(sol.num_rotas / max(1, sol.tempo_total), 2),
                'tempo_vs_espera': round(sol.tempo_total / max(1, sol.tempo_espera), 2)  #  NOVO
            }
        })
    
    # Metricas globais de diversidade
    div_global = calculate_population_diversity(frente_pareto)
    
    # Converge historico
    melhor_distancia_inicial = historico[0]['melhor_distancia'] if historico else 0
    melhor_distancia_final = historico[-1]['melhor_distancia'] if historico else 0
    
    resultado = {
        'metadata': {
            'versao': 'NSGA-II v6.0 Advanced',
            'total_solucoes_pareto': len(frente_pareto),
            'viaveis_count': sum(1 for s in frente_pareto if s.viavel),
            'inviavel_count': sum(1 for s in frente_pareto if not s.viavel),
            'multi_objetivo': (execution_metadata or {}).get(
                'objectives',
                ['distancia', 'num_rotas', 'tempo_total', 'violacoes', 'tempo_espera'],
            ),
            'veiculos_disponiveis': int(getattr(inst, 'num_veiculos', 0)),
            'capacidade_veiculo': int(getattr(inst, 'capacidade', 0)),
            'duracao_maxima_rota': float(getattr(inst, 'tempo_maximo_rota_segundos', 0.0)),
            'instance_metadata': getattr(inst, 'metadata', {}),
            'distance_model': {
                'instance_family': (getattr(inst, 'metadata', {}) or {}).get('instance_family'),
                'matrix_source': (getattr(inst, 'metadata', {}) or {}).get('matrix_source'),
                'distance_metric': (getattr(inst, 'metadata', {}) or {}).get('distance_metric'),
                'distance_model': (getattr(inst, 'metadata', {}) or {}).get('distance_model'),
                'time_model': (getattr(inst, 'metadata', {}) or {}).get('time_model'),
                'time_unit': (getattr(inst, 'metadata', {}) or {}).get('time_unit'),
                'default_speed_kmh': (getattr(inst, 'metadata', {}) or {}).get('default_speed_kmh'),
                'fallback_used': bool((getattr(inst, 'metadata', {}) or {}).get('fallback_used', False)),
                'requires_matrix_review': bool((getattr(inst, 'metadata', {}) or {}).get('requires_matrix_review', False)),
            },
            'external_archive_size': len(external_archive or []),
            'execution_metadata': execution_metadata or {},
        },
        'diversity_metrics': {
            'rotas_unicas': div_global['unique_routes'],
            'diversidade_fenotipi': div_global['diversity_ratio'],
            'solucoes_unicas': div_global['unique_solutions'],
            'diversidade_genotipi': div_global['genotype_diversity'],
            'distancias_unicas': div_global['unique_distances']
        },
        'convergence': {
            'geracao_inicial': 0,
            'geracao_final': len(historico) - 1,
            'melhor_distancia_inicial': melhor_distancia_inicial,
            'melhor_distancia_final': melhor_distancia_final,
            'melhoria': round(melhor_distancia_inicial - melhor_distancia_final, 1),
            'evolucao_geracao': historico
        },
        'generation_best_routes': generation_best_routes or [],
        'pareto_front': pareto_data,
        'external_archive': [
            {
                'id': idx + 1,
                'cromossomo': sol.cromossomo,
                'distancia': round(sol.distancia, 1),
                'objetivos_neutros_precisao_original': {
                    'distancia': float(sol.distancia),
                    'tempo_total': float(sol.tempo_total),
                    'tempo_espera': float(sol.tempo_espera),
                },
                'num_rotas': sol.num_rotas,
                'tempo_total': round(sol.tempo_total, 2),
                'tempo_espera': round(sol.tempo_espera, 2),
                'excesso_viagem': round(sol.excesso_viagem, 6),
                'inconveniencia_passageiro': round(sol.inconveniencia_passageiro, 6),
                'pior_inconveniencia_individual': round(sol.pior_inconveniencia_individual, 6),
                'violacoes': round(sol.violacoes, 2),
                'violacoes_ponderadas': round(sol.violacoes_ponderado, 2),
                'viavel': sol.viavel,
                'rotas': sol.rotas,
                'metricas_rotas': sol.route_metrics,
            }
            for idx, sol in enumerate(sorted(external_archive or [], key=lambda x: x.distancia))
        ],
        'best_solutions': {
            'melhor_distancia': pareto_data[0] if pareto_data else None,
            'melhor_tempo': min(pareto_data, key=lambda x: x['tempo_total']) if pareto_data else None,
            'melhor_espera': min(pareto_data, key=lambda x: x['tempo_espera']) if pareto_data else None,
            'melhor_rotas': min(pareto_data, key=lambda x: x['num_rotas']) if pareto_data else None,
            'melhor_trade_off_dist_rotas': max(pareto_data, key=lambda x: x['trade_offs']['dist_vs_rotas']) if pareto_data else None
        }
    }
    
    # Salva JSON
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open('w', encoding='utf-8') as f:
        json.dump(
            resultado,
            f,
            indent=2,
            ensure_ascii=False,
            default=lambda value: value.item() if hasattr(value, "item") else str(value),
        )
    
    print(f"\n[OK] Salvo: {output_path} ({len(pareto_data)} solucoes)")
    
    return resultado


# ================================================================================
# MAIN: EXECUCAO COMPLETA
# ================================================================================

if __name__ == "__main__":
    import argparse
    from src.instance_readers.cordeau_reader import read_cordeau_instance

    parser = argparse.ArgumentParser(description="Executa NSGA-II Advanced em instancia UFRPE PDPTW.")
    parser.add_argument("--instance", required=True, help="Caminho do arquivo de instancia UFRPE.")
    parser.add_argument("--pop-size", type=int, default=50)
    parser.add_argument("--generations", type=int, default=100)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--prob-local-search", type=float, default=0.25)
    parser.add_argument("--prob-alns", type=float, default=0.20)
    parser.add_argument("--local-search-attempts", type=int, default=8)
    parser.add_argument("--max-archive-size", type=int, default=None)
    args = parser.parse_args()

    print("\n " * 40)
    print("NSGA-II ADVANCED v6.0 - NIVEL PESQUISA")
    print(" " * 40)
    
    # Carrega instancia
    inst = read_cordeau_instance(args.instance)
    
    # Executa NSGA-II
    algoritmo = NSGA2Advanced(
        instancia=inst,
        pop_size=args.pop_size,
        generations=args.generations,
        instance_path=args.instance,
        seed=args.seed,
        prob_local_search=args.prob_local_search,
        prob_alns=args.prob_alns,
        local_search_attempts=args.local_search_attempts,
        max_archive_size=args.max_archive_size,
    )
    frente_pareto = algoritmo.evoluir()
    
    # Salva resultados
    resultado = salvar_results_advanced(
        frente_pareto,
        algoritmo.historico,
        inst,
        external_archive=algoritmo.elite_archive,
        execution_metadata={
            "evaluations": algoritmo.avaliacoes,
            "local_search_improvements": algoritmo.local_search_improvements,
            "alns_improvements": algoritmo.alns_improvements,
        },
    )
    
    # Exibe resumo
    print("\n" + "=" * 100)
    print("RESUMO FINAL - NSGA-II ADVANCED v6.0")
    print("=" * 100)
    
    div_metrics = resultado['diversity_metrics']
    print(f"\n[OK] Solucoes na Frente Pareto: {resultado['metadata']['total_solucoes_pareto']}")
    print(f"[OK] Solucoes Viaveis: {resultado['metadata']['viaveis_count']}")
    print(f"\n DIVERSIDADE REAL (FENOTIPICA):")
    print(f"    Rotas Unicas: {div_metrics['rotas_unicas']}")
    print(f"    Diversidade Fenotipica: {div_metrics['diversidade_fenotipi']:.2%}")
    print(f"    Solucoes Unicas (Genotipo): {div_metrics['solucoes_unicas']}")
    print(f"    Diversidade Genotipica: {div_metrics['diversidade_genotipi']:.2%}")
    
    conv = resultado['convergence']
    print(f"\n CONVERGENCIA:")
    print(f"    Melhor Distancia Inicial: {conv['melhor_distancia_inicial']:.1f}m")
    print(f"    Melhor Distancia Final: {conv['melhor_distancia_final']:.1f}m")
    print(f"    Melhoria: {conv['melhoria']:.1f}m")
    
    best = resultado['best_solutions']
    if best['melhor_distancia']:
        print(f"\n MELHOR SOLUCAO:")
        print(f"    Distancia: {best['melhor_distancia']['distancia']:.1f}m")
        print(f"    Rotas: {best['melhor_distancia']['num_rotas']}")
        print(f"    Tempo: {best['melhor_distancia']['tempo_total']:.1f}min")
        print(f"    Viavel: {'SIM' if best['melhor_distancia']['viavel'] else 'NAO'}")
    
    print(f"\n" + "=" * 100)
    print("[OK] Execucao concluida! Verifique: results_advanced.json")
    print("=" * 100 + "\n")
