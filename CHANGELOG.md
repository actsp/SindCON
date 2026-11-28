# Changelog

## 1.0.2 - 2026-11-28

- Versionamento de releases preparado para varias publicacoes no mesmo dia.
- Render passa a utilizar o arquivo `VERSION` quando `APP_VERSION` nao estiver definido.
- Relatorios PDF recebem cabecalho centralizado com o icone SindCON.

## 1.0.0 - 2026-07-25

- Projeto padronizado como SindCON.
- Entrada WSGI dedicada para producao com Gunicorn.
- Base Docker revisada para execucao WSGI.
- Base PWA adicionada com `manifest.json` e `service-worker.js`.
- Caminho futuro documentado para empacotamento Android com Capacitor ou TWA.
