from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import User, Agency, PrestationType
# Importe AppelOffres quand tu l'ajoutes au models.py
# from .models import AppelOffres

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    prestation_types = serializers.PrimaryKeyRelatedField(
        many=True, queryset=PrestationType.objects.all(), required=False
    )
    # Pour l'affichage, on peut ajouter des computed fields si besoin
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name', 'full_name',
            'poste', 'agence', 'photo', 'prestation_types', 'date_joined', 'is_active'
        ]
        read_only_fields = ['id', 'date_joined', 'is_active', 'poste', 'agence']  # Ajouté poste et agence pour sécurité

    def get_full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}".strip()

    def create(self, validated_data):
        # Custom create pour inscription : inactive par défaut, password hashé
        prestation_data = validated_data.pop('prestation_types', [])
        user = User.objects.create_user(**validated_data)
        user.is_active = False  # Attente validation admin
        user.save()
        if prestation_data:
            user.prestation_types.set(prestation_data)
        return user

    def update(self, instance, validated_data):
        # Mise à jour sans toucher is_active/poste/agence (sécurité)
        prestation_data = validated_data.pop('prestation_types', None)
        for attr, value in validated_data.items():
            if attr == 'password':
                instance.set_password(value)
            elif attr not in ['is_active', 'poste', 'agence']:
                setattr(instance, attr, value)
        instance.save()
        if prestation_data is not None:
            if prestation_data:
                instance.prestation_types.set(prestation_data)
            else:
                instance.prestation_types.clear()
        return instance


class AgencySerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()
    members = serializers.StringRelatedField(many=True, read_only=True)  # Juste usernames

    class Meta:
        model = Agency
        fields = ['id', 'name', 'color', 'created_at', 'created_by', 'member_count', 'members']
        read_only_fields = ['created_at', 'created_by', 'member_count']

    def get_member_count(self, obj):
        return obj.member_count()


class PrestationTypeSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()
    users = serializers.StringRelatedField(many=True, read_only=True)  # Juste usernames

    class Meta:
        model = PrestationType
        fields = ['id', 'name', 'created_at', 'created_by', 'member_count', 'users']
        read_only_fields = ['created_at', 'created_by', 'member_count']

    def get_member_count(self, obj):
        return obj.member_count()
    
