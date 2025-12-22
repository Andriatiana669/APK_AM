from django.db import models
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from django.utils import timezone

class Agency(models.Model):
    name = models.CharField(max_length=150, unique=True, verbose_name="Nom")
    color = models.CharField(max_length=7, default='#007bff', verbose_name="Couleur")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    created_by = models.ForeignKey(
        'User', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='created_agencies',
        verbose_name="Créé par"
    )

    class Meta:
        verbose_name = 'Agence'
        verbose_name_plural = 'Agences'
        ordering = ['name']

    def __str__(self):
        return self.name

    def member_count(self):
        """Retourne le nombre de membres de l'agence."""
        return self.members.count()

    def first_member(self):
        """Retourne le premier membre inscrit."""
        return self.members.order_by('date_joined').first()

    def last_member(self):
        """Retourne le dernier membre inscrit."""
        return self.members.order_by('-date_joined').first()

    def get_active_members(self):
        """Retourne les membres actifs de l'agence."""
        return self.members.filter(is_active=True)


class PrestationType(models.Model):
    """Type de prestation: can be assigned to many users (checkbox list)."""
    name = models.CharField(max_length=150, unique=True, verbose_name="Nom")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Date de création")
    created_by = models.ForeignKey(
        'User', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='created_prestations',
        verbose_name="Créé par"
    )

    class Meta:
        verbose_name = 'Type de prestation'
        verbose_name_plural = 'Types de prestation'
        ordering = ['name']

    def __str__(self):
        return self.name

    def member_count(self):
        """Retourne le nombre d'utilisateurs ayant ce type de prestation."""
        return self.users.count()

    def get_active_users(self):
        """Retourne les utilisateurs actifs avec ce type de prestation."""
        return self.users.filter(is_active=True)


class User(AbstractUser):
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'first_name']

    class Meta:
        verbose_name = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'
        ordering = ['first_name', 'last_name']

    class Poste(models.TextChoices):
        COMMERCIAL = 'COMM', 'Commercial'
        CA = 'CA', 'CA'
        PROD = 'PROD', 'Prod'
        ADMIN = 'ADMIN', 'Administrateur'

    # Champs existants avec améliorations
    username = models.CharField(
        _("username"), 
        max_length=150,
        unique=True,
        help_text=_("Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only."),
        error_messages={
            "unique": _("A user with that username already exists."),
        },
    )
    
    email = models.EmailField(
        _('email address'), 
        unique=True,
        error_messages={
            "unique": _("A user with that email already exists."),
        }
    )
    
    first_name = models.CharField(_('prénom'), max_length=150, blank=False)
    last_name = models.CharField(_('nom'), max_length=150, blank=True)
    
    # Champs spécifiques à l'application
    agence = models.ForeignKey(
        Agency, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='members',
        verbose_name="Agence"
    )
    
    poste = models.CharField(
        max_length=10, 
        choices=Poste.choices, 
        default=Poste.COMMERCIAL,
        verbose_name="Poste"
    )
    
    photo = models.ImageField(
        upload_to='user_photos/%Y/%m/%d/', 
        null=True, 
        blank=True,
        verbose_name="Photo de profil"
    )
    
    prestation_types = models.ManyToManyField(
        'PrestationType', 
        blank=True, 
        related_name='users',
        verbose_name="Types de prestation"
    )
    
    # Champs supplémentaires utiles
    phone = models.CharField(
        max_length=20, 
        blank=True, 
        null=True,
        verbose_name="Téléphone"
    )
    
    is_verified = models.BooleanField(
        default=False,
        verbose_name="Email vérifié"
    )

    def __str__(self):
        return f"{self.get_full_name()} ({self.email})" if self.get_full_name() else self.email

    def get_full_name(self):
        """Retourne le nom complet de l'utilisateur."""
        full_name = f"{self.first_name} {self.last_name}"
        return full_name.strip()

    def get_short_name(self):
        """Retourne le prénom de l'utilisateur."""
        return self.first_name

    def is_commercial(self):
        """Vérifie si l'utilisateur est un commercial."""
        return self.poste == self.Poste.COMMERCIAL

    def is_ca(self):
        """Vérifie si l'utilisateur est un CA."""
        return self.poste == self.Poste.CA

    def is_production(self):
        """Vérifie si l'utilisateur est en production."""
        return self.poste == self.Poste.PROD

    def get_poste_display_name(self):
        """Retourne le nom complet du poste."""
        return self.get_poste_display()

    def clean(self):
        """Validation personnalisée."""
        super().clean()
        
        # Validation de l'email
        if self.email:
            self.email = self.email.lower()
            
        # Validation spécifique selon le poste
        if self.poste == self.Poste.CA and not self.agence:
            raise ValidationError({
                'agence': 'Un CA doit être associé à une agence.'
            })


