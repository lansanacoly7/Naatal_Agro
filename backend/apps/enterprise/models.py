"""
Espace « Grandes exploitations » : exploitation, parcelles, employés et matériel.

Comptabilité : il n'y a qu'une seule comptabilité, celle de ``finances.Transaction``. Un versement de salaire
(``PayrollPayment``) et un entretien de matériel (``MaintenanceRecord``) créent chacun UNE dépense liée, mise à jour
avec lui et supprimée avec lui (même principe que ``agriculture.Activity.sync_transaction``). Les indicateurs de
dépenses lisent toujours les transactions ; les tableaux « paie » et « entretien » lisent ces enregistrements : un
montant n'est donc jamais compté deux fois dans un même total.
"""
import uuid

from django.conf import settings
from django.db import models, transaction


class Farm(models.Model):
    """Une exploitation par compte (le propriétaire est l'utilisateur connecté)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='farm')
    name = models.CharField(max_length=160)
    region = models.CharField(max_length=120, blank=True, default='')
    total_area_ha = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        help_text="Surface totale déclarée (ha). Si vide, on utilise la somme des parcelles.")
    is_demo = models.BooleanField(
        default=False, editable=False,
        help_text="Exploitation fictive créée par setup_enterprise_demo : l'interface l'annonce comme démonstration.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Plot(models.Model):
    SOIL_CHOICES = [
        ('dior', 'Dior (sableux)'),
        ('deck', 'Deck (argileux)'),
        ('deck_dior', 'Deck-dior'),
        ('argilo_limoneux', 'Argilo-limoneux'),
        ('lateritique', 'Latéritique'),
        ('sale', 'Salé (tann)'),
        ('autre', 'Autre'),
        ('inconnu', 'Non renseigné'),
    ]
    IRRIGATION_CHOICES = [
        ('pluvial', 'Pluvial (sans irrigation)'),
        ('goutte_a_goutte', 'Goutte-à-goutte'),
        ('aspersion', 'Aspersion'),
        ('gravitaire', 'Gravitaire (submersion)'),
        ('manuel', 'Arrosage manuel'),
        ('autre', 'Autre'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='plots')
    name = models.CharField(max_length=120)
    area_ha = models.DecimalField(max_digits=10, decimal_places=2)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    soil_type = models.CharField(max_length=30, choices=SOIL_CHOICES, default='inconnu')
    irrigation = models.CharField(max_length=30, choices=IRRIGATION_CHOICES, default='pluvial')
    crops = models.ManyToManyField('agriculture.Crop', blank=True, related_name='enterprise_plots')
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['farm', 'name'], name='enterprise_plot_unique_name')]

    def __str__(self):
        return f"{self.name} ({self.area_ha} ha)"


class Employee(models.Model):
    CONTRACT_CHOICES = [
        ('cdi', 'CDI'),
        ('cdd', 'CDD'),
        ('saisonnier', 'Saisonnier'),
        ('journalier', 'Journalier'),
        ('stagiaire', 'Stagiaire'),
    ]
    PAY_BASIS_CHOICES = [
        ('monthly', 'Salaire mensuel'),
        ('daily', 'Paie à la journée'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='employees')
    full_name = models.CharField(max_length=160)
    position = models.CharField(max_length=120, help_text="Poste : chef de culture, ouvrier, tractoriste…")
    phone = models.CharField(max_length=20, blank=True, default='')
    contract_type = models.CharField(max_length=20, choices=CONTRACT_CHOICES)
    pay_basis = models.CharField(max_length=10, choices=PAY_BASIS_CHOICES, default='monthly')
    pay_rate = models.DecimalField(max_digits=12, decimal_places=2, help_text="Montant en FCFA (par mois ou par jour)")
    days_per_month = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text="Jours travaillés par mois (paie à la journée). Sans cette valeur, le coût mensuel n'est pas calculable.")
    hire_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    plot = models.ForeignKey(Plot, null=True, blank=True, on_delete=models.SET_NULL, related_name='employees')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['full_name']

    @property
    def monthly_cost(self):
        """Coût mensuel prévu en FCFA, ou ``None`` quand il n'est pas calculable (journalier sans nombre de jours)."""
        if self.pay_basis == 'monthly':
            return self.pay_rate
        if self.days_per_month:
            return self.pay_rate * self.days_per_month
        return None

    def __str__(self):
        return f"{self.full_name} — {self.position}"


