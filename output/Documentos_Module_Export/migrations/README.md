# Migracao do modulo Documentos

Com Flask-Migrate/Alembic no projeto destino:

```powershell
flask --app app.py db migrate -m "documents module"
flask --app app.py db upgrade
```

Tabela criada/usada:

```text
managed_documents
```

Campos principais:

- `traceability_id`
- `filename`
- `stored_path`
- `thumbnail_path`
- `document_type`
- `mime_type`
- `sha256`
- `size_bytes`
- `page_count`
- `title`
- `description`
- `storage_location`
- `tags`
- `indexed_at`
- `last_viewed_at`
- `condominium_id`
- `uploaded_by_id`
- `created_at`
- `updated_at`