# Constantes pour les tâches
POSTE_TASKS = [
    # COMM (0-2)
    ('En cours', 'En cours'),
    ('Gagné', 'Gagné'),
    ('Perdu', 'Perdu'),
    
    # CA (3-11)
    ('AO Gagné', 'AO Gagné'),
    ('Terrain France', 'Terrain France'),
    ('Traitement France', 'Traitement France'),
    ('Envoi des données à Mada', 'Envoi des données à Mada'),
    ('Réception des données en France', 'Réception des données en France'),
    ('Envoi de reprise en France', 'Envoi de reprise en France'),
    ('Constat', 'Constat'),
    ('AO Complément', 'AO Complément'),
    ('Prod en cours Mada', 'Prod en cours Mada'),
    ('Reprise en cours Mada', 'Reprise en cours Mada'),
    ('Production terminée', 'Production terminée'),
    ('Livraison Validée', 'Livraison Validée'),
    ('Livraison Non Validée', 'Livraison Non Validée'),
]

# Fonctions utilitaires pour les tâches
def get_comm_tasks():
    """Retourne les tâches pour les commerciaux."""
    return [task for task in POSTE_TASKS[:3]]

def get_ca_tasks():
    """Retourne les tâches pour les CA."""
    return [task for task in POSTE_TASKS[3:]]

def get_prod_tasks():
    """Retourne toutes les tâches pour la production."""
    return POSTE_TASKS

def get_tasks_for_poste(poste):
    """Retourne la liste des tâches selon le poste."""
    if poste == 'COMM':
        return [task[0] for task in POSTE_TASKS[:3]]
    elif poste == 'CA':
        return [task[0] for task in POSTE_TASKS[3:]]
    elif poste == 'PROD':
        return [task[0] for task in POSTE_TASKS]
    else:
        return []


# Choix pour l'intervention
INTERVENTION_CHOICES = [
    ('Oui', 'Oui'),
    ('Non', 'Non'),
]


