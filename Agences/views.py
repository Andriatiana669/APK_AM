from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from rest_framework import viewsets, permissions
from .models import User, Agency, PrestationType, AppelOffre, POSTE_TASKS, get_tasks_for_poste
from .serializers import UserSerializer, AgencySerializer, PrestationTypeSerializer
from django.views.decorators.csrf import csrf_exempt
from datetime import date, datetime 
import openpyxl
from .forms import ImportExcelForm
from django.utils import timezone
from datetime import date, datetime, timedelta  # Ajoute timedelta
from django.utils.safestring import mark_safe
from django.http import JsonResponse
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.drawing.image import Image
from django.conf import settings
import os
from django.views.decorators.http import require_http_methods
from django.db.models import Q
import logging
logger = logging.getLogger(__name__)

@login_required
def home_view(request):
    """Vue pour la page d'accueil - redirige selon poste vers dashboard spécifique."""
    user = request.user
    
    # Si l'utilisateur n'a pas de poste, rediriger vers la page profil pour compléter
    if not user.poste:
        messages.info(request, 'Veuillez compléter votre profil en sélectionnant un poste.')
        return redirect('modifier_profil')
    
    # Redirection selon le poste
    if user.poste == 'COMM':
        return redirect('commercial_dashboard')
    elif user.poste == 'CA':
        return redirect('ca_dashboard')
    elif user.poste == 'PROD':
        return redirect('prod_dashboard')
    
    # Fallback vers dashboard général
    return redirect('dashboard')

def login_view(request):
    """Render login page and authenticate by email + password."""
    context = {}

    # Si déjà authentifié, rediriger vers la page d'accueil
    if request.user.is_authenticated:
        return redirect('home')
    
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        if not email or not password:
            context['error'] = 'Email et mot de passe requis.'
        else:
            try:
                user = User.objects.get(email=email)
                if user.check_password(password):
                    if user.is_active:
                        auth_login(request, user)
                        
                        # Redirection après connexion selon poste
                        if not user.poste:
                            return redirect('modifier_profil')
                        elif user.poste == 'COMM':
                            return redirect('commercial_dashboard')
                        elif user.poste == 'CA':
                            return redirect('ca_dashboard')
                        elif user.poste == 'PROD':
                            return redirect('prod_dashboard')
                        else:
                            return redirect('dashboard')
                    else:
                        context['error'] = 'Compte en attente de validation par l\'administrateur.'
                else:
                    context['error'] = 'Email ou mot de passe incorrect.'
            except User.DoesNotExist:
                context['error'] = 'Email ou mot de passe incorrect.'

    return render(request, 'Agences/auth/login.html', context)

def register_view(request):
    """Render registration page and create user (inactive by default)."""
    context = {}
    if request.method == 'POST':
        username = request.POST.get('username')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email = request.POST.get('email')
        poste = request.POST.get('poste')
        agence_id = request.POST.get('agence')
        password = request.POST.get('password')
        prestation_ids = request.POST.getlist('prestation_types')

        # Validation basique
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
                errors.append('Agence invalide.')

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
            
            # Gestion du mot de passe
            DEFAULT_PASSWORD = 'groupeparera*25'
            if password:
                user.set_password(password)
            else:
                user.set_password(DEFAULT_PASSWORD)
            
            # Photo uploadée
            if request.FILES:
                photo = request.FILES.get('photo')
                if photo:
                    user.photo = photo
            
            user.is_active = False
            user.save()

            # Assigner les types de prestation
            if prestations:
                user.prestation_types.set(prestations)

            context['success'] = 'Inscription réussie. Le compte doit être validé par un administrateur.'
        else:
            context['errors'] = errors

    # Contexte pour le GET (et POST si erreurs)
    context['agencies'] = Agency.objects.all()
    context['prestations'] = PrestationType.objects.all().order_by('name')
    return render(request, 'Agences/auth/register.html', context)

@login_required
def dashboard_view(request):
    """Render role-specific dashboard template based on user's poste (fallback)."""
    user = request.user
    poste = user.poste
    
    # Si pas de poste défini, proposer de compléter le profil
    if not poste:
        messages.info(request, "Veuillez sélectionner votre poste dans votre profil.")
        return redirect('modifier_profil')
    
    # Map des templates selon le poste
    template_map = {
        'COMM': 'Agences/poste/commercial.html',
        'CA': 'Agences/poste/ca.html',
        'PROD': 'Agences/poste/prod.html',
    }
    template_name = template_map.get(poste, 'Agences/poste/dashboard.html')
    
    context = {
        'user': user,
        'agencies': Agency.objects.all(),
        'poste_label': user.get_poste_display(),
    }
    return render(request, template_name, context)

@login_required
def logout_view(request):
    """Logout user and redirect to login page."""
    auth_logout(request)
    messages.success(request, 'Vous avez été déconnecté avec succès.')
    return redirect('login')

@login_required
def switch_view(request):
    """Vue pour switcher entre utilisateurs."""
    users = User.objects.filter(is_active=True)
    agencies = Agency.objects.all()
    poste_choices = User.Poste.choices

    # Récupération filtres GET
    selected_agencies = request.GET.getlist('agencies')
    selected_postes = request.GET.getlist('postes')
    selected_users = request.GET.getlist('users')

    # Filtre par agences
    if selected_agencies:
        users = users.filter(agence_id__in=selected_agencies)

    # Filtre par postes
    if selected_postes:
        users = users.filter(poste__in=selected_postes)

    # Filtre par utilisateurs
    if selected_users:
        users = users.filter(id__in=selected_users)

    context = {
        'users': users,
        'agencies': agencies,
        'poste_choices': poste_choices,
        'selected_agencies': selected_agencies,
        'selected_postes': selected_postes,
        'selected_users': selected_users,
        'has_filters': bool(selected_agencies or selected_postes or selected_users),
        'filter_count': len(selected_agencies) + len(selected_postes) + len(selected_users),
    }

    return render(request, 'Agences/action/switch.html', context)

@login_required
def user_profil(request, user_id):
    """View a user's profile in read-only mode."""
    try:
        user_profile = User.objects.select_related('agence').get(id=user_id, is_active=True)
    except User.DoesNotExist:
        messages.error(request, "Utilisateur non trouvé.")
        return redirect('switch')
    
    context = {
        'user_profile': user_profile,
        'is_readonly': True,
    }
    return render(request, 'Agences/auth/user_profil.html', context)

# Fonction utilitaire pour la logique de filtrage des agences
def _filter_agencies(selected_agencies, selected_postes, selected_users):
    """
    Applique les filtres aux agences selon les critères sélectionnés.
    """
    agencies = Agency.objects.all()
    
    # Filtre direct par agences
    if selected_agencies:
        agencies = agencies.filter(id__in=selected_agencies)
        return agencies
    
    # Filtre indirect par utilisateurs
    if selected_users:
        user_agencies = User.objects.filter(
            id__in=selected_users, 
            agence__isnull=False
        ).values_list('agence_id', flat=True).distinct()
        
        if user_agencies:
            agencies = agencies.filter(id__in=user_agencies)
            return agencies
    
    # Filtre indirect par postes
    if selected_postes:
        poste_agencies = User.objects.filter(
            poste__in=selected_postes,
            agence__isnull=False
        ).values_list('agence_id', flat=True).distinct()
        
        if poste_agencies:
            agencies = agencies.filter(id__in=poste_agencies)
    
    return agencies

# Fonction utilitaire pour calculer les statistiques par agence
def _calculate_agency_stats(agency, selected_postes, selected_users, poste_choices):
    """
    Calcule les statistiques d'une agence selon les filtres.
    """
    members = agency.members.all()
    
    # Appliquer les filtres aux membres
    if selected_postes:
        members = members.filter(poste__in=selected_postes)
    
    if selected_users:
        members = members.filter(id__in=selected_users)
    
    # Calculer la répartition par poste
    poste_breakdown = {}
    for poste_value, poste_label in poste_choices:
        count = members.filter(poste=poste_value).count()
        poste_breakdown[poste_label] = count
    
    member_count = members.count()
    filtered_members = members[:5]  # Limite pour l'affichage
    
    return {
        'poste_breakdown': poste_breakdown,
        'total_members': member_count,
        'filtered_members': filtered_members,
        'has_filtered_members': member_count > 0,
    }

