"""
MATRIZ CAMPUS UFRPE - DADOS REAIS (OpenStreetMap/OSRM)

Fonte: Distâncias reais via OSRM (OpenStreetMap Routing Machine)
Data: 2026-05-17
Unidades: Distância em METROS, Tempo em SEGUNDOS

Nós do Campus (11 centros):
  0: Reitoria (C1) - Centro administrativo
  1: Biblioteca Central (C2)
  2: Medicina Veterinária (C3)
  3: CEAGRI (C4)
  4: Pesca (C5)
  5: Administração (C6)
  6: Biblioteca Setorial (C7)
  7: Portaria da Reitoria (C8) - NOVO
  8: Zootecnia (C9)
  9: CEGOE (C10)
  10: Portaria LAFEPE (C11) - NOVO

MAPEAMENTO PARA INSTÂNCIA V2:
  Depósito (V2-0) = Reitoria (C1-0)
  Pickups V2 (1-6) = Centros C2-C7 (índices 1-6)
  Deliveries V2 (7-12) = Mesmos centros (C2-C7)
  Nota: C8, C9, C10, C11 ficam fora desta instância (13 nós = 1+6+6)
"""

# ======================== MATRIZ CAMPUS (11x11) ========================
# Dados brutos: distância(m) / tempo(s)

DADOS_CAMPUS = {
    'nomes': [
        'Reitoria (C1)',
        'Biblioteca Central (C2)',
        'Medicina Veterinaria (C3)',
        'CEAGRI (C4)',
        'Pesca (C5)',
        'Administracao (C6)',
        'Biblioteca Setorial (C7)',
        'Portaria da Reitoria (C8)',
        'Zootecnia (C9)',
        'CEGOE (C10)',
        'Portaria LAFEPE (C11)',
    ],
    
    # Matriz de distâncias em METROS (11x11)
    'distancia': [
        #  C1     C2     C3     C4     C5     C6     C7     C8     C9    C10    C11
        [0.0,   214.8, 417.7, 839.2, 1070.3,520.7, 589.8, 433.7, 812.8, 372.5, 671.6], # C1: Reitoria
        [652.3, 0.0,   219.7, 641.2, 872.3, 704.3, 391.8, 433.4, 996.4, 556.1, 473.6], # C2: Biblioteca Central
        [800.8, 208.3, 0.0,   446.7, 677.8, 852.8, 257.2, 581.9, 1144.9,704.6, 279.1], # C3: Medicina Veterinária
        [1233.7,641.2, 446.7, 0.0,   231.1, 1285.7,716.9, 1014.8,1577.8,1137.5,167.6], # C4: CEAGRI
        [1464.8,872.3, 677.8, 231.1, 0.0,   1516.8,948.0, 1245.9,1808.9,1368.6,398.7], # C5: Pesca
        [520.8, 704.3, 864.2, 1285.7,1516.8,0.0,   369.6, 301.9, 864.8, 151.8, 1118.1],# C6: Administração
        [474.3, 391.8, 257.2, 716.9, 948.0, 369.6, 0.0,   255.4, 818.3, 215.9, 549.3], # C7: Biblioteca Setorial
        [218.9, 433.4, 593.3, 1014.8,1245.9,301.9, 255.4, 0.0,   594.0, 153.7, 847.2], # C8: Portaria da Reitoria
        [812.9, 996.4, 1156.3,1577.8,1808.9,864.8, 818.3, 594.0, 0.0,   716.6, 1410.2],# C9: Zootecnia
        [372.6, 556.1, 716.0, 1137.5,1368.6,152.7, 215.9, 153.7, 716.6, 0.0,   969.9], # C10: CEGOE
        [1066.1,473.6, 279.1, 167.6, 398.7, 1118.1,549.3, 847.2, 1410.2,969.9, 0.0],   # C11: Portaria LAFEPE
    ],
    
    # Matriz de tempos em SEGUNDOS (calculada de velocidade média ~6.0 m/s)
    'tempo': [
        #  C1   C2   C3   C4   C5   C6   C7   C8   C9  C10  C11
        [0,    36,  70,  140, 178, 87,  98,  72,  135, 62, 112],  # C1: Reitoria
        [109,  0,   37,  107, 145, 117, 65,  72,  166, 93, 79],   # C2: Biblioteca Central
        [134,  35,  0,   74,  113, 142, 43,  97,  191, 117, 47],  # C3: Medicina Veterinária
        [206,  107, 74,  0,   39,  214, 119, 169, 263, 190, 28],  # C4: CEAGRI
        [244,  145, 113, 39,  0,   253, 158, 208, 302, 228, 66],  # C5: Pesca
        [87,   117, 144, 214, 253, 0,   62,  50,  144, 25,  186], # C6: Administração
        [79,   65,  43,  119, 158, 62,  0,   43,  136, 36,  92],  # C7: Biblioteca Setorial
        [36,   72,  99,  169, 208, 50,  43,  0,   99,  26,  141], # C8: Portaria da Reitoria
        [135,  166, 193, 263, 302, 144, 136, 99,  0,   119, 235], # C9: Zootecnia
        [62,   93,  119, 190, 228, 25,  36,  26,  119, 0,   162], # C10: CEGOE
        [178,  79,  47,  28,  66,  186, 92,  141, 235, 162, 0],   # C11: Portaria LAFEPE
    ]
}


