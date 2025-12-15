from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from rest_framework import viewsets, permissions
from .models import User, Agency, PrestationType
from .serializers import UserSerializer, AgencySerializer, PrestationTypeSerializer  # Ajout des manquants
from django.views.decorators.csrf import csrf_exempt
from datetime import date, datetime 



@login_required
def home_view(request):
    """Vue pour la page d'accueil - redirige selon poste vers dashboard spécifique."""
    user = request.user
    if user.poste:  # Vérif si poste existe
        if user.poste == 'COMM':
            return redirect('commercial_dashboard')
        elif user.poste == 'CA':
            return redirect('ca_dashboard')
        elif user.poste == 'PROD':
            return redirect('prod_dashboard')
    return redirect('poste/dashboard')  # Fallback

def connexion_view(request):
    """Render login page and authenticate by email + password."""
    context = {}

    # if already authenticated, go to dashboard
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        user = None
        if email:
            try:
                user = User.objects.get(email=email)
            except User.DoesNotExist:
                user = None

        if user and user.check_password(password):
            if user.is_active:
                auth_login(request, user)
                return redirect('dashboard')
            else:
                context['error'] = 'Compte en attente de validation par l\'administrateur.'
        else:
            context['error'] = 'Email ou mot de passe incorrect.'

    return render(request, 'auth/login.html', context)


def inscription_view(request):
    """Render registration page and create user (inactive by default).
    Admin must validate the account in Django admin before it becomes usable.
    """
    context = {}
    if request.method == 'POST':
        username = request.POST.get('username')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email = request.POST.get('email')
        poste = request.POST.get('poste')
        agence_id = request.POST.get('agence')
        password = request.POST.get('password')  # optional; if empty default will be used
        prestation_ids = request.POST.getlist('prestation_types')  # Liste des IDs

        # basic validation
        errors = []
        if not username:
            errors.append('Le pseudo est requis.')
        if not first_name:
            errors.append('Le prénom est requis.')
        if not email:
            errors.append('L\'email est requis.')

        if User.objects.filter(username=username).exists():
            errors.append('Ce pseudo est déjà utilisé.')
        if User.objects.filter(email=email).exists():
            errors.append('Cet email est déjà utilisé.')

        agence = None
        if agence_id:
            try:
                agence = Agency.objects.get(pk=agence_id)
            except Agency.DoesNotExist:
                errors.append('Agence invalide.')  # Ajout erreur explicite
                agence = None

        # Fix : Vérif prestations AVANT création (pour éviter save partiel)
        prestations = None
        if prestation_ids:
            try:
                prestations = PrestationType.objects.filter(pk__in=prestation_ids)
                if len(prestations) != len(prestation_ids):
                    errors.append('Un ou plusieurs types de prestation sont invalides.')
            except PrestationType.DoesNotExist:
                errors.append('Un ou plusieurs types de prestation sont invalides.')

        if not errors:
            user = User(
                username=username,
                first_name=first_name,
                last_name=last_name or '',
                email=email,
                poste=poste or User.Poste.COMMERCIAL,
            )
            if agence:
                user.agence = agence
            # password handling
            DEFAULT_PASSWORD = 'groupeparera*25'
            if password:
                user.set_password(password)
            else:
                user.set_password(DEFAULT_PASSWORD)
            # handle uploaded photo
            if request.FILES:
                photo = request.FILES.get('photo')
                if photo:
                    user.photo = photo
            user.is_active = False
            user.save()

            # Assigne les types de prestation
            if prestations:
                user.prestation_types.set(prestations)

            context['success'] = 'Inscription réussie. Le compte doit être validé par un administrateur.'
        else:
            context['errors'] = errors

    # Contexte pour le GET (et POST si erreurs)
    context['agencies'] = Agency.objects.all()
    context['prestations'] = PrestationType.objects.all().order_by('name')
    return render(request, 'auth/register.html', context)


@login_required
def dashboard_view(request):
    """Render role-specific dashboard template based on user's poste (fallback)."""
    user = request.user
    poste = user.poste
    # map poste values to templates (cohérent avec poste/)
    template_map = {
        'COMM': 'commercial.html',
        'CA': 'ca.html',
        'PROD': 'prod.html',
    }
    template_name = template_map.get(poste, 'dashboard.html')
    # provide agencies via context
    context = {
        'user': user,
        'agencies': Agency.objects.all(),
    }
    return render(request, template_name, context)


def logout_view(request):
    """Logout user and redirect to connexion page."""
    auth_logout(request)
    return redirect('auth/login')