@login_required
def agencies_view(request):
    """Display all agencies with member count breakdown by poste."""
    # Récupérer les filtres depuis les paramètres GET
    selected_agencies = request.GET.getlist('agencies')
    selected_postes = request.GET.getlist('postes')
    selected_users = request.GET.getlist('users')
    
    # Variables pour les statistiques globales
    total_members_all = 0
    total_commerciaux = 0
    total_production = 0
    agencies_data = []
    
    # Récupérer les choix de poste
    poste_choices = User.Poste.choices
    
    # Filtrer les agences
    agencies = _filter_agencies(selected_agencies, selected_postes, selected_users)
    
    # Précharger les membres pour optimiser les requêtes
    agencies_with_members = agencies.prefetch_related('members').all()
    
    # Traiter chaque agence
    for agency in agencies_with_members:
        stats = _calculate_agency_stats(agency, selected_postes, selected_users, poste_choices)
        
        # Mettre à jour les totaux globaux
        total_members_all += stats['total_members']
        total_commerciaux += stats['poste_breakdown'].get('Commercial', 0)
        total_production += stats['poste_breakdown'].get('Production', 0)
        
        # Ajouter les données de l'agence
        agencies_data.append({
            'agency': agency,
            **stats
        })
    
    # Préparer le contexte
    context = {
        'agencies_data': agencies_data,
        'poste_choices': poste_choices,
        'total_agencies': len(agencies_data),
        'total_members_all': total_members_all,
        'total_commerciaux': total_commerciaux,
        'total_production': total_production,
        'agencies': Agency.objects.all(),
        'users': User.objects.filter(is_active=True).order_by('first_name', 'last_name'),
        'selected_agencies': selected_agencies,
        'selected_postes': selected_postes,
        'selected_users': selected_users,
        'has_filters': bool(selected_agencies or selected_postes or selected_users),
        'filter_count': len(selected_agencies) + len(selected_postes) + len(selected_users),
    }
    
    return render(request, 'Agences/action/agence.html', context)

@login_required
def import_appel_offre_view(request):
    """Importation d'appels d'offre depuis un fichier Excel."""
    if request.method == "POST":
        form = ImportExcelForm(request.POST, request.FILES)
        if form.is_valid():
            fichier = request.FILES['fichier']
            try:
                wb = openpyxl.load_workbook(fichier, data_only=True)
                ws = wb.active
                
                imported_count = 0
                updated_count = 0
                error_count = 0
                errors = []
                
                # Fonction de conversion des dates
                def convert_excel_date(excel_date):
                    """Convertit une date Excel en datetime avec fuseau horaire."""
                    if excel_date is None:
                        return None
                    
                    naive_datetime = None
                    
                    # Si c'est déjà un datetime
                    if isinstance(excel_date, datetime):
                        naive_datetime = excel_date
                        # S'il a déjà un fuseau horaire, le retirer pour l'instant
                        if naive_datetime.tzinfo is not None:
                            naive_datetime = naive_datetime.replace(tzinfo=None)
                    
                    # Si c'est une date (date uniquement)
                    elif isinstance(excel_date, date) and not isinstance(excel_date, datetime):
                        naive_datetime = datetime.combine(excel_date, datetime.min.time())
                    
                    # Si c'est un float (numéro de série Excel)
                    elif isinstance(excel_date, (int, float)):
                        try:
                            # Utiliser openpyxl pour la conversion si disponible
                            from openpyxl.utils.datetime import from_excel
                            naive_datetime = from_excel(excel_date)
                            if naive_datetime.tzinfo is not None:
                                naive_datetime = naive_datetime.replace(tzinfo=None)
                        except:
                            # Fallback manuel
                            try:
                                # Excel date system (1900 avec bug)
                                if excel_date < 60:
                                    # Avant le 29/02/1900
                                    days = excel_date - 1
                                else:
                                    # Après le 28/02/1900 (compensation du bug Excel)
                                    days = excel_date - 2
                                
                                base_date = datetime(1899, 12, 30)
                                naive_datetime = base_date + timedelta(days=days)
                            except:
                                return None
                    
                    # Si c'est une chaîne
                    elif isinstance(excel_date, str):
                        excel_date = excel_date.strip()
                        # Essayer différents formats
                        date_formats = [
                            '%Y-%m-%d %H:%M:%S',
                            '%Y-%m-%d %H:%M',
                            '%d/%m/%Y %H:%M:%S',
                            '%d/%m/%Y %H:%M',
                            '%d-%m-%Y %H:%M:%S',
                            '%d-%m-%Y %H:%M',
                            '%Y/%m/%d %H:%M:%S',
                            '%Y/%m/%d %H:%M',
                            '%d.%m.%Y %H:%M:%S',
                            '%d.%m.%Y %H:%M',
                            '%Y-%m-%d',
                            '%d/%m/%Y',
                            '%d-%m-%Y',
                            '%Y/%m/%d',
                            '%d.%m.%Y',
                            '%d/%m/%y %H:%M:%S',
                            '%d/%m/%y %H:%M',
                            '%d-%m-%y %H:%M:%S',
                            '%d-%m-%y %H:%M',
                        ]
                        
                        for date_format in date_formats:
                            try:
                                naive_datetime = datetime.strptime(excel_date, date_format)
                                break
                            except ValueError:
                                continue
                        else:
                            # Si aucun format ne fonctionne
                            return None
                    
                    else:
                        return None
                    
                    # Convertir en datetime avec fuseau horaire (timezone aware)
                    if naive_datetime:
                        # Utiliser le fuseau horaire par défaut de Django
                        return timezone.make_aware(naive_datetime, timezone.get_current_timezone())
                    
                    return None
                
                # Parcourir les lignes à partir de la ligne 2 (en-tête ligne 1)
                for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                    try:
                        # Récupération des valeurs
                        num_affaire = row[0] if len(row) > 0 else None
                        intervention_mada = row[1] if len(row) > 1 else None
                        etat_ao = row[2] if len(row) > 2 else None
                        date_debut_ao = row[3] if len(row) > 3 else None
                        date_fin_ao = row[4] if len(row) > 4 else None
                        agence_name = row[5] if len(row) > 5 else None
                        resp_ca_name = row[6] if len(row) > 6 else None
                        resp_com_name = row[7] if len(row) > 7 else None
                        
                        # Validation des champs obligatoires
                        if not num_affaire:
                            raise ValueError(f"Ligne {row_num}: Le numéro d'affaire est obligatoire")
                        
                        if not intervention_mada:
                            raise ValueError(f"Ligne {row_num}: L'intervention Mada est obligatoire")
                        
                        if not etat_ao:
                            raise ValueError(f"Ligne {row_num}: L'état de l'AO est obligatoire")
                        
                        # Nettoyer les chaînes
                        num_affaire = str(num_affaire).strip() if num_affaire else None
                        intervention_mada = str(intervention_mada).strip() if intervention_mada else None
                        etat_ao = str(etat_ao).strip() if etat_ao else None
                        agence_name = str(agence_name).strip() if agence_name else None
                        resp_ca_name = str(resp_ca_name).strip() if resp_ca_name else None
                        resp_com_name = str(resp_com_name).strip() if resp_com_name else None
                        
                        # Validation de l'intervention Mada
                        if intervention_mada not in ['Oui', 'Non']:
                            intervention_mada_lower = intervention_mada.lower()
                            if intervention_mada_lower == 'oui':
                                intervention_mada = 'Oui'
                            elif intervention_mada_lower == 'non':
                                intervention_mada = 'Non'
                            else:
                                raise ValueError(f"Ligne {row_num}: Intervention Mada doit être 'Oui' ou 'Non'")
                        
                        # Convertir les dates
                        date_debut_ao = convert_excel_date(date_debut_ao)
                        date_fin_ao = convert_excel_date(date_fin_ao)
                        
                        # Validation des dates
                        if date_debut_ao and date_fin_ao:
                            # S'assurer que les deux dates sont timezone aware
                            if date_debut_ao.tzinfo is None:
                                date_debut_ao = timezone.make_aware(date_debut_ao, timezone.get_current_timezone())
                            if date_fin_ao.tzinfo is None:
                                date_fin_ao = timezone.make_aware(date_fin_ao, timezone.get_current_timezone())
                            
                            # Vérifier uniquement que la date de fin est après la date de début
                            # Pas de vérification si la date est dans le passé
                            if date_fin_ao <= date_debut_ao:
                                raise ValueError(
                                    f"Ligne {row_num}: La date de fin ({date_fin_ao.strftime('%d/%m/%Y %H:%M')}) "
                                    f"doit être après la date de début ({date_debut_ao.strftime('%d/%m/%Y %H:%M')})"
                                )
                        
                        # Recherche de l'agence
                        agence = None
                        if agence_name:
                            agence = Agency.objects.filter(name__iexact=agence_name).first()
                            if not agence:
                                agence = Agency.objects.filter(name__icontains=agence_name).first()
                        
                        # Recherche du responsable CA
                        resp_ca = None
                        if resp_ca_name:
                            resp_ca = User.objects.filter(
                                username__iexact=resp_ca_name,
                                poste='CA',
                                is_active=True
                            ).first()
                            
                            if not resp_ca:
                                resp_ca = User.objects.filter(
                                    username__icontains=resp_ca_name,
                                    poste='CA',
                                    is_active=True
                                ).first()
                        
                        # Recherche du responsable Commercial
                        resp_com = None
                        if resp_com_name:
                            resp_com = User.objects.filter(
                                username__iexact=resp_com_name,
                                poste='COMM',
                                is_active=True
                            ).first()
                            
                            if not resp_com:
                                resp_com = User.objects.filter(
                                    username__icontains=resp_com_name,
                                    poste='COMM',
                                    is_active=True
                                ).first()
                        
                        # Vérifier si l'état AO existe dans les choix
                        valid_etats = [task[0] for task in POSTE_TASKS]
                        
                        etat_trouve = None
                        for etat_valid in valid_etats:
                            if etat_ao.lower() == etat_valid.lower():
                                etat_trouve = etat_valid
                                break
                        
                        if not etat_trouve:
                            raise ValueError(f"Ligne {row_num}: État AO '{etat_ao}' invalide")
                        
                        etat_ao = etat_trouve
                        
                        # Création ou mise à jour de l'appel d'offre
                        created = False
                        try:
                            appel_offre, created = AppelOffre.objects.update_or_create(
                                num_affaire=num_affaire,
                                defaults={
                                    'intervention_mada': intervention_mada,
                                    'etat_ao': etat_ao,
                                    'date_debut_ao': date_debut_ao,
                                    'date_fin_ao': date_fin_ao,
                                    'agence': agence,
                                    'resp_ca': resp_ca,
                                    'resp_com': resp_com,
                                }
                            )
                            
                            if created:
                                imported_count += 1
                            else:
                                updated_count += 1
                                
                        except Exception as e:
                            raise ValueError(f"Ligne {row_num}: Erreur lors de la création/mise à jour - {str(e)}")
                            
                    except Exception as e:
                        error_count += 1
                        errors.append(str(e))
                
                # Préparer le message de résultat
                message_parts = []
                if imported_count > 0:
                    message_parts.append(f"{imported_count} nouveau(x) appel(s) d'offre importé(s)")
                if updated_count > 0:
                    message_parts.append(f"{updated_count} appel(s) d'offre mis à jour")
                if error_count > 0:
                    message_parts.append(f"{error_count} erreur(s)")
                
                message = "Importation terminée : " + ", ".join(message_parts) + "."
                
                if error_count == 0:
                    messages.success(request, message)
                elif imported_count > 0 or updated_count > 0:
                    messages.warning(request, message)
                else:
                    messages.error(request, message)
                
                if errors:
                    errors_message = "Détails des erreurs :<br>" + "<br>".join(errors[:10])
                    if len(errors) > 10:
                        errors_message += f"<br>... et {len(errors) - 10} erreur(s) supplémentaire(s)"
                    messages.info(request, mark_safe(errors_message))
                
                return redirect('import_appel_offre')
                
            except Exception as e:
                messages.error(request, f"Erreur lors de la lecture du fichier: {str(e)}")
    else:
        form = ImportExcelForm()
    
    # Récupérer les imports récents
    recent_imports = AppelOffre.objects.order_by('-created_at')[:10]
    
    # Liste des états disponibles
    etats_comm = [task[0] for task in POSTE_TASKS[:3]]
    etats_ca = [task[0] for task in POSTE_TASKS[3:]]
    
    context = {
        'form': form,
        'recent_imports': recent_imports,
        'etats_comm': etats_comm,
        'etats_ca': etats_ca,
        'template_headers': [
            'num_affaire',
            'intervention_mada (Oui/Non)',
            'etat_ao',
            'date_debut_ao',
            'date_fin_ao',
            'agence',
            'resp_ca',
            'resp_com'
        ]
    }
    return render(request, 'Agences/action/importation.html', context)