class _SyncedExpense(models.Model):
    """Base commune : un enregistrement qui porte une dépense ``finances.Transaction`` liée."""
    expense_category = 'autre'

    transaction = models.OneToOneField(
        'finances.Transaction', null=True, blank=True, on_delete=models.SET_NULL, related_name='+', editable=False)

    class Meta:
        abstract = True

    def expense_description(self):  # pragma: no cover - redéfini
        raise NotImplementedError

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            self.sync_transaction()

    def sync_transaction(self):
        from apps.finances.models import Transaction
        values = {
            'user': self.farm.owner,
            'transaction_type': 'expense',
            'amount': self.amount_for_expense(),
            'date': self.date,
            'description': self.expense_description()[:255],
            'category': self.expense_category,
        }
        if self.transaction_id and Transaction.objects.filter(pk=self.transaction_id).exists():
            Transaction.objects.filter(pk=self.transaction_id).update(**values)
            return
        tx = Transaction.objects.create(**values)
        type(self).objects.filter(pk=self.pk).update(transaction=tx)
        self.transaction = tx


class PayrollPayment(_SyncedExpense):
    """Un salaire réellement versé : il devient une dépense « Main-d'œuvre »."""
    expense_category = 'main_oeuvre'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='payroll_payments')
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='payments')
    date = models.DateField()
    period_label = models.CharField(max_length=60, blank=True, default='', help_text="Ex. : novembre 2026")
    days_worked = models.PositiveSmallIntegerField(null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def amount_for_expense(self):
        return self.amount

    def expense_description(self):
        period = f" ({self.period_label})" if self.period_label else ''
        return f"Salaire {self.employee.full_name}{period}"


class Equipment(models.Model):
    TYPE_CHOICES = [
        ('tracteur', 'Tracteur'),
        ('motoculteur', 'Motoculteur'),
        ('pompe', "Pompe / motopompe"),
        ('irrigation', "Équipement d'irrigation"),
        ('pulverisateur', 'Pulvérisateur'),
        ('remorque', 'Remorque / charrette'),
        ('vehicule', 'Véhicule'),
        ('batteuse', 'Batteuse / décortiqueuse'),
        ('outil', 'Outil manuel'),
        ('autre', 'Autre'),
    ]
    CONDITION_CHOICES = [
        ('bon', 'Bon état'),
        ('moyen', 'État moyen'),
        ('panne', 'En panne'),
        ('hors_service', 'Hors service'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='equipment')
    name = models.CharField(max_length=160)
    equipment_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES, default='bon')
    purchase_date = models.DateField(null=True, blank=True)
    purchase_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    next_maintenance_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class MaintenanceRecord(_SyncedExpense):
    """Un entretien ou une réparation payée : il devient une dépense « Matériel et outillage »."""
    expense_category = 'materiel'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='maintenance_records')
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='maintenance_records')
    date = models.DateField()
    description = models.CharField(max_length=255)
    cost = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def amount_for_expense(self):
        return self.cost

    def expense_description(self):
        return f"Entretien {self.equipment.name} : {self.description}"


class UserPreference(models.Model):
    """Réglages personnels du web : propres au compte, pas à l'exploitation."""
    THEME_CHOICES = [('system', "Comme l'appareil"), ('light', 'Clair'), ('dark', 'Sombre')]
    PERIOD_CHOICES = [('year', 'Cette année'), ('12m', '12 derniers mois'), ('quarter', 'Ce trimestre'),
                      ('last_year', 'Année dernière')]
    TEXT_SIZE_CHOICES = [('normal', 'Normal'), ('large', 'Grand')]
    ALERT_KINDS = ('maintenance', 'equipment', 'stock', 'harvest', 'finance', 'workforce', 'task', 'invoice', 'budget')

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='web_preference')
    # Image réduite par le navigateur, enregistrée directement (aucun stockage de fichiers à configurer)
    avatar = models.TextField(blank=True, default='')
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, default='system')
    default_period = models.CharField(max_length=10, choices=PERIOD_CHOICES, default='year')
    text_size = models.CharField(max_length=10, choices=TEXT_SIZE_CHOICES, default='normal')
    hidden_alerts = models.JSONField(blank=True, default=list)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Préférences de {self.user}"


# ----------------------------------------------------------------------------------------------------------------
# Assistant IA du site web
# ----------------------------------------------------------------------------------------------------------------
class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='conversations')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='web_conversations')
    title = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return self.title