class AppelOffre(models.Model):
    num_affaire = models.CharField(
        max_length=150, 
        unique=True,
        verbose_name="Numéro d'affaire"
    )
    
    intervention_mada = models.CharField(
        max_length=3, 
        choices=INTERVENTION_CHOICES,
        verbose_name="Intervention Madagascar"
    )
    
    etat_ao = models.CharField(
        max_length=50, 
        choices=POSTE_TASKS,
        verbose_name="État de l'AO"
    )
    
    date_debut_ao = models.DateTimeField(
        verbose_name="Date de début"
    )
    
    date_fin_ao = models.DateTimeField(
        verbose_name="Date de fin"
    )
    
    agence = models.ForeignKey(
        'Agency', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        verbose_name="Agence"
    )
    
    resp_ca = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='resp_ca_offres',
        verbose_name="Responsable CA",
        limit_choices_to={'poste': 'CA'}
    )
    
    resp_com = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='resp_com_offres',
        verbose_name="Responsable Commercial",
        limit_choices_to={'poste': 'COMM'}
    )

    etat_com = models.CharField(
        max_length=50, 
        choices=POSTE_TASKS[:3],  # États commerciaux seulement
        verbose_name="État Commercial",
        null=True, 
        blank=True
    )
    
    etat_ca = models.CharField(
        max_length=50, 
        choices=POSTE_TASKS[3:],  # États CA seulement
        verbose_name="État CA",
        null=True, 
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True, 
        verbose_name="Date de création"
    )

    updated_at = models.DateTimeField(
        auto_now=True, 
        verbose_name="Dernière modification"
    )
    
    # Champs supplémentaires utiles
    description = models.TextField(
        blank=True, 
        null=True, 
        verbose_name="Description"
    )

    montant = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name="Montant")

    is_active = models.BooleanField(
        default=True, 
        verbose_name="Actif"
    )

    # Ajoute un manager personnalisé pour la fusion des AO
    objects = models.Manager()  # Le manager par défaut
    active_objects = models.Manager()  # Pour filtrer les actifs


    # Champs pour Terrain France
    nom_affaire = models.CharField(
        max_length=150, 
        blank=True, 
        null=True,
        verbose_name="Nom de l'affaire"
    )
    
    # Terrain France
    date_debut_prevue_tf = models.DateTimeField(null=True, blank=True)
    date_debut_reelle_tf = models.DateTimeField(null=True, blank=True)
    date_fin_prevue_tf = models.DateTimeField(null=True, blank=True)
    date_fin_reelle_tf = models.DateTimeField(null=True, blank=True)
    agence_prod_tf = models.ForeignKey(
        Agency, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='ao_prod_tf',
        verbose_name="Agence production TF"
    )
    resp_prod_tf = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={'poste': 'PROD'},
        related_name='ao_resp_prod_tf',
        verbose_name="Responsable production TF"
    )

    infosup_tf = models.TextField(blank=True, null=True, verbose_name="Info supplémentaire TF")
    commentaire_tf = models.TextField(blank=True, null=True, verbose_name="Commentaire TF")
    
    # Traitement France
    date_debut_prevue_trait = models.DateTimeField(null=True, blank=True)
    date_debut_reelle_trait = models.DateTimeField(null=True, blank=True)
    date_fin_prevue_trait = models.DateTimeField(null=True, blank=True)
    date_fin_reelle_trait = models.DateTimeField(null=True, blank=True)
    resp_prod_trait = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={'poste': 'PROD'},
        related_name='ao_resp_prod_trait',
        verbose_name="Responsable production Traitement"
    )
    infosup_trait = models.TextField(blank=True, null=True, verbose_name="Info supplémentaire Traitement")
    commentaire_trait = models.TextField(blank=True, null=True, verbose_name="Commentaire Traitement")
    
    # Envoi des données à Mada
    date_envoie = models.DateTimeField(null=True, blank=True)
    date_livraison_prevue = models.DateTimeField(null=True, blank=True)
    resp_prod_envoie = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        limit_choices_to={'poste': 'PROD'},
        related_name='ao_resp_prod_envoie',
        verbose_name="Responsable envoi"
    )
    infosup_envoie = models.TextField(blank=True, null=True, verbose_name="Info supplémentaire Envoi")
    commentaire_envoie = models.TextField(blank=True, null=True, verbose_name="Commentaire Envoi")


    # Réception AO
    commentaire_reception = models.TextField(blank=True, null=True, verbose_name="Commentaire réception")

    # Reprise
    commentaire_reprise = models.TextField(blank=True, null=True, verbose_name="Commentaire reprise")


    # Pour les AO Complément
    date_debut_prevue_complement = models.DateTimeField(null=True, blank=True, verbose_name="Date début prévue complément")
    date_fin_prevue_complement = models.DateTimeField(null=True, blank=True, verbose_name="Date fin prévue complément")
    date_debut_reelle_complement = models.DateTimeField(null=True, blank=True, verbose_name="Date début réelle complément")
    date_fin_reelle_complement = models.DateTimeField(null=True, blank=True, verbose_name="Date fin réelle complément")
    commentaire_complement = models.TextField(blank=True, null=True, verbose_name="Commentaire complément")

    # Pour la production Mada (tous les AO)
    date_debut_prevue_prod = models.DateTimeField(null=True, blank=True, verbose_name="Date début prévue prod Mada")
    date_fin_prevue_prod = models.DateTimeField(null=True, blank=True, verbose_name="Date fin prévue prod Mada")
    date_debut_reelle_prod = models.DateTimeField(null=True, blank=True, verbose_name="Date début réelle prod Mada")
    date_fin_reelle_prod = models.DateTimeField(null=True, blank=True, verbose_name="Date fin réelle prod Mada")
    commentaire_prod = models.TextField(blank=True, null=True, verbose_name="Commentaire production Mada")
    

    # Optionnel : pour distinguer les AO "bloqués" ou "non reçus"
    etat_detail = models.CharField(
        max_length=20,
        choices=[
            ('', 'Normal'),
            ('non_recu', 'Non reçu'),
            ('bloque', 'Bloqué'),
        ],
        blank=True,
        default='',
        verbose_name="Détail état réception"
    )
    
    # Historique des transitions
    date_transition_gagne = models.DateTimeField(null=True, blank=True)
    date_transition_tf = models.DateTimeField(null=True, blank=True)
    date_transition_trait = models.DateTimeField(null=True, blank=True)
    date_transition_envoie = models.DateTimeField(null=True, blank=True)


    # Livraison Réelle
    date_livraison_reelle = models.DateTimeField(
        null=True, 
        blank=True,
        verbose_name="Date de livraison réelle"
    )


    # --- NOUVEAUX CHAMPS POUR LA PRODUCTION COMPLÉMENTAIRE ---
    date_debut_prevue_prod_complement = models.DateTimeField(
        verbose_name="Date début prévue production complément",
        null=True, blank=True
    )
    date_fin_prevue_prod_complement = models.DateTimeField(
        verbose_name="Date fin prévue production complément",
        null=True, blank=True
    )
    date_debut_reelle_prod_complement = models.DateTimeField(
        verbose_name="Date début réelle production complément",
        null=True, blank=True
    )
    date_fin_reelle_prod_complement = models.DateTimeField(
        verbose_name="Date fin réelle production complément",
        null=True, blank=True
    )
    commentaire_prod_complement = models.TextField(
        verbose_name="Commentaire production complément",
        blank=True
    )

    # Reprise Mada
    date_debut_prevue_reprise = models.DateTimeField(
        verbose_name="Date début prévue reprise",
        null=True,
        blank=True
    )
    date_fin_prevue_reprise = models.DateTimeField(
        verbose_name="Date fin prévue reprise",
        null=True,
        blank=True
    )
    date_debut_reelle_reprise = models.DateTimeField(
        verbose_name="Date début réelle reprise",
        null=True,
        blank=True
    )
    date_fin_reelle_reprise = models.DateTimeField(
        verbose_name="Date fin réelle reprise",
        null=True,
        blank=True
    )
    commentaire_reprise_mada = models.TextField(
        verbose_name="Commentaire reprise Mada",
        blank=True
    )

    # Champs pour la gestion de la fusion des AO
    is_merged = models.BooleanField(
        default=False,
        verbose_name="Fusionné avec original"
    )

    merged_at = models.DateTimeField(
        null=True, 
        blank=True,
        verbose_name="Date de fusion"
    )

    merged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='merged_offres',
        verbose_name="Fusionné par"
    )


    #Champs pour la validation de la livraison "AO" ou "AO - Complément"
    ETAT_LIVRAISON_CHOICES = [
        ('attente', 'En attente'),
        ('validee', 'Validée'),
        ('non_validee', 'Non Validée'),
    ]

    etat_livraison = models.CharField(
        max_length=20,
        choices=ETAT_LIVRAISON_CHOICES,
        default='attente',
        verbose_name="État de livraison"
    )

    date_validation_livraison = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Date de validation de livraison"
    )

    validated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='livraisons_validees',
        verbose_name="Validé par"
    )

    class Meta:
        verbose_name = "Appel d'offre"
        verbose_name_plural = "Appels d'offre"
        ordering = ['-date_debut_ao', 'num_affaire']
        indexes = [
            models.Index(fields=['num_affaire']),
            models.Index(fields=['intervention_mada']),
            models.Index(fields=['etat_ao']),
            models.Index(fields=['date_debut_ao']),
            models.Index(fields=['agence']),
        ]

    def __str__(self):
        return f"{self.num_affaire} - {self.get_etat_ao_display()}"

    def clean(self):
        """Validation personnalisée pour AppelOffre."""
        super().clean()
        
        # Vérifier que la date de fin est après la date de début
        if self.date_debut_ao and self.date_fin_ao:
            if self.date_fin_ao <= self.date_debut_ao:
                raise ValidationError({
                    'date_fin_ao': 'La date de fin doit être postérieure à la date de début.'
                })
            

    def save(self, *args, **kwargs):
        """Override save pour ajouter des validations."""
        self.full_clean()
        super().save(*args, **kwargs)

    def get_duration_days(self):
        """Retourne la durée en jours de l'AO."""
        if self.date_debut_ao and self.date_fin_ao:
            duration = self.date_fin_ao - self.date_debut_ao
            return duration.days
        return None

    def is_ongoing(self):
        """Vérifie si l'AO est en cours."""
        now = timezone.now()
        return self.date_debut_ao <= now <= self.date_fin_ao if self.date_debut_ao and self.date_fin_ao else False

    def is_past(self):
        """Vérifie si l'AO est terminée."""
        now = timezone.now()
        return self.date_fin_ao < now if self.date_fin_ao else False

    def is_future(self):
        """Vérifie si l'AO est à venir."""
        now = timezone.now()
        return self.date_debut_ao > now if self.date_debut_ao else False

    def get_responsible_user(self):
        """Retourne l'utilisateur responsable selon l'état."""
        if self.etat_ao in [task[0] for task in get_comm_tasks()]:
            return self.resp_com
        else:
            return self.resp_ca
        
    def delete(self, *args, **kwargs):
        """Soft delete au lieu de hard delete."""
        self.is_active = False
        self.save()