# Modifie aussi la vue d'importation existante pour qu'elle soit spécifique aux agences
@login_required
def importation_view(request):
    """Importation de données générales (agences, utilisateurs, etc.)."""
    # Tu peux garder cette vue pour d'autres imports ou la renommer
    messages.info(request, "Cette fonctionnalité est en développement. Utilisez l'importation d'appels d'offre.")
    return redirect('import_appel_offre')


@login_required
def profil_view(request):
    """Display the logged-in user's profile."""
    user = request.user
    context = {'user': user}
    return render(request, 'Agences/auth/profil.html', context)

@login_required
def modifier_profil_view(request):
    """Modify user profile."""
    user = request.user
    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email = request.POST.get('email')
        poste = request.POST.get('poste')
        agence_id = request.POST.get('agence')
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
            if poste:
                user.poste = poste
            if agence_id:
                try:
                    agence = Agency.objects.get(pk=agence_id)
                    user.agence = agence
                except Agency.DoesNotExist:
                    messages.error(request, "Agence invalide.")
            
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
            return redirect('profil')
        else:
            for error in errors:
                messages.error(request, error)

    context = {
        'user': user,
        'prestations': PrestationType.objects.all().order_by('name'),
        'agencies': Agency.objects.all(),
    }
    return render(request, 'Agences/auth/modifier_profil.html', context)


