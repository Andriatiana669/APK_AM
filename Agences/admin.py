from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import User, Agency, PrestationType


class UserInline(admin.TabularInline):
	model = User
	extra = 0
	fields = ('username', 'email', 'first_name', 'last_name', 'poste', 'is_active')
	readonly_fields = ('date_joined',)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
	fieldsets = (
		(None, {'fields': ('username', 'password')}),
		('Personal info', {'fields': ('first_name', 'last_name', 'email', 'agence', 'poste', 'photo', 'prestation_types')}),
		('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
		('Important dates', {'fields': ('last_login', 'date_joined')}),
	)
	list_display = ('username', 'email', 'first_name', 'last_name', 'poste', 'agence', 'prestation_count', 'last_login')
	filter_horizontal = ('prestation_types',)

	def prestation_count(self, obj):
		return obj.prestation_types.count()
	prestation_count.short_description = 'Nb prestations'
	search_fields = ('username', 'email', 'first_name', 'last_name')


@admin.register(Agency)
class AgencyAdmin(admin.ModelAdmin):
	list_display = ('name', 'created_at', 'created_by', 'member_count_display', 'first_member_display', 'last_member_display')
	readonly_fields = ('created_at', 'created_by', 'member_count_display')
	inlines = [UserInline]

	def member_count_display(self, obj):
		return obj.member_count()
	member_count_display.short_description = 'Nombre de membres'

	def first_member_display(self, obj):
		first = obj.first_member()
		return first.username if first else '—'
	first_member_display.short_description = 'Premier membre'

	def last_member_display(self, obj):
		last = obj.last_member()
		return last.username if last else '—'
	last_member_display.short_description = 'Dernier membre'

	def save_model(self, request, obj, form, change):
		# set created_by on creation
		if not change or not obj.created_by:
			obj.created_by = request.user
		super().save_model(request, obj, form, change)


@admin.register(PrestationType)
class PrestationTypeAdmin(admin.ModelAdmin):
	list_display = ('name', 'created_at', 'created_by', 'member_count_display')
	readonly_fields = ('created_at', 'created_by', 'member_count_display')

	def member_count_display(self, obj):
		return obj.member_count()
	member_count_display.short_description = 'Nombre de membres'

	def save_model(self, request, obj, form, change):
		if not change or not obj.created_by:
			obj.created_by = request.user
		super().save_model(request, obj, form, change)

