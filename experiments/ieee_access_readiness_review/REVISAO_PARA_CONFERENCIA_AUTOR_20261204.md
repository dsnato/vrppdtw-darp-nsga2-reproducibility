# Ablação: decisões para conferência do autor

Estado: proposta de trabalho, não protocolo congelado, não registro independente e não autorização de campanha. Não presumir aprovação de Péricles. Os pilotos foram exploratórios.

## Desenho recomendado

- 6 instâncias × 30 seeds × (4 células fatoriais + controle aleatório) = 900 rodadas. Controles adicionais de violação não entram automaticamente; sua inclusão é uma decisão secundária prévia. Trinta seeds não garante poder.
- Comparar Pareto e dominância por restrições dentro do mesmo vetor de seleção; 2D e 5D também diferem nos objetivos e não isolam apenas a regra. Verificar configuração real, desativação PPDD e orçamento de 1.000 incrementos/candidatos registrados. Cache geral fatorial não é medido e igualdade de contadores não implica mesmo custo.
- Desfecho candidato: hipervolume 3D de candidatos viáveis registrados (distância, tempo, espera), referências 50% e 20% escolhidas com dados exploratórios e fixadas antes de novos dados. Relatar eixos separadamente e distinguir arquivo avaliado da frente final. Esse espaço comum não é universalmente neutro.
- Doze contrastes por instância e dimensão, Wilcoxon pareado bicaudal e Holm em uma família; descrever zeros, empates, pares, efeito e distribuição. O teste e suas condições ainda precisam de conferência da implementação. População 20 e orçamento candidato não são comprovadamente ótimos.

## Decisão de sensibilidade a validar

Se a referência primária for válida e apenas a secundária falhar, há ao menos duas políticas possíveis que devem ser definidas **antes** de observar dados confirmatórios:

1. **Mais conservadora (proposta atual):** bloquear a conclusão inferencial planejada da família inteira; manter a primária como descrição e declarar a falha.
2. **Separar desfecho e robustez:** preservar inferência primária caso seus critérios e os demais requisitos estejam satisfeitos, mas declarar a sensibilidade não avaliável e não alegar robustez. Isso muda a interpretação e deve ser revisado estatisticamente e registrado antes da coleta.

Nenhuma das duas é imposta automaticamente pela matemática. Não preencher zero, cortar pontos ou mudar referência em função do resultado observado.

## Portas operacionais concretas

1. O protocolo considera timeout candidato de **1.800 s**. Os wrappers experimentais fatorial e aleatório foram posteriormente ajustados para aceitar esse limite; testes curtos e um bloco mínimo com esse valor configurado passaram. Isso não testa a passagem efetiva de 30 minutos nem estabelece que o limite seja adequado para a campanha. Os hashes dos controladores mudaram: usar protocolos novos e verificar contenção, logs e ambiente antes da coleta.
2. Fixar antecipadamente causas técnicas e limite de repetições desde o início; timeout, ausência de viáveis, falhas de auditoria e orçamento incompleto são estados distintos, sem selecionar tentativa pelo resultado. A retomada não é checkpoint.
3. Definir ordem das rodadas, carga/concorrência e escopos de relógio externo, CPU, tempo interno e auditoria; não prometer comparação de tempo sob escopos diferentes.
4. Gerar manifesto-mestre e protocolos individuais com hashes das fontes efetivas, instâncias, referências e dependências e registrar ambiente. O inventário local de 44 arquivos e o snapshot de 46 são exploratórios e de cobertura parcial.
5. Os dois wrappers foram exercitados juntos em bloco pequeno (10 avaliações/método). Uma instância e seed não provam segurança em escala, ausência de TOCTOU ou de processos externos ao Job; reservas podem ficar parciais. As auditorias cobrem representantes, não todos os cromossomos.
6. Preservar protocolo e hashes antes da coleta. Backup local/Drive editável não é pré-registro independente. Escolha de registro temporal ou envio a terceiro é medida de rigor proposta, não requisito formal universal; qualquer compartilhamento externo depende de autorização explícita. Se não ocorrer, não alegar pré-registro independente.

Fontes: `DECISOES_PROTOCOLO_NUCLEO_900_PROPOSTAS_20261204.md`, `FECHAMENTO_MINIMO_ABLACAO_20261204.md`, `bloco_manifesto_comum_20261204/RESULTADO.md`, `experimental_job_claimed_controller.py` e `experimental_random_master_job_20261204.py`.