@login_required
def transition_etat_ao(request, ao_id):
    """Gère les transitions d'état d'un AO selon le nouveau flux."""
    try:
        ao = AppelOffre.objects.get(id=ao_id)
    except AppelOffre.DoesNotExist:
        return JsonResponse({'error': 'AO non trouvé'}, status=404)

    user = request.user
    # action = request.POST.get('action')
    action = request.POST.get('transition_action')

    # === Partie Commercial : passage à Gagné ===
    if user.poste == 'COMM' and action == 'marquer_gagne':
        if ao.resp_com != user:
            return JsonResponse({'error': 'Vous n\'êtes pas le responsable commercial de cet AO'}, status=403)

        if ao.etat_ao not in ['En cours', 'Perdu']:
            return JsonResponse({'error': 'L\'AO n\'est pas dans un état modifiable par un commercial'}, status=400)

        ao.etat_ao = 'Gagné'
        ao.date_transition_gagne = timezone.now()
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'AO marqué comme Gagné',
            'nouvel_etat': ao.etat_ao
        })

    # === Partie CA ===
    if user.poste != 'CA':
        return JsonResponse({'error': 'Transition non autorisée'}, status=403)

    if ao.resp_ca != user:
        return JsonResponse({'error': 'Vous n\'êtes pas le responsable CA de cet AO'}, status=403)

    # Transitions autorisées pour le CA
    if action == 'passer_terrain_france':
        # Les CA voient "Gagné" comme "AO Gagné"
        if user.poste == 'CA':
            allowed_states = ['Gagné', 'AO Gagné']
        else:
            allowed_states = ['AO Gagné']

        if ao.etat_ao not in allowed_states:
            return JsonResponse({'error': 'L\'AO doit être en "AO Gagné" pour passer en Terrain France'}, status=400)

        ao.etat_ao = 'Terrain France'
        ao.date_transition_tf = timezone.now()
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'AO passé en Terrain France',
            'nouvel_etat': ao.etat_ao
        })

    # ICI SE TROUVE LE TERRAIN FRANCE
    elif action == 'commencer_terrain_france':
        if ao.etat_ao != 'Terrain France':
            return JsonResponse({'error': 'L\'AO doit être en "Terrain France"'}, status=400)

        ao.nom_affaire = request.POST.get('nom_affaire', ao.num_affaire)
        ao.date_debut_prevue_tf = request.POST.get('date_debut_prevue_tf') or None
        ao.date_fin_prevue_tf = request.POST.get('date_fin_prevue_tf') or None

        agence_prod_id = request.POST.get('agence_prod_tf')
        if agence_prod_id:
            ao.agence_prod_tf = Agency.objects.get(id=agence_prod_id)

        resp_prod_id = request.POST.get('resp_prod_tf')
        if resp_prod_id:
            ao.resp_prod_tf = User.objects.get(id=resp_prod_id, poste='PROD')

        ao.infosup_tf = request.POST.get('infosup_tf', '')

        # Date de début réelle automatique au démarrage
        if not ao.date_debut_reelle_tf:
            ao.date_debut_reelle_tf = timezone.now()

        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Planification Terrain France enregistrée',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'fin_terrain_france':
        if ao.etat_ao != 'Terrain France':
            return JsonResponse({'error': 'L\'AO doit être en "Terrain France"'}, status=400)

        ao.date_debut_reelle_tf = request.POST.get('date_debut_reelle_tf') or ao.date_debut_reelle_tf
        ao.date_fin_reelle_tf = request.POST.get('date_fin_reelle_tf') or timezone.now()
        ao.commentaire_tf = request.POST.get('commentaire_tf', '')

        ao.etat_ao = 'Traitement France'
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Terrain France terminé → Traitement France',
            'nouvel_etat': ao.etat_ao
        })
    
    # ICI SE TROUVE LE TRAITEMENT FRANCE
    elif action == 'commencer_traitement_france':
        if ao.etat_ao != 'Traitement France':
            return JsonResponse({'error': 'L\'AO doit être en "Traitement France"'}, status=400)

        ao.date_debut_prevue_trait = request.POST.get('date_debut_prevue_trait') or None
        ao.date_fin_prevue_trait = request.POST.get('date_fin_prevue_trait') or None

        resp_prod_id = request.POST.get('resp_prod_trait')
        # Forcer le même responsable que pour le Terrain France si aucun n'est choisi
        if not resp_prod_id and ao.resp_prod_tf:
            ao.resp_prod_trait = ao.resp_prod_tf
        elif resp_prod_id:
            ao.resp_prod_trait = User.objects.get(id=resp_prod_id, poste='PROD')

        ao.infosup_trait = request.POST.get('infosup_trait', '')
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Planification Traitement France enregistrée',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'fin_traitement_france':
        if ao.etat_ao != 'Traitement France':
            return JsonResponse({'error': 'L\'AO doit être en "Traitement France"'}, status=400)

        ao.date_debut_reelle_trait = request.POST.get('date_debut_reelle_trait')
        ao.date_fin_reelle_trait = request.POST.get('date_fin_reelle_trait')
        ao.commentaire_trait = request.POST.get('commentaire_trait', '')

        ao.etat_ao = 'Envoi des données à Mada'
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Traitement France terminé → Envoi des données à Mada',
            'nouvel_etat': ao.etat_ao
        })

    # ICI SE TROUVE LE ENVOYE DONNEE MADA
    elif action == 'envoyer_donnees_mada':
        if ao.etat_ao != 'Envoi des données à Mada':
            return JsonResponse({'error': 'L\'AO doit être en "Envoi des données à Mada"'}, status=400)

        # Cas spécial : ré-envoi après non-réception ou reprise bloquée
        if ao.etat_detail == 'non_recu':
            # Retirer les suffixes possibles pour retrouver l'original
            original_num = ao.num_affaire
            for suffix in [" - Non reçu", " - Reprise bloquée", " - Bloqué"]:
                if original_num.endswith(suffix):
                    original_num = original_num[:-len(suffix)]
                    break

            try:
                ao_original = AppelOffre.objects.get(
                    num_affaire=original_num,
                    etat_ao='Réception des données en France',
                    etat_detail='bloque'
                )
            except AppelOffre.DoesNotExist:
                return JsonResponse({'error': 'AO original bloqué non trouvé. Contactez un administrateur.'}, status=400)

            # Mettre à jour l'AO original avec les nouvelles données du formulaire
            ao_original.date_envoie = request.POST.get('date_envoie') or timezone.now()
            ao_original.date_livraison_prevue = request.POST.get('date_livraison_prevue') or None

            resp_prod_id = request.POST.get('resp_prod_envoie')
            if resp_prod_id:
                ao_original.resp_prod_envoie = User.objects.get(id=resp_prod_id, poste='PROD')

            ao_original.infosup_envoie = request.POST.get('infosup_envoie', '')
            ao_original.commentaire_envoie = request.POST.get('commentaire_envoie', '')

            # Débloquer l'original
            ao_original.etat_detail = ''
            ao_original.save()

            # Supprimer l'AO temporaire
            ao.delete()

            return JsonResponse({
                'success': True,
                'message': 'Ré-envoi effectué avec succès. L\'AO original a été débloqué et mis à jour.',
                'nouvel_etat': ao_original.etat_ao
            })

        # Cas normal : premier envoi
        else:
            ao.date_envoie = request.POST.get('date_envoie') or timezone.now()
            ao.date_livraison_prevue = request.POST.get('date_livraison_prevue') or None

            resp_prod_id = request.POST.get('resp_prod_envoie')
            if resp_prod_id:
                ao.resp_prod_envoie = User.objects.get(id=resp_prod_id, poste='PROD')

            ao.infosup_envoie = request.POST.get('infosup_envoie', '')
            ao.commentaire_envoie = request.POST.get('commentaire_envoie', '')

            ao.etat_ao = 'Réception des données en France'
            ao.save()

            return JsonResponse({
                'success': True,
                'message': 'Données envoyées à Mada → Réception en attente',
                'nouvel_etat': ao.etat_ao
            })
    

    # ICI SE TROUVE LA RECEPTION DONNEE FRANCE
    elif action == 'bien_recu':
        if ao.etat_ao != 'Réception des données en France':
            return JsonResponse({'error': 'L\'AO n\'est pas en réception'}, status=400)

        ao.etat_ao = 'Constat'
        ao.etat_detail = ''  # Réinitialise
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Données bien reçues → AO passé en Constat',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'non_recu':
        if ao.etat_ao != 'Réception des données en France':
            return JsonResponse({'error': 'L\'AO n\'est pas en réception'}, status=400)

        commentaire = request.POST.get('commentaire_reception', '').strip()
        if not commentaire:
            return JsonResponse({'error': 'Le commentaire est obligatoire pour "Non reçu"'}, status=400)

        # Créer deux états :
        # 1. L'original devient "Bloqué" (reste en Réception)
        ao.etat_detail = 'bloque'
        ao.commentaire_reception = commentaire
        ao.save()

        # 2. Créer un nouvel AO "Non reçu" pour retour en Envoi
        nouvel_ao = AppelOffre.objects.create(
            num_affaire=ao.num_affaire + " - Non reçu",
            intervention_mada=ao.intervention_mada,
            etat_ao='Envoi des données à Mada',
            date_debut_ao=ao.date_debut_ao,
            date_fin_ao=ao.date_fin_ao,
            agence=ao.agence,
            resp_ca=ao.resp_ca,
            resp_com=ao.resp_com,
            nom_affaire=ao.nom_affaire,
            agence_prod_tf=ao.agence_prod_tf,
            resp_prod_tf=ao.resp_prod_tf,
            resp_prod_trait=ao.resp_prod_trait,
            resp_prod_envoie=ao.resp_prod_envoie,
            date_envoie=ao.date_envoie,  # Ancienne date
            date_livraison_prevue=ao.date_livraison_prevue,
            infosup_envoie=ao.infosup_envoie,
            commentaire_envoie=ao.commentaire_envoie + f"\n\n[Retour non reçu : {commentaire}]",
            commentaire_reception=commentaire,
            etat_detail='non_recu'
        )

        return JsonResponse({
            'success': True,
            'message': 'Données non reçues. AO bloqué + nouvel AO créé pour ré-envoi.',
            'nouvel_etat': ao.etat_ao
        })
    
    # ICI SE TROUVE LE REPRISE
    elif action == 'pas_de_reprise':
        if ao.etat_ao != 'Constat':
            return JsonResponse({'error': 'L\'AO doit être en Constat'}, status=400)

        ao.etat_ao = 'Prod en cours Mada'
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Pas de reprise → Production en cours à Mada',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'faire_reprise':
        if ao.etat_ao != 'Constat':
            return JsonResponse({'error': 'L\'AO doit être en Constat'}, status=400)

        ao.etat_ao = 'Envoi de reprise en France'
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Reprise nécessaire → Envoi de reprise en France',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'peux_commencer_prod':
        if ao.etat_ao != 'Envoi de reprise en France':
            return JsonResponse({'error': 'L\'AO doit être en Envoi de reprise en France'}, status=400)

        commentaire = request.POST.get('commentaire_reprise', '').strip()
        if not commentaire:
            return JsonResponse({'error': 'Le commentaire est obligatoire'}, status=400)

        # AO original → Prod en cours Mada
        ao.etat_ao = 'Prod en cours Mada'
        ao.commentaire_reprise = commentaire
        ao.save()

        # Créer AO Complément
        # Créer AO Complément avec TOUS les champs copiés
        complement_ao = AppelOffre.objects.create(
            num_affaire=ao.num_affaire + " - Complement",
            intervention_mada=ao.intervention_mada,
            etat_ao='AO Complément',
            date_debut_ao=ao.date_debut_ao,
            date_fin_ao=ao.date_fin_ao,
            agence=ao.agence,
            resp_ca=ao.resp_ca,
            resp_com=ao.resp_com,
            nom_affaire=ao.nom_affaire + " (Complément)",
            description=ao.description,

            # Copie des champs production France
            agence_prod_tf=ao.agence_prod_tf,
            resp_prod_tf=ao.resp_prod_tf,
            resp_prod_trait=ao.resp_prod_trait,
            resp_prod_envoie=ao.resp_prod_envoie,

            # Dates et commentaires
            date_debut_prevue_tf=ao.date_debut_prevue_tf,
            date_fin_prevue_tf=ao.date_fin_prevue_tf,
            date_debut_reelle_tf=ao.date_debut_reelle_tf,
            date_fin_reelle_tf=ao.date_fin_reelle_tf,
            infosup_tf=ao.infosup_tf,
            commentaire_tf=ao.commentaire_tf,

            date_debut_prevue_trait=ao.date_debut_prevue_trait,
            date_fin_prevue_trait=ao.date_fin_prevue_trait,
            date_debut_reelle_trait=ao.date_debut_reelle_trait,
            date_fin_reelle_trait=ao.date_fin_reelle_trait,
            infosup_trait=ao.infosup_trait,
            commentaire_trait=ao.commentaire_trait,

            # Envoi Mada
            date_envoie=ao.date_envoie,
            date_livraison_prevue=ao.date_livraison_prevue,  # ← IMPORTANT : copié ici !
            infosup_envoie=ao.infosup_envoie,
            commentaire_envoie=ao.commentaire_envoie,

            # Reprise
            commentaire_reprise=commentaire,
        )

        return JsonResponse({
            'success': True,
            'message': 'Production peut commencer + AO Complément créé avec toutes les données',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'peux_pas_commencer_prod':
        if ao.etat_ao != 'Envoi de reprise en France':
            return JsonResponse({'error': 'L\'AO doit être en Envoi de reprise en France'}, status=400)

        commentaire = request.POST.get('commentaire_reprise', '').strip()
        if not commentaire:
            return JsonResponse({'error': 'Le commentaire est obligatoire'}, status=400)

        # 1. L'AO original devient bloqué en Réception
        ao.etat_ao = 'Réception des données en France'
        ao.etat_detail = 'bloque'
        ao.commentaire_reception = commentaire
        ao.commentaire_reprise = commentaire
        ao.save()

        # 2. Créer AO temporaire pour ré-envoi AVEC TOUS LES CHAMPS COPIÉS
        reprise_ao = AppelOffre.objects.create(
            num_affaire=ao.num_affaire + " - Reprise bloquée",
            intervention_mada=ao.intervention_mada,
            etat_ao='Envoi des données à Mada',
            etat_detail='non_recu',
            date_debut_ao=ao.date_debut_ao,
            date_fin_ao=ao.date_fin_ao,
            agence=ao.agence,
            resp_ca=ao.resp_ca,
            resp_com=ao.resp_com,
            nom_affaire=ao.nom_affaire + " (Reprise bloquée)",
            agence_prod_tf=ao.agence_prod_tf,  # ← IMPORTANT : copié !
            resp_prod_tf=ao.resp_prod_tf,      # ← Copié aussi
            resp_prod_trait=ao.resp_prod_trait,
            resp_prod_envoie=ao.resp_prod_envoie,
            date_envoie=ao.date_envoie,
            date_livraison_prevue=ao.date_livraison_prevue,
            infosup_tf=ao.infosup_tf,
            commentaire_tf=ao.commentaire_tf,
            infosup_trait=ao.infosup_trait,
            commentaire_trait=ao.commentaire_trait,
            infosup_envoie=ao.infosup_envoie,
            commentaire_envoie=ao.commentaire_envoie,
            commentaire_reprise=commentaire,
            commentaire_reception=commentaire,
            # Ajoute ici tous les autres champs que tu veux conserver
        )

        return JsonResponse({
            'success': True,
            'message': 'Production impossible : AO original bloqué + AO temporaire créé pour ré-envoi',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'ok_compris_non_recu':
        if ao.etat_ao != 'Envoi des données à Mada' or ao.etat_detail != 'non_recu':
            return JsonResponse({'error': 'Action non autorisée'}, status=400)

        # Rien à faire ici, juste pour déclencher l'affichage du commentaire dans le modal
        return JsonResponse({
            'success': True,
            'commentaire': ao.commentaire_reception or 'Aucun commentaire',
            'ancienne_date_envoi': ao.date_envoie.strftime('%d/%m/%Y %H:%M') if ao.date_envoie else '—'
        })
    
    # PROD EN COURS MADA
    elif action == 'commencer_complement':
        if ao.etat_ao != 'AO Complément':
            return JsonResponse({'error': 'L\'AO doit être en AO Complément'}, status=400)

        ao.date_debut_prevue_complement = request.POST.get('date_debut_prevue_complement') or None
        ao.date_fin_prevue_complement = request.POST.get('date_fin_prevue_complement') or None
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Planification du complément enregistrée',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'fin_complement':
        if ao.etat_ao != 'AO Complément':
            return JsonResponse({'error': 'L\'AO doit être en AO Complément'}, status=400)

        ao.date_debut_reelle_complement = request.POST.get('date_debut_reelle_complement') or timezone.now()
        ao.date_fin_reelle_complement = request.POST.get('date_fin_reelle_complement') or timezone.now()
        ao.commentaire_complement = request.POST.get('commentaire_complement', '')
        ao.etat_ao = 'Prod en cours Mada'
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Complément terminé → Passé en Prod en cours Mada',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'commencer_prod':
        if ao.etat_ao != 'Prod en cours Mada':
            return JsonResponse({'error': 'L\'AO doit être en Prod en cours Mada'}, status=400)

        ao.date_debut_prevue_prod = request.POST.get('date_debut_prevue_prod') or None
        ao.date_fin_prevue_prod = request.POST.get('date_fin_prevue_prod') or None
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Planification production Mada enregistrée',
            'nouvel_etat': ao.etat_ao
        })

    elif action == 'fin_prod':
        if ao.etat_ao != 'Prod en cours Mada':
            return JsonResponse({'error': 'L\'AO doit être en Prod en cours Mada'}, status=400)

        ao.date_debut_reelle_prod = request.POST.get('date_debut_reelle_prod') or timezone.now()
        ao.date_fin_reelle_prod = request.POST.get('date_fin_reelle_prod') or timezone.now()
        ao.commentaire_prod = request.POST.get('commentaire_prod', '')
        ao.etat_ao = 'Production terminée'
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Production terminée',
            'nouvel_etat': ao.etat_ao
        })
    

    # ICI SE TROUVE LA FUSION DE L'AO
    # Action 1: Fusionner AO Complement avec l'original
    elif action == 'fusionner_complement':
        if ao.etat_ao != 'Production terminée':
            return JsonResponse({'error': 'L\'AO doit être en "Production terminée"'}, status=400)
        
        if not ao.num_affaire.endswith(' - Complement'):
            return JsonResponse({'error': 'Cet AO n\'est pas un complément'}, status=400)
        
        original_num = ao.num_affaire.replace(' - Complement', '').strip()
        try:
            ao_original = AppelOffre.objects.get(num_affaire=original_num, etat_ao='Production terminée')
        except AppelOffre.DoesNotExist:
            return JsonResponse({'error': 'AO original non trouvé'}, status=400)
        
        # === 1. On garde intacte la production principale de l'original ===
        # Rien à faire : les champs date_*_prod restent ceux de l'original (ex: 3-7 novembre)

        # === 2. On copie la phase "Complément" (commencer/fin complément) ===
        ao_original.date_debut_prevue_complement = ao.date_debut_prevue_complement or ao_original.date_debut_prevue_complement
        ao_original.date_fin_prevue_complement = ao.date_fin_prevue_complement or ao_original.date_fin_prevue_complement
        ao_original.date_debut_reelle_complement = ao.date_debut_reelle_complement or ao_original.date_debut_reelle_complement
        ao_original.date_fin_reelle_complement = ao.date_fin_reelle_complement or ao_original.date_fin_reelle_complement
        ao_original.commentaire_complement = ao.commentaire_complement or ao_original.commentaire_complement

        # === 3. On copie la PRODUCTION faite sur le complément dans les NOUVEAUX champs dédiés ===
        ao_original.date_debut_prevue_prod_complement = ao.date_debut_prevue_prod or ao_original.date_debut_prevue_prod_complement
        ao_original.date_fin_prevue_prod_complement = ao.date_fin_prevue_prod or ao_original.date_fin_prevue_prod_complement
        ao_original.date_debut_reelle_prod_complement = ao.date_debut_reelle_prod or ao_original.date_debut_reelle_prod_complement
        ao_original.date_fin_reelle_prod_complement = ao.date_fin_reelle_prod or ao_original.date_fin_reelle_prod_complement
        
        if ao.commentaire_prod:
            if ao_original.commentaire_prod_complement:
                ao_original.commentaire_prod_complement += "\n\n" + ao.commentaire_prod
            else:
                ao_original.commentaire_prod_complement = ao.commentaire_prod

        # === 4. Métadonnées de fusion ===
        ao_original.merged_at = timezone.now()
        ao_original.merged_by = user

        # === 5. Marquer le complément comme fusionné ===
        ao.is_merged = True
        ao.merged_at = timezone.now()
        ao.merged_by = user
        ao.is_active = False
        ao.save()
        
        ao_original.save()

        return JsonResponse({
            'success': True,
            'message': 'AO Complément fusionné avec succès. '
                       'La production principale est conservée, '
                       'et toutes les données du complément (phase + production) sont intégrées.',
            'redirect': True
        })

    # Action 2: Enregistrer la livraison réelle
    elif action == 'enregistrer_livraison':
        if ao.etat_ao != 'Production terminée':
            return JsonResponse({'error': 'L\'AO doit être en "Production terminée"'}, status=400)
        
        date_livraison_str = request.POST.get('date_livraison_reelle')
        if not date_livraison_str:
            return JsonResponse({'error': 'La date de livraison est obligatoire'}, status=400)
        
        try:
            # Convertir la date du formulaire
            date_livraison = timezone.make_aware(
                datetime.strptime(date_livraison_str, '%Y-%m-%dT%H:%M')
            )
        except ValueError:
            return JsonResponse({'error': 'Format de date invalide'}, status=400)
        
        # Enregistrer la date de livraison réelle
        ao.date_livraison_reelle = date_livraison
        
        # Passer à l'état "Livraison Validée"
        ao.etat_ao = 'Livraison Validée'
        ao.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Livraison enregistrée. AO passé en "Livraison Validée".',
            'nouvel_etat': ao.etat_ao
        })
    
    # === VALIDATION DE LIVRAISON ===
    elif action in ['valider_livraison', 'non_valider_livraison']:
        if ao.etat_ao != 'Livraison Validée':
            return JsonResponse({'error': 'L\'AO doit être en "Livraison Validée" pour valider la livraison'}, status=400)

        if ao.etat_livraison != 'attente':
            return JsonResponse({'error': 'La livraison a déjà été validée ou refusée'}, status=400)

        if action == 'valider_livraison':
            ao.etat_livraison = 'validee'
            message = 'Livraison validée avec succès !'
        else:  # non_valider_livraison
            ao.etat_ao = 'Livraison Non Validée'
            ao.etat_livraison = 'non_validee'
            message = 'Livraison refusée – AO passé en "Livraison Non Validée"'

        ao.date_validation_livraison = timezone.now()
        ao.validated_by = user
        ao.save()

        return JsonResponse({
            'success': True,
            'message': message,
            'nouvel_etat': ao.etat_ao,
            'etat_livraison': ao.get_etat_livraison_display(),
            'date_validation': ao.date_validation_livraison.strftime('%d/%m/%Y %H:%M') if ao.date_validation_livraison else '—',
            'validated_by': user.get_full_name() or user.username
        })

    # === REPRISE APRÈS LIVRAISON NON VALIDÉE ===
    elif action == 'ok_compris_reprise':
        if ao.etat_ao != 'Livraison Non Validée':
            return JsonResponse({'error': 'L\'AO doit être en "Livraison Non Validée" pour lancer la reprise'}, status=400)

        if ao.etat_livraison != 'non_validee':
            return JsonResponse({'error': 'La livraison doit avoir été refusée pour passer en reprise'}, status=400)

        ao.etat_ao = 'Reprise en cours Mada'
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'AO passé en "Reprise en cours Mada"',
            'nouvel_etat': ao.etat_ao
        })
    
    # Commencer la reprise Mada
    elif action == 'commencer_reprise':
        if ao.etat_ao != 'Reprise en cours Mada':
            return JsonResponse({'error': 'L\'AO doit être en "Reprise en cours Mada"'}, status=400)
        
        ao.date_debut_prevue_reprise = request.POST.get('date_debut_prevue_reprise') or None
        ao.date_fin_prevue_reprise = request.POST.get('date_fin_prevue_reprise') or None
        ao.commentaire_reprise_mada = request.POST.get('commentaire_reprise_mada', '')
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Reprise planifiée avec succès',
            'nouvel_etat': ao.etat_ao
        })

    # Fin de la reprise Mada
    elif action == 'fin_reprise':
        if ao.etat_ao != 'Reprise en cours Mada':
            return JsonResponse({'error': 'L\'AO doit être en "Reprise en cours Mada"'}, status=400)
        
        if not ao.date_debut_prevue_reprise:
            return JsonResponse({'error': 'La reprise doit d\'abord être planifiée'}, status=400)
        
        ao.date_debut_reelle_reprise = request.POST.get('date_debut_reelle_reprise') or timezone.now()
        ao.date_fin_reelle_reprise = request.POST.get('date_fin_reelle_reprise') or timezone.now()
        ao.commentaire_fin_reprise = request.POST.get('commentaire_fin_reprise', '')
        
        # Retour en production après la reprise
        ao.etat_ao = 'Production terminée'
        ao.save()

        return JsonResponse({
            'success': True,
            'message': 'Reprise terminée → Retour en Prod en cours Mada',
            'nouvel_etat': ao.etat_ao
        })

    


    return JsonResponse({'error': 'Action non reconnue'}, status=400)


