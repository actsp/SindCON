from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import BooleanField, DateField, DecimalField, IntegerField, PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, Optional


MAINTENANCE_STATUS_CHOICES = [
    ("aberta", "Aberta"),
    ("em_andamento", "Em andamento"),
    ("aguardando_terceiro", "Aguardando Terceiro"),
    ("em_aprovacao", "Em Aprovação"),
    ("concluida", "Concluída"),
    ("cancelada", "Cancelada"),
]


class LoginForm(FlaskForm):
    email = StringField("E-mail", validators=[DataRequired(), Email()])
    password = PasswordField("Senha", validators=[DataRequired()])
    submit = SubmitField("Entrar")


class AdminUserForm(FlaskForm):
    name = StringField("Nome", validators=[DataRequired(), Length(max=120)])
    email = StringField("E-mail", validators=[DataRequired(), Email(), Length(max=160)])
    phone = StringField("Telefone", validators=[Optional(), Length(max=30)])
    role = SelectField(
        "Perfil de acesso",
        choices=[
            ("superadmin", "Superadmin"),
            ("sindico", "Síndico"),
            ("zelador", "Zelador"),
            ("tecnico", "Técnico"),
            ("conselho", "Conselho"),
            ("morador", "Morador"),
        ],
        validators=[DataRequired()],
    )
    password = PasswordField("Senha", validators=[Optional(), Length(min=6, max=128)])
    active = BooleanField("Usuário ativo", default=True)
    submit = SubmitField("Salvar usuário")


class WorkOrderForm(FlaskForm):
    title = StringField("Título", validators=[DataRequired(), Length(max=160)])
    service_type = SelectField(
        "Tipo de Serviço",
        choices=[
            ("ar_condicionado", "Ar-Condicionado"),
            ("bombas_piscina", "Bombas/Piscina"),
            ("cftv_cameras", "CFTV/Câmeras"),
            ("civil", "Civil"),
            ("eletrica", "Elétrica"),
            ("elevadores", "Elevadores"),
            ("extintores", "Extintores"),
            ("hidraulica", "Hidráulica"),
            ("jardinagem", "Jardinagem"),
            ("pintura", "Pintura"),
            ("serralheria", "Serralheria"),
            ("outro", "Outro"),
        ],
        validators=[DataRequired()],
    )
    category = SelectField(
        "Categoria",
        choices=[
            ("corretiva", "Corretiva"),
            ("preventiva", "Preventiva"),
            ("civil", "Civil"),
            ("emergencial", "Emergencial"),
            ("vistoria", "Vistoria"),
        ],
        validators=[DataRequired()],
    )
    location_name = StringField("Local", validators=[DataRequired(), Length(max=160)])
    asset_name = StringField("Equipamento", validators=[Optional(), Length(max=160)])
    supplier_id = SelectField("Fornecedor", coerce=int, validators=[Optional()])
    responsible_name = StringField("Responsável", validators=[Optional(), Length(max=160)])
    status = SelectField("Status", choices=MAINTENANCE_STATUS_CHOICES, validators=[DataRequired()])
    description = TextAreaField("Descrição técnica", validators=[DataRequired()])
    priority = SelectField(
        "Prioridade",
        choices=[("baixa", "Baixa"), ("media", "Média"), ("alta", "Alta"), ("critica", "Crítica")],
    )
    scheduled_date = DateField("Data programada", validators=[Optional()])
    due_date = DateField("Prazo limite", validators=[Optional()])
    next_maintenance_date = DateField("Próxima manutenção preventiva", validators=[Optional()])
    maintenance_criticality = SelectField(
        "Criticidade operacional",
        choices=[("baixa", "Baixa"), ("media", "Média"), ("alta", "Alta"), ("critica", "Crítica")],
        validators=[DataRequired()],
        default="media",
    )
    alert_advance_days = IntegerField("Antecedência do alerta (dias)", default=15, validators=[DataRequired()])
    estimated_cost = DecimalField("Custo estimado", validators=[Optional()])
    material_status = SelectField(
        "Material",
        choices=[
            ("", "Não se aplica"),
            ("disponivel", "Disponível"),
            ("solicitar_compra", "Solicitar compra"),
            ("aguardando_entrega", "Aguardando entrega"),
        ],
        validators=[Optional()],
    )
    requires_purchase = BooleanField("Possui lista de compras")
    is_recurring = SelectField("Manutenção Recorrente?", choices=[("0", "Não"), ("1", "Sim")], default="0", validators=[DataRequired()])
    is_scheduled = SelectField("Manutenção Agendada?", choices=[("0", "Não"), ("1", "Sim")], default="0", validators=[DataRequired()])
    image = FileField("Foto", validators=[FileAllowed(["jpg", "jpeg", "png", "webp"], "Somente imagens")])
    submit = SubmitField("Registrar")


class CommentForm(FlaskForm):
    message = TextAreaField("Resposta", validators=[DataRequired()])
    image = FileField("Foto", validators=[FileAllowed(["jpg", "jpeg", "png", "webp"], "Somente imagens")])
    submit = SubmitField("Adicionar")


class StatusForm(FlaskForm):
    status = SelectField("Status", choices=MAINTENANCE_STATUS_CHOICES, validators=[DataRequired()])
    submit = SubmitField("Atualizar")