# ======================== MATRIZ INSTÂNCIA V2 (13x13) ========================
# Expandida para 13 nós: Depot(1) + Pickups(6) + Deliveries(6)
# Depot = Reitoria (C1, índice 0 do campus)
# Pickups 1-6 = C2-C7 (índices 1-6 do campus)
# Deliveries 7-12 = mesmos C2-C7 (índices 1-6 do campus)

MATRIZ_DISTANCIA_V2 = [
    #    0    1    2    3    4    5    6    7    8    9   10   11   12
    [    0,  215, 418, 839, 1070,521, 474, 215, 418, 839, 1070,521, 474], # 0: Depot (Reitoria/C1)
    [  215,   0,  220, 641, 872, 704, 392, 0,   220, 641, 872, 704, 392], # 1: Pickup C2 / Delivery C2
    [  418,  220,  0,  447, 678, 864, 257, 220, 0,   447, 678, 864, 257], # 2: Pickup C3 / Delivery C3
    [  839,  641, 447,  0,  231, 1286,717, 641, 447, 0,   231, 1286,717], # 3: Pickup C4 / Delivery C4
    [  1070, 872, 678, 231,  0,  1517,948, 872, 678, 231, 0,   1517,948], # 4: Pickup C5 / Delivery C5
    [  521,  704, 864, 1286,1517,0,   370, 704, 864, 1286,1517,0,   370], # 5: Pickup C6 / Delivery C6
    [  474,  392, 257, 717, 948, 370, 0,   392, 257, 717, 948, 370, 0],   # 6: Pickup C7 / Delivery C7
    [  215,  0,   220, 641, 872, 704, 392, 0,   220, 641, 872, 704, 392], # 7: Delivery C2 (= Pickup C2)
    [  418,  220,  0,  447, 678, 864, 257, 220, 0,   447, 678, 864, 257], # 8: Delivery C3 (= Pickup C3)
    [  839,  641, 447,  0,  231, 1286,717, 641, 447, 0,   231, 1286,717], # 9: Delivery C4 (= Pickup C4)
    [  1070, 872, 678, 231,  0,  1517,948, 872, 678, 231, 0,   1517,948], # 10: Delivery C5 (= Pickup C5)
    [  521,  704, 864, 1286,1517,0,   370, 704, 864, 1286,1517,0,   370], # 11: Delivery C6 (= Pickup C6)
    [  474,  392, 257, 717, 948, 370, 0,   392, 257, 717, 948, 370, 0],   # 12: Delivery C7 (= Pickup C7)
]