@require_http_methods(["GET"])
@login_required
def get_prod_by_agence(request):
    agence_id = request.GET.get('agence_id')
    if not agence_id:
        return JsonResponse({'prods': []})
    
    prods = User.objects.filter(
        poste='PROD',
        agence_id=agence_id,
        is_active=True
    ).values('id', 'first_name', 'last_name', 'username')
    
    prod_list = [
        {
            'id': p['id'],
            'name': f"{p['first_name']} {p['last_name']}".strip() or p['username']
        } for p in prods
    ]
    
    return JsonResponse({'prods': prod_list})


@login_required
def export_ao_excel(request, ao_id):
    ao = get_object_or_404(AppelOffre, id=ao_id)

    wb = Workbook()
    ws = wb.active
    ws.title = f"AO_{ao.num_affaire[:30]}"

    # Styles (inchangés)
    bold_white = Font(bold=True, color="FFFFFF")
    bold_black = Font(bold=True)
    fill_gray = PatternFill('solid', fgColor="808080")
    thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
    align_right = Alignment(horizontal='right')
    align_center = Alignment(horizontal='center', vertical='center')

    # Logo (inchangé)
    logo_path = os.path.join(settings.MEDIA_ROOT, 'logo_parera', 'logo.png')
    current_row = 1
    if os.path.exists(logo_path):
        img = Image(logo_path)
        img.width = 300
        img.height = 120
        ws.merge_cells('A1:B4')
        ws.add_image(img, 'A1')
        for i in range(1, 5):
            ws.row_dimensions[i].height = 30
        logo_cell = ws['A1']
        logo_cell.border = thin_border
        logo_cell.fill = PatternFill('solid', fgColor="FFFFFF")
        logo_cell.alignment = align_center
        current_row = 5

    def add_row(label, value='', is_section=False):
        nonlocal current_row
        ws.cell(row=current_row, column=1).value = label
        ws.cell(row=current_row, column=2).value = value
        for col in [1, 2]:
            ws.cell(row=current_row, column=col).border = thin_border
        if is_section:
            ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=2)
            merged_cell = ws.cell(row=current_row, column=1)
            merged_cell.value = label
            merged_cell.font = bold_white
            merged_cell.fill = fill_gray
            merged_cell.alignment = align_center
        else:
            ws.cell(row=current_row, column=1).alignment = align_right
            ws.cell(row=current_row, column=1).font = bold_black
        current_row += 1

    # === FONCTION DE CALCUL DES JOURS OUVRÉS ===
    def calculate_business_duration(start_dt, end_dt):
        """
        Calcule la durée en jours ouvrés (lundi à vendredi) entre deux datetime.
        Retourne une chaîne formatée : "X jours Yh Zm"
        """
        if not start_dt or not end_dt:
            return '—'

        # Assurer que les dates sont timezone-aware ou naive de manière cohérente
        if start_dt.tzinfo and end_dt.tzinfo:
            start = start_dt
            end = end_dt
        else:
            start = start_dt.replace(tzinfo=None)
            end = end_dt.replace(tzinfo=None)

        if end < start:
            return '—'

        total_seconds = int((end - start).total_seconds())
        days = total_seconds // 86400
        hours = (total_seconds % 86400) // 3600
        minutes = (total_seconds % 3600) // 60

        # Compter les jours ouvrés
        current = start.date()
        end_date = end.date()
        business_days = 0

        while current <= end_date:
            if current.weekday() < 5:  # 0-4 = lundi à vendredi
                business_days += 1
            current += timedelta(days=1)

        # Si la durée est < 1 jour, on garde juste les heures/minutes
        if business_days <= 1:
            if hours == 0 and minutes == 0:
                return "0 minute"
            elif hours == 0:
                return f"{minutes} minute{'s' if minutes > 1 else ''}"
            elif minutes == 0:
                return f"{hours}h"
            else:
                return f"{hours}h {minutes}m"
        else:
            # Soustraire 1 jour si le dernier jour n'est pas complet ? Non, on garde tel quel
            # Mais on affiche les jours ouvrés + reste heures/minutes
            if hours == 0 and minutes == 0:
                return f"{business_days} jour{'s' if business_days > 1 else ''}"
            elif minutes == 0:
                return f"{business_days} jour{'s' if business_days > 1 else ''} {hours}h"
            else:
                return f"{business_days} jour{'s' if business_days > 1 else ''} {hours}h {minutes}m"

    # === Contenu ===
    add_row("DÉTAILS APPEL D'OFFRE", ao.num_affaire, is_section=True)
    add_row("", "")

    add_row("Informations générales", is_section=True)
    add_row("Nom de l'affaire", ao.nom_affaire or ao.num_affaire)
    add_row("État actuel", ao.get_etat_ao_display())
    add_row("Détail état", ao.get_etat_detail_display() if ao.etat_detail else "Normal")
    add_row("Agence", ao.agence.name if ao.agence else '—')
    add_row("Responsable CA", ao.resp_ca.get_full_name() if ao.resp_ca else '—')
    add_row("Responsable Commercial", ao.resp_com.get_full_name() if ao.resp_com else '—')
    add_row("Intervention Mada", ao.intervention_mada)
    add_row("Date début AO", ao.date_debut_ao.strftime('%d/%m/%Y') if ao.date_debut_ao else '—')
    add_row("Date fin AO", ao.date_fin_ao.strftime('%d/%m/%Y') if ao.date_fin_ao else '—')
    # add_row("Montant", f"{ao.montant} €" if ao.montant else '—')
    add_row("Description", ao.description or '—')
    add_row("", "")

    add_row("Statut de Fusion", is_section=True)
    fusionne = ao.is_merged or ao.date_debut_reelle_complement or ao.date_debut_reelle_prod_complement
    add_row("Fusionné", "OUI" if fusionne else "NON")
    add_row("Date de fusion", ao.merged_at.strftime('%d/%m/%Y %H:%M') if ao.merged_at else '—')
    add_row("Fusionné par", ao.merged_by.get_full_name() if ao.merged_by else '—')
    add_row("", "")

    # Terrain France
    if ao.agence_prod_tf or ao.resp_prod_tf or ao.date_debut_prevue_tf:
        add_row("Terrain France", is_section=True)
        add_row("Agence Prod TF", ao.agence_prod_tf.name if ao.agence_prod_tf else '—')
        add_row("Responsable Prod TF", ao.resp_prod_tf.get_full_name() if ao.resp_prod_tf else '—')
        add_row("Date début prévue", ao.date_debut_prevue_tf.strftime('%d/%m/%Y %H:%M') if ao.date_debut_prevue_tf else '—')
        add_row("Date fin prévue", ao.date_fin_prevue_tf.strftime('%d/%m/%Y %H:%M') if ao.date_fin_prevue_tf else '—')
        add_row("Date début réelle", ao.date_debut_reelle_tf.strftime('%d/%m/%Y %H:%M') if ao.date_debut_reelle_tf else '—')
        add_row("Date fin réelle", ao.date_fin_reelle_tf.strftime('%d/%m/%Y %H:%M') if ao.date_fin_reelle_tf else '—')
        add_row("Durée réelle (jours ouvrés)", calculate_business_duration(ao.date_debut_reelle_tf, ao.date_fin_reelle_tf))
        add_row("Infos supplémentaires", ao.infosup_tf or '—')
        add_row("Commentaire", ao.commentaire_tf or '—')
        add_row("", "")

    # Traitement France
    if ao.resp_prod_trait or ao.date_debut_prevue_trait:
        add_row("Traitement France", is_section=True)
        add_row("Responsable Prod Traitement", ao.resp_prod_trait.get_full_name() if ao.resp_prod_trait else '—')
        add_row("Date début prévue", ao.date_debut_prevue_trait.strftime('%d/%m/%Y %H:%M') if ao.date_debut_prevue_trait else '—')
        add_row("Date fin prévue", ao.date_fin_prevue_trait.strftime('%d/%m/%Y %H:%M') if ao.date_fin_prevue_trait else '—')
        add_row("Date début réelle", ao.date_debut_reelle_trait.strftime('%d/%m/%Y %H:%M') if ao.date_debut_reelle_trait else '—')
        add_row("Date fin réelle", ao.date_fin_reelle_trait.strftime('%d/%m/%Y %H:%M') if ao.date_fin_reelle_trait else '—')
        add_row("Durée réelle (jours ouvrés)", calculate_business_duration(ao.date_debut_reelle_trait, ao.date_fin_reelle_trait))
        add_row("Infos supplémentaires", ao.infosup_trait or '—')
        add_row("Commentaire", ao.commentaire_trait or '—')
        add_row("", "")

    # Envoi à Mada (pas de durée ici)
    if ao.date_envoie or ao.resp_prod_envoie:
        add_row("Envoi à Mada", is_section=True)
        add_row("Responsable Prod Envoi", ao.resp_prod_envoie.get_full_name() if ao.resp_prod_envoie else '—')
        add_row("Date d'envoi", ao.date_envoie.strftime('%d/%m/%Y %H:%M') if ao.date_envoie else '—')
        add_row("Date livraison prévue", ao.date_livraison_prevue.strftime('%d/%m/%Y') if ao.date_livraison_prevue else '—')
        add_row("Infos supplémentaires", ao.infosup_envoie or '—')
        add_row("Commentaire", ao.commentaire_envoie or '—')
        add_row("", "")

    # Phase de Complément (Reprise)
    if ao.date_debut_prevue_complement or ao.date_debut_reelle_complement or ao.commentaire_complement:
        add_row("Phase de Complément (Reprise)", is_section=True)
        add_row("Date début prévue", ao.date_debut_prevue_complement.strftime('%d/%m/%Y %H:%M') if ao.date_debut_prevue_complement else '—')
        add_row("Date fin prévue", ao.date_fin_prevue_complement.strftime('%d/%m/%Y %H:%M') if ao.date_fin_prevue_complement else '—')
        add_row("Date début réelle", ao.date_debut_reelle_complement.strftime('%d/%m/%Y %H:%M') if ao.date_debut_reelle_complement else '—')
        add_row("Date fin réelle", ao.date_fin_reelle_complement.strftime('%d/%m/%Y %H:%M') if ao.date_fin_reelle_complement else '—')
        add_row("Durée réelle (jours ouvrés)", calculate_business_duration(ao.date_debut_reelle_complement, ao.date_fin_reelle_complement))
        add_row("Commentaire", ao.commentaire_complement or '—')
        add_row("", "")

    # Production du Complément
    if ao.date_debut_prevue_prod_complement or ao.date_debut_reelle_prod_complement:
        add_row("Production du Complément", is_section=True)
        add_row("Date début prévue", ao.date_debut_prevue_prod_complement.strftime('%d/%m/%Y %H:%M') if ao.date_debut_prevue_prod_complement else '—')
        add_row("Date fin prévue", ao.date_fin_prevue_prod_complement.strftime('%d/%m/%Y %H:%M') if ao.date_fin_prevue_prod_complement else '—')
        add_row("Date début réelle", ao.date_debut_reelle_prod_complement.strftime('%d/%m/%Y %H:%M') if ao.date_debut_reelle_prod_complement else '—')
        add_row("Date fin réelle", ao.date_fin_reelle_prod_complement.strftime('%d/%m/%Y %H:%M') if ao.date_fin_reelle_prod_complement else '—')
        add_row("Durée réelle (jours ouvrés)", calculate_business_duration(ao.date_debut_reelle_prod_complement, ao.date_fin_reelle_prod_complement))
        add_row("Commentaire", ao.commentaire_prod_complement or '—')
        add_row("", "")

    # Production Mada Principale
    if ao.date_debut_prevue_prod or ao.date_debut_reelle_prod:
        add_row("Production Mada Principale", is_section=True)
        add_row("Date début prévue", ao.date_debut_prevue_prod.strftime('%d/%m/%Y %H:%M') if ao.date_debut_prevue_prod else '—')
        add_row("Date fin prévue", ao.date_fin_prevue_prod.strftime('%d/%m/%Y %H:%M') if ao.date_fin_prevue_prod else '—')
        add_row("Date début réelle", ao.date_debut_reelle_prod.strftime('%d/%m/%Y %H:%M') if ao.date_debut_reelle_prod else '—')
        add_row("Date fin réelle", ao.date_fin_reelle_prod.strftime('%d/%m/%Y %H:%M') if ao.date_fin_reelle_prod else '—')
        add_row("Durée réelle (jours ouvrés)", calculate_business_duration(ao.date_debut_reelle_prod, ao.date_fin_reelle_prod))
        add_row("Commentaire", ao.commentaire_prod or '—')
        add_row("", "")

    # Livraison
    add_row("Livraison", is_section=True)
    add_row("Date livraison prévue", ao.date_livraison_prevue.strftime('%d/%m/%Y') if ao.date_livraison_prevue else '—')
    add_row("Date livraison réelle", ao.date_livraison_reelle.strftime('%d/%m/%Y %H:%M') if ao.date_livraison_reelle else '—')
    add_row("État de livraison", ao.get_etat_ao_display() if ao.etat_ao in ['Livraison Validée', 'Livraison Non Validée'] else 'En attente')
    add_row("", "")

    # Réception et Reprise (inchangés)
    if ao.commentaire_reception:
        add_row("Réception des données en France", is_section=True)
        add_row("Commentaire réception", ao.commentaire_reception)
        add_row("", "")

    if ao.commentaire_reprise:
        add_row("Reprise", is_section=True)
        add_row("Commentaire reprise", ao.commentaire_reprise)
        add_row("", "")

    # Historique
    add_row("Historique des transitions", is_section=True)
    add_row("Transition Gagné", ao.date_transition_gagne.strftime('%d/%m/%Y %H:%M') if ao.date_transition_gagne else '—')
    add_row("Transition Terrain France", ao.date_transition_tf.strftime('%d/%m/%Y %H:%M') if ao.date_transition_tf else '—')
    add_row("Création", ao.created_at.strftime('%d/%m/%Y %H:%M') if ao.created_at else '—')
    add_row("Dernière modification", ao.updated_at.strftime('%d/%m/%Y %H:%M') if ao.updated_at else '—')
    add_row("", "")

    ws.column_dimensions['A'].width = 45
    ws.column_dimensions['B'].width = 65

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    safe_num = ao.num_affaire.replace(' ', '_').replace('/', '-')
    filename = f"AO_{safe_num}_{datetime.now().strftime('%Y%m%d')}.xlsx"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    wb.save(response)
    return response



