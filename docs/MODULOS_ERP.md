# Módulos do ERP

1. Painel operacional com KPIs e fila de trabalho.
2. Pendências com prioridade, prazo, origem, categoria e próxima ação.
3. Ocorrências e infrações com unidade, envolvidos, advertências e multas.
4. Manutenções preventivas, corretivas e civis.
5. Demandas administrativas.
6. Compras e suprimentos.
7. Ativos, equipamentos, QR Token e garantias.
8. Fornecedores com especialidade, SLA e avaliação.
9. Base de informações e documentos.
10. Agenda unificada.
11. Kanban integrado e standalone.
12. Relatórios PDF e Excel.
13. API REST/OpenAPI.
14. Automação de planos preventivos.
15. IA/Visão computacional local para triagem de imagens.
16. Auditoria e isolamento multi-condomínio.

## IA e visão computacional

O endpoint `POST /ia/analisar-imagem` executa análise local com OpenCV:
- foco;
- luminosidade;
- densidade de bordas;
- sugestão de risco;
- recomendações de nova captura.

A arquitetura permite substituir o motor por YOLO customizado (`.pt`) sem alterar as telas e o fluxo de OS.
