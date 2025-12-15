from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import views

# Create a router for API endpoints
router = DefaultRouter()
router.register(r'users', views.UserViewSet, basename='user')
router.register(r'agencies', views.AgencyViewSet, basename='agency')
router.register(r'prestation-types', views.PrestationTypeViewSet, basename='prestationtype')

urlpatterns = [
    # HTML views
    path('', views.home_view, name='home'),
    path('connexion/', views.connexion_view, name='connexion'),
    path('inscription/', views.inscription_view, name='inscription'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    
    # Poste-specific dashboards
    path('poste/commercial/', views.commercial_view, name='commercial_dashboard'),
    path('poste/ca/', views.ca_view, name='ca_dashboard'),
    path('poste/prod/', views.prod_view, name='prod_dashboard'),
    
    # User management
    path('profil/', views.profil_view, name='profil'),
    path('profil/modifier/', views.modifier_profil_view, name='modifier_profil'),
    path('profile/<int:user_id>/', views.user_profil, name='user_profil'),
    
    # Action
    path('action/agences/', views.agencies_view, name='agences'),
    path('action/switch/', views.switch_view, name='switch'),
    path('action/importation/', views.importation_view, name='importation'),
    
    # Vue views (à implémenter plus tard)
    path('vue/calendrier/', views.calendrier_view, name='calendrier'),
    path('vue/gantt/', views.gantt_view, name='gantt'),
    path('vue/kanban/', views.kanban_view, name='kanban'),
    path('vue/timeline/', views.timeline_view, name='timeline'),

    
    # API endpoints
    path('api/', include(router.urls)),
    path('api/auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # Filtre view
    path('filtre/', views.filtre_view, name='filtre'),

]