@login_required
def switch_view(request):
    users = User.objects.filter(is_active=True)
    agencies = Agency.objects.all()
    poste_choices = User.Poste.choices

    # Récupération filtres GET
    selected_agencies = request.GET.getlist('agencies')
    selected_postes = request.GET.getlist('postes')
    selected_users = request.GET.getlist('users')

    # 🔹 Filtre par agences
    if selected_agencies:
        users = users.filter(agence_id__in=selected_agencies)

    # 🔹 Filtre par postes
    if selected_postes:
        users = users.filter(poste__in=selected_postes)

    # 🔹 ✅ FILTRE PAR UTILISATEURS (CE QUI MANQUAIT)
    if selected_users:
        users = users.filter(id__in=selected_users)

    context = {
        'users': users,
        'agencies': agencies,
        'poste_choices': poste_choices,

        # filtres
        'selected_agencies': selected_agencies,
        'selected_postes': selected_postes,
        'selected_users': selected_users,

        # UI
        'has_filters': bool(selected_agencies or selected_postes or selected_users),
        'filter_count': len(selected_agencies) + len(selected_postes) + len(selected_users),
    }

    return render(request, 'action/switch.html', context)



@login_required
def user_profil(request, user_id):
    """View a user's profile in read-only mode."""
    try:
        user_profile = User.objects.select_related('agence').get(id=user_id, is_active=True)
    except User.DoesNotExist:
        messages.error(request, "Utilisateur non trouvé.")
        return redirect('switch')
    
    # Récupérer les statistiques de l'utilisateur (ajuste selon tes modèles)
    context = {
        'user_profile': user_profile,
        'is_readonly': True,  # Mode lecture seule
    }
    return render(request, 'auth/user_profil.html', context)

@login_required
def agencies_view(request):
    """Display all agencies with member count breakdown by poste."""
    # Récupérer les filtres depuis les paramètres GET
    selected_agencies = request.GET.getlist('agencies')
    selected_postes = request.GET.getlist('postes')
    selected_users = request.GET.getlist('users')
    
    # Base queryset
    agencies = Agency.objects.all()
    users = User.objects.filter(is_active=True)
    poste_choices = User.Poste.choices
    
    # Appliquer les filtres si présents
    if selected_agencies:
        agencies = agencies.filter(id__in=selected_agencies)
    
    # Filtrer les agences en fonction des utilisateurs sélectionnés
    if selected_users:
        # Récupérer les agences des utilisateurs sélectionnés
        user_agencies = User.objects.filter(
            id__in=selected_users, 
            agence__isnull=False
        ).values_list('agence_id', flat=True).distinct()
        
        if user_agencies:
            agencies = agencies.filter(id__in=user_agencies)
    
    # Filtrer les agences en fonction des postes sélectionnés
    if selected_postes:
        # Récupérer les agences ayant des membres avec les postes sélectionnés
        poste_agencies = User.objects.filter(
            poste__in=selected_postes,
            agence__isnull=False
        ).values_list('agence_id', flat=True).distinct()
        
        if poste_agencies:
            agencies = agencies.filter(id__in=poste_agencies)
    
    # enrich agencies with poste breakdown (après filtrage)
    agencies_data = []
    total_members_all = 0
    total_commerciaux = 0
    total_production = 0
    
    for agency in agencies:
        poste_breakdown = {}
        
        # Filtrer les membres selon les filtres applicables
        members = agency.members.all()
        
        # Appliquer filtre poste sur les membres
        if selected_postes:
            members = members.filter(poste__in=selected_postes)
        
        # Appliquer filtre utilisateur sur les membres
        if selected_users:
            members = members.filter(id__in=selected_users)
        
        # Calculer la répartition par poste (sur les membres filtrés)
        for poste_value, poste_label in poste_choices:
            count = members.filter(poste=poste_value).count()
            poste_breakdown[poste_label] = count
            
            # Accumulate totals
            if poste_label == "Commercial":
                total_commerciaux += count
            elif poste_label == "Production":
                total_production += count
        
        member_count = members.count()
        total_members_all += member_count
        
        # Préparer les membres filtrés pour l'affichage (limité à 5)
        filtered_members = members[:5]
        
        agencies_data.append({
            'agency': agency,
            'poste_breakdown': poste_breakdown,
            'total_members': member_count,
            'filtered_members': filtered_members,  # Membres après filtrage
            'has_filtered_members': members.count() > 0,  # Indicateur
        })

    context = {
        # Données pour les agences
        'agencies_data': agencies_data,
        'poste_choices': poste_choices,
        'total_agencies': len(agencies_data),
        'total_members_all': total_members_all,
        'total_commerciaux': total_commerciaux,
        'total_production': total_production,
        
        # Données pour le filtre
        'agencies': Agency.objects.all(),  # Toutes les agences pour le filtre
        'users': User.objects.filter(is_active=True).order_by('first_name', 'last_name'),
        'selected_agencies': selected_agencies,
        'selected_postes': selected_postes,
        'selected_users': selected_users,
        
        # Indicateurs de filtrage
        'has_filters': bool(selected_agencies or selected_postes or selected_users),
        'filter_count': len(selected_agencies) + len(selected_postes) + len(selected_users),
    }
    return render(request, 'action/agence.html', context)


