from secrets import token_urlsafe
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db
from .timezone import local_now

class TimestampMixin:
    created_at = db.Column(db.DateTime, default=local_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=local_now, onupdate=local_now, nullable=False)

class TenantMixin:
    condominium_id = db.Column(db.Integer, db.ForeignKey("condominiums.id"), nullable=False, index=True)

class Condominium(TimestampMixin, db.Model):
    __tablename__ = "condominiums"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    cnpj = db.Column(db.String(18), unique=True)
    address = db.Column(db.String(255))
    active = db.Column(db.Boolean, default=True, nullable=False)

class User(UserMixin, TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(30))
    role = db.Column(db.String(30), default="morador", nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    condominium = db.relationship("Condominium", backref="users")
    def set_password(self, value): self.password_hash = generate_password_hash(value)
    def check_password(self, value): return check_password_hash(self.password_hash, value)
    @property
    def is_active(self): return self.active

class Location(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "locations"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255))
    condominium = db.relationship("Condominium", backref="locations")

class Unit(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "units"
    id = db.Column(db.Integer, primary_key=True)
    tower = db.Column(db.String(50))
    number = db.Column(db.String(30), nullable=False)
    resident_name = db.Column(db.String(120))
    resident_email = db.Column(db.String(160))
    resident_phone = db.Column(db.String(30))

class Asset(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "assets"
    id = db.Column(db.Integer, primary_key=True)
    location_id = db.Column(db.Integer, db.ForeignKey("locations.id"))
    name = db.Column(db.String(140), nullable=False)
    category = db.Column(db.String(80))
    serial_number = db.Column(db.String(100))
    manufacturer = db.Column(db.String(100))
    warranty_end = db.Column(db.Date)
    next_maintenance_date = db.Column(db.Date)
    qr_token = db.Column(db.String(80), unique=True)
    active = db.Column(db.Boolean, default=True)
    location = db.relationship("Location", backref="assets")

class Supplier(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "suppliers"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    document = db.Column(db.String(30))
    email = db.Column(db.String(160))
    phone = db.Column(db.String(30))
    specialty = db.Column(db.String(120))
    rating = db.Column(db.Numeric(3,2), default=0)
    sla_hours = db.Column(db.Integer, default=24)
    active = db.Column(db.Boolean, default=True)

class ThirdPartyWorker(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "third_party_workers"
    id = db.Column(db.Integer, primary_key=True)
    worker_code = db.Column(db.String(60), index=True)
    provider_name = db.Column(db.String(160), nullable=False)
    cpf = db.Column(db.String(20), index=True)
    email = db.Column(db.String(160), index=True)
    entry_time = db.Column(db.Time)
    exit_time = db.Column(db.Time)
    service_type = db.Column(db.String(40), nullable=False, default="Outros", index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"))
    observation = db.Column(db.Text)
    ferias = db.Column(db.Boolean, default=False, nullable=False)
    works_monday = db.Column(db.Boolean, default=False, nullable=False)
    works_tuesday = db.Column(db.Boolean, default=False, nullable=False)
    works_wednesday = db.Column(db.Boolean, default=False, nullable=False)
    works_thursday = db.Column(db.Boolean, default=False, nullable=False)
    works_friday = db.Column(db.Boolean, default=False, nullable=False)
    works_saturday = db.Column(db.Boolean, default=False, nullable=False)
    works_sunday = db.Column(db.Boolean, default=False, nullable=False)
    supplier = db.relationship("Supplier")

class ThirdPartyCheckIn(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "third_party_checkins"
    id = db.Column(db.Integer, primary_key=True)
    worker_id = db.Column(db.Integer, db.ForeignKey("third_party_workers.id"), nullable=False, index=True)
    check_in = db.Column(db.DateTime, nullable=False, index=True)
    check_out = db.Column(db.DateTime, index=True)
    source = db.Column(db.String(40), default="CheckIn_SindCON", nullable=False)
    observation = db.Column(db.Text)
    worker = db.relationship("ThirdPartyWorker")

class FacialGuest(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "facial_guests"
    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(36), nullable=False, unique=True, index=True)
    worker_id = db.Column(db.Integer, db.ForeignKey("third_party_workers.id"), index=True)
    name = db.Column(db.String(160), nullable=False)
    email = db.Column(db.String(160), nullable=False, index=True)
    cpf = db.Column(db.String(20), nullable=False, index=True)
    photo_protected = db.Column(db.Text, nullable=False)
    consent_accepted = db.Column(db.Boolean, default=False, nullable=False)
    consent_version = db.Column(db.String(30), default="LGPD-FACIAL-1.0", nullable=False)
    consent_ip_address = db.Column(db.String(64))
    consent_user_agent = db.Column(db.String(255))
    active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    deleted_at = db.Column(db.DateTime)
    worker = db.relationship("ThirdPartyWorker")

class FacialAccessLog(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "facial_access_logs"
    id = db.Column(db.Integer, primary_key=True)
    facial_guest_id = db.Column(db.Integer, db.ForeignKey("facial_guests.id"), index=True)
    status = db.Column(db.String(40), nullable=False, index=True)
    confidence = db.Column(db.Numeric(7, 4), default=0)
    source = db.Column(db.String(60), default="facial", nullable=False)
    ip_address = db.Column(db.String(64))
    user_agent = db.Column(db.String(255))
    guest = db.relationship("FacialGuest")

class WasteRecord(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "waste_records"
    id = db.Column(db.Integer, primary_key=True)
    description = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    purpose_origin = db.Column(db.String(180))
    history = db.Column(db.Text)
    condominium = db.relationship("Condominium")

class WasteCircularTransfer(TimestampMixin, db.Model):
    __tablename__ = "waste_circular_transfers"
    id = db.Column(db.Integer, primary_key=True)
    source_record_id = db.Column(db.Integer, db.ForeignKey("waste_records.id"), nullable=False, index=True)
    source_condominium_id = db.Column(db.Integer, db.ForeignKey("condominiums.id"), nullable=False, index=True)
    destination_condominium_id = db.Column(db.Integer, db.ForeignKey("condominiums.id"), nullable=False, index=True)
    description = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    purpose_destination = db.Column(db.String(180))
    transfer_date = db.Column(db.Date, nullable=False, index=True)
    transfer_time = db.Column(db.Time, nullable=False)
    source_quantity_before = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    source_quantity_after = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    status = db.Column(db.String(30), default="confirmado", nullable=False, index=True)
    history = db.Column(db.Text)
    source_record = db.relationship("WasteRecord")
    source_condominium = db.relationship("Condominium", foreign_keys=[source_condominium_id])
    destination_condominium = db.relationship("Condominium", foreign_keys=[destination_condominium_id])

class Attachment(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "attachments"
    id = db.Column(db.Integer, primary_key=True)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255))
    mime_type = db.Column(db.String(100))
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    uploaded_by = db.relationship("User")

class WorkOrder(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "work_orders"
    id = db.Column(db.Integer, primary_key=True)
    location_id = db.Column(db.Integer, db.ForeignKey("locations.id"), nullable=True)
    location_name = db.Column(db.String(160))
    asset_id = db.Column(db.Integer, db.ForeignKey("assets.id"))
    asset_name = db.Column(db.String(160))
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    assigned_to_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    responsible_name = db.Column(db.String(160))
    responsible_type = db.Column(db.String(40), default="nao_atribuido", nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"))
    supplier_name = db.Column(db.String(160))
    title = db.Column(db.String(160), nullable=False)
    service_type = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(40), default="corretiva")
    description = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(20), default="media", nullable=False)
    status = db.Column(db.String(30), default="aberta", nullable=False, index=True)
    kanban_column_id = db.Column(db.String(40), default="aberta", nullable=False, index=True)
    kanban_position = db.Column(db.Integer, default=0, nullable=False)
    version = db.Column(db.Integer, default=1, nullable=False)
    scheduled_date = db.Column(db.Date)
    due_date = db.Column(db.Date)
    next_maintenance_date = db.Column(db.Date, index=True)
    maintenance_criticality = db.Column(db.String(20), default="media", nullable=False)
    alert_advance_days = db.Column(db.Integer, default=15, nullable=False)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    estimated_cost = db.Column(db.Numeric(12,2))
    actual_cost = db.Column(db.Numeric(12,2))
    material_status = db.Column(db.String(50))
    execution_notes = db.Column(db.Text)
    requires_purchase = db.Column(db.Boolean, default=False)
    is_recurring = db.Column(db.Boolean, default=False, nullable=False)
    is_scheduled = db.Column(db.Boolean, default=False, nullable=False)
    cover_image = db.Column(db.String(255))
    ai_analysis = db.Column(db.JSON)
    location = db.relationship("Location")
    asset = db.relationship("Asset")
    author = db.relationship("User", foreign_keys=[author_id])
    assigned_to = db.relationship("User", foreign_keys=[assigned_to_id])
    supplier = db.relationship("Supplier")
    comments = db.relationship("WorkOrderComment", backref="work_order", cascade="all, delete-orphan", order_by="WorkOrderComment.created_at")
    history = db.relationship("WorkOrderHistory", backref="work_order", cascade="all, delete-orphan", order_by="WorkOrderHistory.created_at")
    movements = db.relationship("MaintenanceMovement", backref="maintenance", cascade="all, delete-orphan", order_by="MaintenanceMovement.created_at")
    resources = db.relationship("MaintenanceResource", backref="work_order", cascade="all, delete-orphan", order_by="MaintenanceResource.created_at")
    evidences = db.relationship("MaintenanceEvidence", backref="work_order", cascade="all, delete-orphan", order_by="MaintenanceEvidence.created_at")


class MaintenanceResource(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "maintenance_resources"
    id = db.Column(db.Integer, primary_key=True)
    work_order_id = db.Column(db.Integer, db.ForeignKey("work_orders.id"), nullable=False, index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    resource_type = db.Column(db.String(30), nullable=False, default="compra")
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(30), nullable=False, default="planejado")
    quantity = db.Column(db.Numeric(12, 3), default=1)
    unit_cost = db.Column(db.Numeric(12, 2))
    total_cost = db.Column(db.Numeric(12, 2))
    requested_at = db.Column(db.DateTime, default=local_now)
    received_at = db.Column(db.DateTime)
    supplier = db.relationship("Supplier")
    created_by = db.relationship("User", foreign_keys=[created_by_id])


class MaintenanceEvidence(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "maintenance_evidences"
    id = db.Column(db.Integer, primary_key=True)
    work_order_id = db.Column(db.Integer, db.ForeignKey("work_orders.id"), nullable=False, index=True)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    managed_document_id = db.Column(db.Integer, db.ForeignKey("managed_documents.id"), index=True)
    evidence_type = db.Column(db.String(30), nullable=False, default="documento")
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text)
    file_path = db.Column(db.String(255))
    original_name = db.Column(db.String(255))
    mime_type = db.Column(db.String(120))
    reference_date = db.Column(db.Date)
    uploaded_by = db.relationship("User", foreign_keys=[uploaded_by_id])
    managed_document = db.relationship("ManagedDocument")

class WorkOrderComment(TimestampMixin, db.Model):
    __tablename__ = "work_order_comments"
    id = db.Column(db.Integer, primary_key=True)
    work_order_id = db.Column(db.Integer, db.ForeignKey("work_orders.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message = db.Column(db.Text, nullable=False)
    image_path = db.Column(db.String(255))
    user = db.relationship("User")

class WorkOrderHistory(db.Model):
    __tablename__ = "work_order_history"
    id = db.Column(db.Integer, primary_key=True)
    work_order_id = db.Column(db.Integer, db.ForeignKey("work_orders.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    event = db.Column(db.String(120), nullable=False)
    old_value = db.Column(db.String(120))
    new_value = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, default=local_now, nullable=False)
    user = db.relationship("User")

class MaintenanceMovement(db.Model):
    __tablename__ = "maintenance_movements"
    id = db.Column(db.Integer, primary_key=True)
    maintenance_id = db.Column(db.Integer, db.ForeignKey("work_orders.id"), nullable=False, index=True)
    condominium_id = db.Column(db.Integer, db.ForeignKey("condominiums.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    from_status = db.Column(db.String(40))
    to_status = db.Column(db.String(40), nullable=False)
    from_column_id = db.Column(db.String(40))
    to_column_id = db.Column(db.String(40), nullable=False)
    from_position = db.Column(db.Integer)
    to_position = db.Column(db.Integer, nullable=False)
    version = db.Column(db.Integer, nullable=False)
    source = db.Column(db.String(30), default="api", nullable=False)
    note = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=local_now, nullable=False, index=True)
    user = db.relationship("User")

class PreventivePlan(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "preventive_plans"
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("assets.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    frequency_days = db.Column(db.Integer, nullable=False, default=30)
    last_execution = db.Column(db.Date)
    next_execution = db.Column(db.Date, nullable=False)
    checklist = db.Column(db.Text)
    auto_create_order = db.Column(db.Boolean, default=True)
    active = db.Column(db.Boolean, default=True)
    asset = db.relationship("Asset")

class GenericTask(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "generic_tasks"
    id = db.Column(db.Integer, primary_key=True)
    module = db.Column(db.String(40), nullable=False, index=True) # pendencia|demanda|compra
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text)
    priority = db.Column(db.String(20), default="media")
    status = db.Column(db.String(40), default="aberta")
    origin = db.Column(db.String(120))
    category = db.Column(db.String(120))
    due_date = db.Column(db.Date)
    next_action = db.Column(db.String(255))
    estimated_value = db.Column(db.Numeric(12,2))
    selected_fund = db.Column(db.String(120))
    previous_status = db.Column(db.String(40))
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"))
    assigned_to_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    supplier = db.relationship("Supplier")
    assigned_to = db.relationship("User")

class PurchaseQuoteCache(TenantMixin, db.Model):
    __tablename__ = "purchase_quote_cache"
    __table_args__ = (db.UniqueConstraint("condominium_id", "query_key", name="uq_purchase_quote_cache_tenant_query"),)
    id = db.Column(db.Integer, primary_key=True)
    query_key = db.Column(db.String(255), nullable=False)
    query_title = db.Column(db.String(180), nullable=False)
    payload = db.Column(db.Text, nullable=False)
    fetched_at = db.Column(db.DateTime, nullable=False, default=local_now)
    expires_at = db.Column(db.DateTime, nullable=False)
    last_error = db.Column(db.Text)

class Incident(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "incidents"
    id = db.Column(db.Integer, primary_key=True)
    incident_type = db.Column(db.String(80), nullable=False)
    status = db.Column(db.String(40), default="aberta")
    priority = db.Column(db.String(20), default="media", nullable=False)
    occurred_date = db.Column(db.Date, nullable=False)
    occurred_time = db.Column(db.Time)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(140))
    unit = db.Column(db.String(50))
    resident = db.Column(db.String(120))
    visitor_provider = db.Column(db.String(160))
    verbal_warning = db.Column(db.Boolean, default=False)
    written_warning = db.Column(db.Boolean, default=False)
    fine = db.Column(db.Boolean, default=False)
    internal_notes = db.Column(db.Text)

class KnowledgeBase(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "knowledge_base"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(100))
    content = db.Column(db.Text)
    file_path = db.Column(db.String(255))
    version = db.Column(db.String(30), default="1.0")
    active = db.Column(db.Boolean, default=True)

class ManagedDocument(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "managed_documents"
    id = db.Column(db.Integer, primary_key=True)
    traceability_id = db.Column(db.String(40), nullable=False, unique=True, index=True)
    filename = db.Column(db.String(255), nullable=False, index=True)
    original_name = db.Column(db.String(255))
    original_path = db.Column(db.Text)
    stored_path = db.Column(db.Text, nullable=False)
    thumbnail_path = db.Column(db.Text)
    extension = db.Column(db.String(20), nullable=False, index=True)
    document_type = db.Column(db.String(40), default="documento", nullable=False, index=True)
    mime_type = db.Column(db.String(120), nullable=False)
    sha256 = db.Column(db.String(64), nullable=False, index=True)
    size_bytes = db.Column(db.Integer, nullable=False, default=0)
    page_count = db.Column(db.Integer)
    title = db.Column(db.String(255), nullable=False, index=True)
    description = db.Column(db.Text)
    storage_location = db.Column(db.String(255), index=True)
    tags = db.Column(db.String(600), index=True)
    indexed_at = db.Column(db.DateTime)
    last_viewed_at = db.Column(db.DateTime)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    uploaded_by = db.relationship("User")

    @property
    def display_name(self):
        return self.title or self.filename

    @property
    def size_label(self):
        value = float(self.size_bytes or 0)
        for unit in ("B", "KB", "MB", "GB"):
            if value < 1024 or unit == "GB":
                return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} {unit}"
            value /= 1024
        return f"{value:.1f} GB"

class CalendarEvent(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "calendar_events"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    event_type = db.Column(db.String(60), default="geral")
    start_at = db.Column(db.DateTime, nullable=False)
    end_at = db.Column(db.DateTime)
    location = db.Column(db.String(140))
    description = db.Column(db.Text)
    related_type = db.Column(db.String(40))
    related_id = db.Column(db.Integer)

class AutomationRule(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "automation_rules"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    trigger_event = db.Column(db.String(80), nullable=False)
    condition_json = db.Column(db.JSON, default=dict)
    action_type = db.Column(db.String(80), nullable=False)
    action_json = db.Column(db.JSON, default=dict)
    active = db.Column(db.Boolean, default=True)
    last_run_at = db.Column(db.DateTime)

class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    condominium_id = db.Column(db.Integer, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(100), nullable=False)
    module = db.Column(db.String(80), index=True)
    entity_type = db.Column(db.String(50))
    entity_id = db.Column(db.Integer)
    record_label = db.Column(db.String(180))
    ip_address = db.Column(db.String(64))
    user_agent = db.Column(db.String(255))
    method = db.Column(db.String(10))
    path = db.Column(db.String(500))
    details = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=local_now, nullable=False)
    user = db.relationship("User")

class LoginHistory(db.Model):
    __tablename__ = "login_history"
    id = db.Column(db.Integer, primary_key=True)
    condominium_id = db.Column(db.Integer, db.ForeignKey("condominiums.id"), index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    email = db.Column(db.String(160), nullable=False, index=True)
    success = db.Column(db.Boolean, default=False, nullable=False, index=True)
    ip_address = db.Column(db.String(64))
    user_agent = db.Column(db.String(255))
    failure_reason = db.Column(db.String(160))
    created_at = db.Column(db.DateTime, default=local_now, nullable=False, index=True)
    user = db.relationship("User")
    condominium = db.relationship("Condominium")

class ApiToken(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "api_tokens"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    token_hash = db.Column(db.String(255), nullable=False, unique=True, index=True)
    scopes = db.Column(db.JSON, default=list, nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    last_used_at = db.Column(db.DateTime)
    expires_at = db.Column(db.DateTime)
    user = db.relationship("User")

    @staticmethod
    def generate_secret():
        return f"amn_{token_urlsafe(32)}"

    def set_token(self, raw_token):
        self.token_hash = generate_password_hash(raw_token)

    def check_token(self, raw_token):
        return check_password_hash(self.token_hash, raw_token)

class WebhookSubscription(TimestampMixin, TenantMixin, db.Model):
    __tablename__ = "webhook_subscriptions"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    target_url = db.Column(db.String(500), nullable=False)
    events = db.Column(db.JSON, default=list, nullable=False)
    secret = db.Column(db.String(160))
    active = db.Column(db.Boolean, default=True, nullable=False)
    last_delivery_at = db.Column(db.DateTime)
    last_status = db.Column(db.String(40))

class AutomationEvent(db.Model):
    __tablename__ = "automation_events"
    id = db.Column(db.Integer, primary_key=True)
    condominium_id = db.Column(db.Integer, db.ForeignKey("condominiums.id"), nullable=False, index=True)
    event_type = db.Column(db.String(100), nullable=False, index=True)
    entity_type = db.Column(db.String(60), nullable=False)
    entity_id = db.Column(db.Integer)
    payload = db.Column(db.JSON, default=dict, nullable=False)
    status = db.Column(db.String(30), default="pending", nullable=False, index=True)
    attempts = db.Column(db.Integer, default=0, nullable=False)
    processed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=local_now, nullable=False, index=True)