class ChatMessage(models.Model):
    ROLE_CHOICES = [('user', 'Utilisateur'), ('assistant', 'Assistant')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    content = models.TextField()
    sources = models.JSONField(default=list, blank=True)
    charts = models.JSONField(default=list, blank=True)
    links = models.JSONField(default=list, blank=True)
    position = models.PositiveIntegerField(help_text="Ordre dans la conversation (deux messages peuvent avoir la même heure)")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['position']


class AssistantAction(models.Model):
    """
    Une écriture PROPOSÉE par l'assistant. Rien n'est modifié tant que l'utilisateur n'a pas confirmé ; les valeurs
    ont été vérifiées à la proposition et le sont de nouveau à la confirmation.
    """
    STATUS_CHOICES = [('pending', 'À confirmer'), ('done', 'Enregistrée'), ('cancelled', 'Annulée')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey(ChatMessage, on_delete=models.CASCADE, related_name='actions')
    kind = models.CharField(max_length=40)
    params = models.JSONField(default=dict)
    title = models.CharField(max_length=200)
    details = models.JSONField(default=list, help_text="Liste de {label, value} montrée avant confirmation")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    result = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']


class FarmDocument(models.Model):
    """Document importé (facture, contrat, analyse de sol…). Seul son texte est conservé, pour la recherche."""
    KIND_CHOICES = [
        ('facture', 'Facture'),
        ('contrat', 'Contrat'),
        ('analyse_sol', 'Analyse de sol'),
        ('rapport', 'Rapport'),
        ('autre', 'Autre document'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='documents')
    title = models.CharField(max_length=160)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default='autre')
    filename = models.CharField(max_length=200)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title


# ----------------------------------------------------------------------------------------------------------------
# Stocks et achats
# ----------------------------------------------------------------------------------------------------------------
class Supplier(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='suppliers')
    name = models.CharField(max_length=160)
    phone = models.CharField(max_length=30, blank=True, default='')
    products = models.CharField(max_length=255, blank=True, default='', help_text="Ce qu'il vend")
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class StockThreshold(models.Model):
    """Quantité en dessous de laquelle un article du stock est signalé « à racheter »."""
    item = models.OneToOneField('inventory.StockItem', on_delete=models.CASCADE, related_name='threshold')
    min_quantity = models.FloatField()


class Purchase(_SyncedExpense):
    """Un achat payé : il entre dans le stock et devient une dépense."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='purchases')
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.SET_NULL, related_name='purchases')
    item = models.ForeignKey('inventory.StockItem', null=True, blank=True, on_delete=models.SET_NULL, related_name='+')
    item_name = models.CharField(max_length=255)
    quantity = models.FloatField()
    unit = models.CharField(max_length=50)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    category = models.CharField(max_length=30, blank=True, default='')
    date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    @property
    def expense_category(self):
        from apps.finances.categories import infer_expense_category
        return self.category or infer_expense_category(self.item_name)

    def amount_for_expense(self):
        return self.amount

    def expense_description(self):
        seller = f" chez {self.supplier.name}" if self.supplier else ''
        return f"Achat {self.item_name} ({self.quantity:g} {self.unit}){seller}"


class Task(models.Model):
    """Qui fait quoi, sur quelle parcelle, pour quand."""
    STATUS_CHOICES = [('todo', 'À faire'), ('doing', 'En cours'), ('done', 'Terminée')]
    PRIORITY_CHOICES = [('normal', 'Normale'), ('high', 'Urgente')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=200)
    due_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='todo')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='normal')
    employee = models.ForeignKey(Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name='tasks')
    plot = models.ForeignKey(Plot, null=True, blank=True, on_delete=models.SET_NULL, related_name='tasks')
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['due_date', 'created_at']

    def __str__(self):
        return self.title


class FarmMember(models.Model):
    """Un compte invité par le propriétaire : il travaille sur la même exploitation, avec les droits de son rôle."""
    ROLE_CHOICES = [('gestionnaire', 'Gestionnaire'), ('comptable', 'Comptable'), ('chef_culture', 'Chef de culture')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='members')
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='farm_membership')
    full_name = models.CharField(max_length=160)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['full_name']


class Invoice(models.Model):
    """Facture à un client. Elle ne devient un revenu que lorsqu'elle est payée."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='invoices')
    number = models.CharField(max_length=30)
    client_name = models.CharField(max_length=160)
    client_phone = models.CharField(max_length=30, blank=True, default='')
    label = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField()
    due_date = models.DateField()
    paid_date = models.DateField(null=True, blank=True)
    transaction = models.OneToOneField('finances.Transaction', null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name='+', editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']
        constraints = [models.UniqueConstraint(fields=['farm', 'number'], name='enterprise_invoice_unique_number')]

    @property
    def total(self):
        return (self.quantity * self.unit_price).quantize(self.unit_price)


class Attendance(models.Model):
    """Un jour travaillé par un employé."""
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='attendances')
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='attendances')
    date = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=['employee', 'date'], name='enterprise_attendance_once')]


class BudgetLine(models.Model):
    """Dépense prévue pour une catégorie sur une année."""
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='budget_lines')
    year = models.PositiveSmallIntegerField()
    category = models.CharField(max_length=30)
    amount = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['farm', 'year', 'category'], name='enterprise_budget_once')]