@login_required
def commercial_view(request):
    """Render commercial dashboard."""
    context = {
        'user': request.user,
        'agencies': Agency.objects.all(),
        'tasks': get_tasks_for_poste('COMM'),
    }
    return render(request, 'Agences/poste/commercial.html', context)

@login_required
def ca_view(request):
    """Render CA dashboard."""
    context = {
        'user': request.user,
        'agencies': Agency.objects.all(),
        'tasks': get_tasks_for_poste('CA'),
    }
    return render(request, 'Agences/poste/ca.html', context)

@login_required
def prod_view(request):
    """Render Prod dashboard."""
    context = {
        'user': request.user,
        'agencies': Agency.objects.all(),
        'tasks': get_tasks_for_poste('PROD'),
    }
    return render(request, 'Agences/poste/prod.html', context)

@login_required
def kanban_view(request):
    user = request.user
    user_poste = user.poste

    # Base queryset avec TOUTES les relations nécessaires
    base_qs = AppelOffre.objects.filter(
        intervention_mada='Oui',
        is_active=True
    ).select_related(
        'agence',
        'resp_ca',
        'resp_com',
        'agence_prod_tf',
        'resp_prod_tf',
        'resp_prod_trait',
        'resp_prod_envoie'
    )

    etats_visibles = []
    appel_offres = base_qs  # Par défaut

    if user_poste == 'COMM':
        etats_visibles = ['En cours', 'Gagné', 'Perdu']
        appel_offres = base_qs.filter(resp_com=user)

    elif user_poste == 'CA':
        etats_visibles = [
            'AO Gagné', 'Terrain France', 'Traitement France',
            'Envoi des données à Mada', 'Réception des données en France',
            'Envoi de reprise en France', 'Constat', 'AO Complément',
            'Prod en cours Mada', 'Production terminée',
            'Reprise en cours Mada', 'Reprise en cours Mada',
            'Livraison Validée', 'Livraison Non Validée'
        ]

        # Filtre spécial pour les CA : inclut "Gagné" comme "AO Gagné"
        appel_offres = base_qs.filter(
            resp_ca=user
        ).filter(
            Q(etat_ao__in=etats_visibles) | Q(etat_ao='Gagné')
        )

    elif user_poste == 'PROD':
        etats_visibles = [task[0] for task in POSTE_TASKS]
    else:
        etats_visibles = [task[0] for task in POSTE_TASKS]

    # Filtre par état visible (sauf pour CA déjà filtré)
    if user_poste != 'CA':
        appel_offres = appel_offres.filter(etat_ao__in=etats_visibles)

    # === Filtres additionnels (recherche, agence, etc.) ===
    if request.GET:
        if request.GET.getlist('agencies'):
            appel_offres = appel_offres.filter(agence_id__in=request.GET.getlist('agencies'))

        if request.GET.getlist('resp_com'):
            appel_offres = appel_offres.filter(resp_com_id__in=request.GET.getlist('resp_com'))

        if request.GET.getlist('resp_ca'):
            appel_offres = appel_offres.filter(resp_ca_id__in=request.GET.getlist('resp_ca'))

        if request.GET.getlist('etat_ao'):
            if user_poste == 'CA':
                etats_filtres = set()
                for etat in request.GET.getlist('etat_ao'):
                    if etat == 'AO Gagné':
                        etats_filtres.update(['AO Gagné', 'Gagné'])
                    else:
                        etats_filtres.add(etat)
                etats_filtres = etats_filtres & (set(etats_visibles) | {'Gagné'})
            else:
                etats_filtres = set(request.GET.getlist('etat_ao')) & set(etats_visibles)

            if etats_filtres:
                appel_offres = appel_offres.filter(etat_ao__in=etats_filtres)

        if request.GET.get('num_affaire'):
            appel_offres = appel_offres.filter(num_affaire__icontains=request.GET.get('num_affaire'))

    # Tri
    appel_offres = appel_offres.order_by('date_debut_ao')

    # Tâches à afficher selon le poste
    poste_tasks_a_afficher = []
    if user_poste == 'COMM':
        poste_tasks_a_afficher = POSTE_TASKS[:3]
    elif user_poste == 'CA':
        poste_tasks_a_afficher = POSTE_TASKS[3:]
    elif user_poste == 'PROD':
        poste_tasks_a_afficher = POSTE_TASKS
    else:
        poste_tasks_a_afficher = POSTE_TASKS

    context = {
        'appel_offres': appel_offres,
        'poste_tasks': poste_tasks_a_afficher,
        'user_poste': user_poste,
        'user': user,
        'agencies': Agency.objects.all(),
        'comm_users': User.objects.filter(poste='COMM', is_active=True).order_by('first_name'),
        'ca_users': User.objects.filter(poste='CA', is_active=True).order_by('first_name'),
        'prod_users': User.objects.filter(poste='PROD', is_active=True).order_by('first_name'),
        'selected_agencies': request.GET.getlist('agencies'),
        'selected_resp_com': request.GET.getlist('resp_com'),
        'selected_resp_ca': request.GET.getlist('resp_ca'),
        'selected_resp_prod': request.GET.getlist('resp_prod'),
        'selected_etat_ao': request.GET.getlist('etat_ao'),
        'selected_num_affaire': request.GET.get('num_affaire', ''),
        'now': timezone.now(),
    }

    return render(request, 'Agences/vue/Kanban.html', context)