@login_required
def importation_view(request):
    return render(request, 'vue/importation.html')

@login_required
def profil_view(request):
    """Display the logged-in user's profile."""
    user = request.user
    context = {'user': user}
    return render(request, 'auth/profil.html', context)


@login_required
def modifier_profil_view(request):
    user = request.user
    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email = request.POST.get('email')
        password = request.POST.get('password')
        prestation_ids = request.POST.getlist('prestation_types')

        errors = []
        if not first_name:
            errors.append('Le prénom est requis.')
        if not email:
            errors.append('L\'email est requis.')
        if User.objects.exclude(pk=user.pk).filter(email=email).exists():
            errors.append('Cet email est déjà utilisé.')

        if not errors:
            user.first_name = first_name
            user.last_name = last_name or ''
            user.email = email
            if password:
                user.set_password(password)
            if request.FILES:
                photo = request.FILES.get('photo')
                if photo:
                    user.photo = photo
            if prestation_ids:
                prestations = PrestationType.objects.filter(pk__in=prestation_ids)
                user.prestation_types.set(prestations)
            else:
                user.prestation_types.clear()

            user.save()
            messages.success(request, "Profil mis à jour avec succès !")
            return redirect('profil')  # Assure-toi que 'profil' est le nom de l'URL pour profil_view

        else:
            for error in errors:
                messages.error(request, error)

    context = {
        'user': user,
        'prestations': PrestationType.objects.all().order_by('name')
    }
    return render(request, 'auth/modifier_profil.html', context)


# Pages HTML par poste (cohérentes avec dashboard)
@login_required
def commercial_view(request):
    """Render commercial dashboard."""
    context = {
        'user': request.user,
        'agencies': Agency.objects.all(),
    }
    return render(request, 'poste/commercial.html', context)  # Chemin cohérent

@login_required
def ca_view(request):
    """Render CA dashboard."""
    context = {
        'user': request.user,
        'agencies': Agency.objects.all(),
    }
    return render(request, 'poste/ca.html', context)

@login_required
def prod_view(request):
    """Render Prod dashboard."""
    context = {
        'user': request.user,
        'agencies': Agency.objects.all(),
    }
    return render(request, 'poste/prod.html', context)



# Vue (cohérentes avec dashboard)

@login_required
def kanban_view(request):
    return render(request, 'vue/Kanban.html')

@login_required
def calendrier_view(request):
    return render(request, 'vue/Calendrier.html')

@login_required
def gantt_view(request):
    return render(request, 'vue/Gantt.html')


@login_required
def timeline_view(request):
    return render(request, 'vue/Timeline.html')

@login_required
def filtre_view(request):
    """Vue pour tester le filtre seul"""
    context = {
        'agencies': Agency.objects.all(),
        'users': User.objects.filter(is_active=True),
        'poste_choices': User.Poste.choices,
        'selected_agencies': request.GET.getlist('agencies'),
        'selected_postes': request.GET.getlist('postes'),
        'selected_users': request.GET.getlist('users'),
    }
    return render(request, 'filtre/filtre.html', context)



class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]  # Fix: Pas AllowAny !

    def get_queryset(self):
        # Sécurité: Seulement voir ses propres users ou admin
        if self.request.user.is_staff:
            return User.objects.all()
        return User.objects.filter(id=self.request.user.id)


class AgencyViewSet(viewsets.ModelViewSet):
    queryset = Agency.objects.all()
    serializer_class = AgencySerializer
    permission_classes = [permissions.IsAuthenticated]  # Fix


class PrestationTypeViewSet(viewsets.ModelViewSet):  # Ajout
    queryset = PrestationType.objects.all()
    serializer_class = PrestationTypeSerializer
    permission_classes = [permissions.IsAuthenticated]
