# Exemplo de teste do semaforo operacional

Data de referencia: **30/11/2026**

| Titulo | Data programada | Prazo limite | Proxima manutencao preventiva | Antecedencia | Criticidade | Status da Acao | Status | Acao esperada |
|---|---|---|---|---:|---|---|---|---|
| Bomba de incendio vencida | 25/11/2026 | 27/11/2026 | 27/11/2026 | 15 dias | <span style="color:#dc3545"><strong>Critica</strong></span> | <span style="color:#c62828"><strong>Vermelho</strong></span> | Aberta | Agir e mitigar |
| Elevador principal | 28/11/2026 | 30/11/2026 | 30/11/2026 | 15 dias | <span style="color:#ff7a00"><strong>Alta</strong></span> | <span style="color:#c56a00"><strong>Laranja</strong></span> | Aberta | Planejar e comprar |
| Gerador do condominio | 03/12/2026 | 05/12/2026 | 05/12/2026 | 15 dias | <span style="color:#dc3545"><strong>Critica</strong></span> | <span style="color:#c56a00"><strong>Laranja</strong></span> | Aberta | Planejar e comprar |
| Limpeza de ralos | 03/12/2026 | 05/12/2026 | 05/12/2026 | 7 dias | <span style="color:#4caf50"><strong>Baixa</strong></span> | <span style="color:#c56a00"><strong>Laranja</strong></span> | Aberta | Planejar e comprar |
| Inspecao de CFTV | 20/12/2026 | 22/12/2026 | 22/12/2026 | 15 dias | <span style="color:#6f42c1"><strong>Media</strong></span> | <span style="color:#16803c"><strong>Verde</strong></span> | Aberta | Monitorar |
| Pintura da garagem | 15/01/2027 | 17/01/2027 | 15/01/2027 | 15 dias | <span style="color:#4caf50"><strong>Baixa</strong></span> | <span style="color:#16803c"><strong>Verde</strong></span> | Aberta | Monitorar |
| Manutencao sem programacao | Em branco | Em branco | Em branco | 15 dias | <span style="color:#ff7a00"><strong>Alta</strong></span> | <span style="color:#64748b"><strong>Cinza</strong></span> | Aberta | Definir prazo |
| Recarga de extintores concluida | 27/11/2026 | 27/11/2026 | 27/11/2026 | 30 dias | <span style="color:#dc3545"><strong>Critica</strong></span> | <span style="color:#64748b"><strong>Cinza</strong></span> | Concluida | Encerrada |
| Lubrificacao de portao cancelada | 30/11/2026 | 30/11/2026 | 30/11/2026 | 7 dias | <span style="color:#4caf50"><strong>Baixa</strong></span> | <span style="color:#64748b"><strong>Cinza</strong></span> | Cancelada | Encerrada |
| Subestacao eletrica | 20/12/2026 | 22/12/2026 | 22/12/2026 | 45 dias | <span style="color:#dc3545"><strong>Critica</strong></span> | <span style="color:#c56a00"><strong>Laranja</strong></span> | Aberta | Planejar e comprar |

## Legenda de criticidade

- <span style="color:#4caf50"><strong>Baixa</strong></span>
- <span style="color:#6f42c1"><strong>Media</strong></span>
- <span style="color:#ff7a00"><strong>Alta</strong></span>
- <span style="color:#dc3545"><strong>Critica</strong></span>

## Legenda do status da acao

- <span style="color:#16803c"><strong>Verde:</strong></span> monitorar.
- <span style="color:#c56a00"><strong>Laranja:</strong></span> planejar e comprar.
- <span style="color:#c62828"><strong>Vermelho:</strong></span> agir e mitigar.
- <span style="color:#64748b"><strong>Cinza:</strong></span> sem prazo ou encerrada.

## Filtros combinados

- `Vermelho` + `Critica`: bomba de incendio vencida.
- `Laranja` + `Critica`: gerador e subestacao eletrica.
- `Verde` + `Baixa`: pintura da garagem.
- `Sem prazo` + `Alta`: manutencao sem programacao.
- `Encerradas`: registros concluidos ou cancelados.
