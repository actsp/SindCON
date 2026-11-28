# Migracao do modulo Compras

Se usar Flask-Migrate:

```powershell
flask --app app.py db migrate -m "purchase module"
flask --app app.py db upgrade
```

Tabela principal:

```text
purchase_items
├── id
├── condominium_id
├── title
├── description
├── priority
├── status
├── previous_status
├── category
├── due_date
├── estimated_value
├── selected_fund
├── kanban_position
├── created_at
└── updated_at
```