# Matriz de tempos em SEGUNDOS (convertidos para MINUTOS no código)
MATRIZ_TEMPO_V2_SEGUNDOS = [
    #    0    1    2    3    4    5    6    7    8    9   10   11   12
    [    0,   50,  71,  118, 170, 129, 115, 50,  71,  118, 170, 129, 115], # 0: Depot
    [   49,   0,   33,  80,  132, 121, 77,  0,   33,  80,  132, 121, 77 ], # 1: Pickup/Delivery C2
    [   74,   32,  0,   60,  112, 127, 64,  32,  0,   60,  112, 127, 64 ], # 2: Pickup/Delivery C3
    [  121,   79,  63,  0,   52,  174, 120, 79,  63,  0,   52,  174, 120], # 3: Pickup/Delivery C4
    [  173,  131, 115,  52,  0,   226, 172, 131, 115, 52,  0,   226, 172], # 4: Pickup/Delivery C5
    [  132,  118, 124, 171, 223,  0,   94,  118, 124, 171, 223, 0,   94 ], # 5: Pickup/Delivery C6
    [  115,   77,  64, 120, 172,  94,  0,   77,  64,  120, 172, 94,  0  ], # 6: Pickup/Delivery C7
    [   49,   0,   33,  80,  132, 121, 77,  0,   33,  80,  132, 121, 77 ], # 7: Delivery C2
    [   74,   32,  0,   60,  112, 127, 64,  32,  0,   60,  112, 127, 64 ], # 8: Delivery C3
    [  121,   79,  63,  0,   52,  174, 120, 79,  63,  0,   52,  174, 120], # 9: Delivery C4
    [  173,  131, 115,  52,  0,   226, 172, 131, 115, 52,  0,   226, 172], # 10: Delivery C5
    [  132,  118, 124, 171, 223,  0,   94,  118, 124, 171, 223, 0,   94 ], # 11: Delivery C6
    [  115,   77,  64, 120, 172,  94,  0,   77,  64,  120, 172, 94,  0  ], # 12: Delivery C7
]

# Converter segundos para minutos
MATRIZ_TEMPO_V2_MINUTOS = [
    [round(tempo_seg / 60, 2) for tempo_seg in linha]
    for linha in MATRIZ_TEMPO_V2_SEGUNDOS
]

# Simetrizar tempos para evitar pequenas discrepâncias de arredondamento
for i in range(len(MATRIZ_TEMPO_V2_MINUTOS)):
    for j in range(i + 1, len(MATRIZ_TEMPO_V2_MINUTOS)):
        # Usar média dos dois valores simétricos
        media = round((MATRIZ_TEMPO_V2_MINUTOS[i][j] + MATRIZ_TEMPO_V2_MINUTOS[j][i]) / 2, 2)
        MATRIZ_TEMPO_V2_MINUTOS[i][j] = media
        MATRIZ_TEMPO_V2_MINUTOS[j][i] = media


# ======================== MATRIZES PRONTAS PARA INSTANCIA_V2 ========================

MATRIZ_DISTANCIA = MATRIZ_DISTANCIA_V2
MATRIZ_TEMPO = MATRIZ_TEMPO_V2_MINUTOS


def simetrizar_matrizes():
    """
    Simetriza as matrizes do campus tomando a média dos valores simétricos.
    Necessário quando há assimetrias nos dados de entrada.
    """
    print("\n⚠️  Simetrizando matrizes do campus...")
    
    # Simetrizar distâncias
    for i in range(len(DADOS_CAMPUS['distancia'])):
        for j in range(i + 1, len(DADOS_CAMPUS['distancia'])):
            d_ij = DADOS_CAMPUS['distancia'][i][j]
            d_ji = DADOS_CAMPUS['distancia'][j][i]
            if d_ij != d_ji:
                media = round((d_ij + d_ji) / 2, 1)
                print(f"   Corrigindo: [{i}][{j}] = {d_ij} e [{j}][{i}] = {d_ji} → {media}")
                DADOS_CAMPUS['distancia'][i][j] = media
                DADOS_CAMPUS['distancia'][j][i] = media
    
    # Simetrizar tempos
    for i in range(len(DADOS_CAMPUS['tempo'])):
        for j in range(i + 1, len(DADOS_CAMPUS['tempo'])):
            t_ij = DADOS_CAMPUS['tempo'][i][j]
            t_ji = DADOS_CAMPUS['tempo'][j][i]
            if t_ij != t_ji:
                media = round((t_ij + t_ji) / 2)
                print(f"   Corrigindo: tempo[{i}][{j}] = {t_ij} e tempo[{j}][{i}] = {t_ji} → {media}")
                DADOS_CAMPUS['tempo'][i][j] = media
                DADOS_CAMPUS['tempo'][j][i] = media
    
    print("✅ Simetrização concluída!\n")


