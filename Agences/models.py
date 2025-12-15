from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _

class Agency(models.Model):
    name = models.CharField(max_length=150, unique=True)
    color = models.CharField(max_length=7, default='#007bff')
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('User', on_delete=models.SET_NULL, null=True, blank=True, related_name='created_agencies')

    class Meta:
        verbose_name_plural = 'Agences'

    def __str__(self):
        return self.name

    def member_count(self):
        return self.members.count()

    def first_member(self):
        return self.members.order_by('date_joined').first()

    def last_member(self):
        return self.members.order_by('-date_joined').first()


class PrestationType(models.Model):
    """Type de prestation: can be assigned to many users (checkbox list).
    Tracks creation metadata and provides member count.
    """
    name = models.CharField(max_length=150, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('User', on_delete=models.SET_NULL, null=True, blank=True, related_name='created_prestations')

    class Meta:
        verbose_name = 'Type de prestation'
        verbose_name_plural = 'Types de prestation'

    def __str__(self):
        return self.name

    def member_count(self):
        return self.users.count()


class User(AbstractUser):
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'first_name']

    class Meta:
        verbose_name_plural = 'Utilisateurs'

    # username = pseudo (already present on AbstractUser)
    email = models.EmailField(_('email address'), unique=True)
    first_name = models.CharField(_('prenom'), max_length=150, blank=False)
    last_name = models.CharField(_('nom'), max_length=150, blank=True)


    class Poste(models.TextChoices):
        COMMERCIAL = 'COMM', 'Commercial'
        CA = 'CA', 'CA'
        PROD = 'PROD', 'Prod'

    agence = models.ForeignKey(Agency, on_delete=models.SET_NULL, null=True, blank=True, related_name='members')
    poste = models.CharField(max_length=10, choices=Poste.choices, default=Poste.COMMERCIAL)
    photo = models.ImageField(upload_to='user_photos/', null=True, blank=True)
    prestation_types = models.ManyToManyField('PrestationType', blank=True, related_name='users')

    # last_login and date_joined already provided by AbstractUser

    def __str__(self):
        return f"{self.username} ({self.email})"



