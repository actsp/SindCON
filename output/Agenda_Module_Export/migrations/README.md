# Migracao do modulo Agenda

Se o projeto destino usa Flask-Migrate/Alembic, importe e registre o model `AgendaEvent` antes de gerar a migration.

Comandos sugeridos:

```powershell
flask --app app.py db migrate -m "agenda module"
flask --app app.py db upgrade
```

Tabela esperada:

```text
agenda_events
├── id
├── condominium_id
├── title
├── event_type
├── start_at
├── end_at
├── location
├── description
├── created_at
└── updated_at
```