def obter_distancia(no_origem: int, no_destino: int) -> float:
    """Retorna distância em metros entre dois nós do campus."""
    if no_origem == no_destino:
        return 0.0
    if 0 <= no_origem < len(DADOS_CAMPUS['distancia']) and 0 <= no_destino < len(DADOS_CAMPUS['distancia']):
        dist = DADOS_CAMPUS['distancia'][no_origem][no_destino]
        if dist == 0 and no_origem != no_destino:
            raise ValueError(f"Distância não preenchida entre nó {no_origem} ({DADOS_CAMPUS['nomes'][no_origem]}) e {no_destino} ({DADOS_CAMPUS['nomes'][no_destino]})")
        return float(dist)
    raise IndexError(f"Nó inválido: {no_origem} ou {no_destino}")


def obter_tempo(no_origem: int, no_destino: int) -> float:
    """Retorna tempo em segundos entre dois nós do campus."""
    if no_origem == no_destino:
        return 0.0
    if 0 <= no_origem < len(DADOS_CAMPUS['tempo']) and 0 <= no_destino < len(DADOS_CAMPUS['tempo']):
        tempo = DADOS_CAMPUS['tempo'][no_origem][no_destino]
        if tempo == 0 and no_origem != no_destino:
            raise ValueError(f"Tempo não preenchido entre nó {no_origem} ({DADOS_CAMPUS['nomes'][no_origem]}) e {no_destino} ({DADOS_CAMPUS['nomes'][no_destino]})")
        return float(tempo)
    raise IndexError(f"Nó inválido: {no_origem} ou {no_destino}")


def validar_matrizes():
    """Valida integridade das matrizes."""
    # Verificar tamanho - Campus agora tem 11 nós
    assert len(DADOS_CAMPUS['distancia']) == 11, "Matriz distância do campus deve ter 11x11"
    assert len(DADOS_CAMPUS['tempo']) == 11, "Matriz tempo do campus deve ter 11x11"
    
    for i, linha in enumerate(DADOS_CAMPUS['distancia']):
        assert len(linha) == 11, f"Linha {i} da matriz distância tem tamanho errado (esperado 11, obtido {len(linha)})"
    
    for i, linha in enumerate(DADOS_CAMPUS['tempo']):
        assert len(linha) == 11, f"Linha {i} da matriz tempo tem tamanho errado (esperado 11, obtido {len(linha)})"
    
    # Verificar diagonal principal (deve ser 0)
    for i in range(11):
        assert DADOS_CAMPUS['distancia'][i][i] == 0, f"Diagonal distância[{i}][{i}] deve ser 0"
        assert DADOS_CAMPUS['tempo'][i][i] == 0, f"Diagonal tempo[{i}][{i}] deve ser 0"
    
    # Verificar simetria
    for i in range(11):
        for j in range(11):
            if i != j:
                assert DADOS_CAMPUS['distancia'][i][j] == DADOS_CAMPUS['distancia'][j][i], \
                    f"Distância não simétrica: [{i}][{j}]={DADOS_CAMPUS['distancia'][i][j]} != [{j}][{i}]={DADOS_CAMPUS['distancia'][j][i]}"
                assert DADOS_CAMPUS['tempo'][i][j] == DADOS_CAMPUS['tempo'][j][i], \
                    f"Tempo não simétrico: [{i}][{j}]={DADOS_CAMPUS['tempo'][i][j]} != [{j}][{i}]={DADOS_CAMPUS['tempo'][j][i]}"
    
    print("✅ Matrizes do Campus validadas com sucesso!")
    print(f"   - Tamanho: 11x11 nós")
    print(f"   - Nós: C1 (Reitoria) até C11 (Portaria LAFEPE)")
    print(f"   - Distâncias: em metros")
    print(f"   - Tempos: em segundos")
    print(f"   - Simetria: verificada ✓")
    
    # Validar instância V2 se ela existir
    try:
        assert len(MATRIZ_DISTANCIA) == 13, "Matriz distância V2 deve ter 13x13"
        assert len(MATRIZ_TEMPO) == 13, "Matriz tempo V2 deve ter 13x13"
        for i in range(13):
            assert len(MATRIZ_DISTANCIA[i]) == 13, f"Linha {i} matriz distância V2 tem tamanho errado"
            assert len(MATRIZ_TEMPO[i]) == 13, f"Linha {i} matriz tempo V2 tem tamanho errado"
        print("✅ Matriz Instância V2 validada com sucesso!")
        print(f"   - Tamanho: 13x13 nós")
        print(f"   - Depot (nó 0): Reitoria")
        print(f"   - Pickups (nós 1-6): Centros C2-C7")
        print(f"   - Deliveries (nós 7-12): Mesmos centros C2-C7")
    except (NameError, AssertionError) as e:
        print(f"⚠️  Instância V2 não disponível ou inválida: {e}")


