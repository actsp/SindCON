# Migracao do modulo Manutencoes Kanban

O pacote cria as tabelas:

- `work_orders`
- `maintenance_movements`

Com Flask-Migrate/Alembic:

```powershell
flask --app app.py db migrate -m "maintenance kanban module"
flask --app app.py db upgrade
```

Para prototipo local, o exemplo utiliza `db.create_all()`.
