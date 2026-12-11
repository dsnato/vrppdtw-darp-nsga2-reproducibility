"""
FunAAes UtilitArias para o Resolvedor VRPPDTW

FunAAes para:
- CAlculos de distAncia (Haversine)
- ConversAo de tempo de viagem
- ValidaAAo de restriAAes
"""

import math
from typing import Tuple


def distancia_haversine(coord1: Tuple[float, float], 
                       coord2: Tuple[float, float]) -> float:
    """
    Calcula a distAncia Haversine entre duas coordenadas geogrAficas.
    
    Args:
        coord1: tupla (latitude, longitude) em graus decimais
        coord2: tupla (latitude, longitude) em graus decimais
    
    Returns:
        DistAncia em metros
    """
    lat1, lon1 = coord1
    lat2, lon2 = coord2
    
    # Convertendo graus para radianos
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    # FA3rmula de Haversine
    a = math.sin(delta_lat / 2) ** 2 + \
        math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    
    # Raio da Terra em metros
    raio_terra = 6371000  # metros
    
    return raio_terra * c


def obter_distancia(instancia, i: int, j: int) -> float:
    """
    ObtAm a distAncia entre dois nA3s na instAncia do problema.
    
    Args:
        instancia: objeto InstanciaVRPPDTW
        i: Andice do nA3 de origem
        j: Andice do nA3 de destino
    
    Returns:
        DistAncia em metros
    """
    return instancia.obter_matriz_distancia()[i][j]


def distancia_para_tempo(distancia: float, velocidade_kmh: float = 40.0) -> float:
    """
    Converte distAncia para tempo de viagem.
    
    Usa velocidade media em km/h. O padrao operacional para instancias
    UFRPE e 40 km/h quando nao houver matriz real de tempos.
    
    Args:
        distancia: DistAncia em metros
        velocidade_kmh: Velocidade media em km/h (padrao: 40 km/h)
    
    Returns:
        Tempo de viagem em minutos
    """
    metros_por_minuto = (velocidade_kmh * 1000.0) / 60.0
    return distancia / metros_por_minuto


def obter_tempo_viagem(instancia, i: int, j: int, velocidade_kmh: float = 40.0) -> float:
    """
    ObtAm o tempo de viagem entre dois nA3s.
    
    Args:
        instancia: objeto InstanciaVRPPDTW
        i: Andice do nA3 de origem
        j: Andice do nA3 de destino
        velocidade_kmh: Velocidade media em km/h (padrao: 40 km/h)
    
    Returns:
        Tempo de viagem em minutos
    """
    matriz_tempo = getattr(instancia, "obter_matriz_tempo", lambda: None)()
    matriz_distancia = getattr(instancia, "obter_matriz_distancia", lambda: None)()
    if matriz_tempo is not None and matriz_tempo is not matriz_distancia:
        return matriz_tempo[i][j]

    distancia = obter_distancia(instancia, i, j)
    metadata = getattr(instancia, "metadata", {}) or {}
    if metadata.get("time_model") == "benchmark_distance_units":
        return distancia
    speed = float(metadata.get("default_speed_kmh", velocidade_kmh))
    return distancia_para_tempo(distancia, speed)


def eh_precedencia_violada(no: int, instancia) -> bool:
    """
    Verifica se um nA3 tem restriAAo de precedAancia nAo atendida.
    
    Para nA3s de entrega, a coleta deve ocorrer antes da entrega.
    
    Args:
        no: Andice do nA3
        instancia: objeto InstanciaVRPPDTW
    
    Returns:
        True se o nA3 A um nA3 de entrega (precedAancia deve ser verificada no decodificador)
    """
    return instancia.eh_entrega(no)


def calcular_violacao_janela_tempo(tempo_chegada: float, 
                                   min_tempo: float, 
                                   max_tempo: float) -> float:
    """
    Calcula a violaAAo de janela de tempo para um tempo de chegada.
    
    ViolaAAo = 0 se dentro da janela
    ViolaAAo = (min_tempo - tempo_chegada) se muito cedo
    ViolaAAo = (tempo_chegada - max_tempo) se muito tarde
    
    Args:
        tempo_chegada: Tempo real de chegada ao nA3
        min_tempo: Tempo mAnimo permitido
        max_tempo: Tempo mAximo permitido
    
    Returns:
        Valor de violaAAo (0 se sem violaAAo)
    """
    if tempo_chegada < min_tempo:
        return min_tempo - tempo_chegada
    elif tempo_chegada > max_tempo:
        return tempo_chegada - max_tempo
    else:
        return 0.0


def arredondar_para_minuto(tempo: float) -> float:
    """Arredonda o tempo para o minuto mais prA3ximo."""
    return round(tempo, 2)