@login_required
def calendrier_view(request):
    """Calendar view."""
    tasks = get_tasks_for_poste(request.user.poste)
    appel_offres = AppelOffre.objects.filter(intervention_mada='Oui')
    return render(request, 'Agences/vue/Calendrier.html', {
        'tasks': tasks, 
        'appel_offres': appel_offres
    })

@login_required
def gantt_view(request):
    """Gantt view."""
    tasks = get_tasks_for_poste(request.user.poste)
    appel_offres = AppelOffre.objects.filter(intervention_mada='Oui')
    return render(request, 'Agences/vue/Gantt.html', {
        'tasks': tasks, 
        'appel_offres': appel_offres
    })

@login_required
def timeline_view(request):
    """Timeline view."""
    tasks = get_tasks_for_poste(request.user.poste)
    appel_offres = AppelOffre.objects.filter(intervention_mada='Oui')
    return render(request, 'Agences/vue/Timeline.html', {
        'tasks': tasks, 
        'appel_offres': appel_offres
    })

@login_required
def filtre_view(request):
    """Vue pour tester le filtre seul."""
    context = {
        'agencies': Agency.objects.all(),
        'users': User.objects.filter(is_active=True),
        'poste_choices': User.Poste.choices,
        'selected_agencies': request.GET.getlist('agencies'),
        'selected_postes': request.GET.getlist('postes'),
        'selected_users': request.GET.getlist('users'),
    }
    return render(request, 'Agences/filtre/filtre.html', context)

# API Viewsets
class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_staff:
            return User.objects.all()
        return User.objects.filter(id=self.request.user.id)

class AgencyViewSet(viewsets.ModelViewSet):
    queryset = Agency.objects.all()
    serializer_class = AgencySerializer
    permission_classes = [permissions.IsAuthenticated]

class PrestationTypeViewSet(viewsets.ModelViewSet):
    queryset = PrestationType.objects.all()
    serializer_class = PrestationTypeSerializer
    permission_classes = [permissions.IsAuthenticated]