def mostrar_resumo():
    """Mostra resumo das matrizes."""
    print("\n" + "="*80)
    print("RESUMO: MATRIZ CAMPUS UFRPE - DADOS REAIS OSRM (11 NÓS)")
    print("="*80 + "\n")
    
    print("Mapeamento de Nós do Campus:")
    print("  0: C1 - Reitoria (Depot)")
    print("  1: C2 - Biblioteca Central")
    print("  2: C3 - Medicina Veterinária")
    print("  3: C4 - CEAGRI")
    print("  4: C5 - Pesca")
    print("  5: C6 - Administração")
    print("  6: C7 - Biblioteca Setorial")
    print("  7: C8 - Portaria da Reitoria (NOVO)")
    print("  8: C9 - Zootecnia")
    print("  9: C10 - CEGOE (NOVO)")
    print("  10: C11 - Portaria LAFEPE (NOVO)")
    
    print("\nExemplos de Distâncias (em metros):")
    print(f"  C1 → C2 (Reitoria → Biblioteca Central): {DADOS_CAMPUS['distancia'][0][1]:.1f} m")
    print(f"  C1 → C8 (Reitoria → Portaria Reitoria): {DADOS_CAMPUS['distancia'][0][7]:.1f} m")
    print(f"  C4 → C11 (CEAGRI → Portaria LAFEPE): {DADOS_CAMPUS['distancia'][3][10]:.1f} m")
    print(f"  C6 → C10 (Administração → CEGOE): {DADOS_CAMPUS['distancia'][5][9]:.1f} m")
    
    print("\nExemplos de Tempos (em segundos):")
    print(f"  C1 → C2: {DADOS_CAMPUS['tempo'][0][1]} s")
    print(f"  C1 → C8: {DADOS_CAMPUS['tempo'][0][7]} s")
    print(f"  C4 → C11: {DADOS_CAMPUS['tempo'][3][10]} s")
    print(f"  C6 → C10: {DADOS_CAMPUS['tempo'][5][9]} s")
    
    print("\nEstatísticas da Matriz Campus (11x11):")
    
    # Distância média (excluindo diagonal)
    dists = [DADOS_CAMPUS['distancia'][i][j] for i in range(11) for j in range(11) if i != j]
    print(f"  Distância média entre nós: {sum(dists)/len(dists):.1f} m")
    print(f"  Distância mínima: {min(dists):.1f} m")
    print(f"  Distância máxima: {max(dists):.1f} m")
    
    # Tempo médio (excluindo diagonal)
    tempos = [DADOS_CAMPUS['tempo'][i][j] for i in range(11) for j in range(11) if i != j]
    print(f"  Tempo médio entre nós: {sum(tempos)/len(tempos):.1f} s")
    print(f"  Tempo mínimo: {min(tempos):.1f} s")
    print(f"  Tempo máximo: {max(tempos):.1f} s")
    
    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    print("Inicializando matriz do campus com 11 nós...")
    simetrizar_matrizes()
    print("\nValidando matrizes...")
    validar_matrizes()
    mostrar_resumo()
