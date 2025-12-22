import os
from datetime import datetime
from django.core.management.base import BaseCommand
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from Agences.models import POSTE_TASKS, Agency, User

class Command(BaseCommand):
    help = 'Crée un modèle Excel pour l\'importation d\'appels d\'offre'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--output',
            type=str,
            default='modele_appel_offre.xlsx',
            help='Nom du fichier de sortie'
        )
    
    def handle(self, *args, **options):
        output_filename = options['output']
        
        # Créer le répertoire static/templates s'il n'existe pas
        static_dir = os.path.join('static', 'templates')
        os.makedirs(static_dir, exist_ok=True)
        file_path = os.path.join(static_dir, output_filename)
        
        # Créer le classeur Excel
        wb = Workbook()
        ws = wb.active
        ws.title = "Import Appels d'Offre"
        
        # Styles
        header_font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
        header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
        center_alignment = Alignment(horizontal='center', vertical='center')
        
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # En-têtes
        headers = [
            "num_affaire",
            "intervention_mada (Oui/Non)",
            "etat_ao",
            "date_debut_ao",
            "date_fin_ao",
            "agence",
            "resp_ca (username)",
            "resp_com (username)"
        ]
        
        descriptions = [
            "Numéro unique de l'affaire",
            "'Oui' si intervention à Madagascar",
            "État de l'appel d'offre",
            "Date et heure de début",
            "Date et heure de fin",
            "Nom de l'agence",
            "Nom d'utilisateur du responsable CA",
            "Nom d'utilisateur du responsable Commercial"
        ]
        
        # Écrire les en-têtes et descriptions
        for col, (header, desc) in enumerate(zip(headers, descriptions), start=1):
            # En-tête
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_alignment
            cell.border = thin_border
            
            # Description (ligne 2)
            desc_cell = ws.cell(row=2, column=col, value=desc)
            desc_cell.font = Font(italic=True, color='666666')
            desc_cell.alignment = Alignment(wrap_text=True)
            desc_cell.border = thin_border
        
        # Exemples de données
        examples = [
            {
                'num_affaire': 'AO-2024-001',
                'intervention_mada': 'Oui',
                'etat_ao': 'En cours',
                'date_debut_ao': '2024-01-15 09:00',
                'date_fin_ao': '2024-02-15 18:00',
                'agence': 'Paris Centre',
                'resp_ca': 'jean.dupont',
                'resp_com': 'marie.martin'
            },
            {
                'num_affaire': 'AO-2024-002',
                'intervention_mada': 'Non',
                'etat_ao': 'Gagné',
                'date_debut_ao': '2024-01-20 10:00',
                'date_fin_ao': '2024-01-30 17:00',
                'agence': 'Lyon Sud',
                'resp_ca': 'pierre.durand',
                'resp_com': 'sophie.leroy'
            },
            {
                'num_affaire': 'AO-2024-003',
                'intervention_mada': 'Oui',
                'etat_ao': 'AO Gagné',
                'date_debut_ao': '15/01/2024 14:30',
                'date_fin_ao': '15/03/2024 16:00',
                'agence': 'Marseille Ouest',
                'resp_ca': 'alexandre.moreau',
                'resp_com': 'julie.petit'
            }
        ]
        
        # Ajouter les exemples
        for row_idx, example in enumerate(examples, start=3):
            ws.cell(row=row_idx, column=1, value=example['num_affaire']).border = thin_border
            ws.cell(row=row_idx, column=2, value=example['intervention_mada']).border = thin_border
            ws.cell(row=row_idx, column=3, value=example['etat_ao']).border = thin_border
            ws.cell(row=row_idx, column=4, value=example['date_debut_ao']).border = thin_border
            ws.cell(row=row_idx, column=5, value=example['date_fin_ao']).border = thin_border
            ws.cell(row=row_idx, column=6, value=example['agence']).border = thin_border
            ws.cell(row=row_idx, column=7, value=example['resp_ca']).border = thin_border
            ws.cell(row=row_idx, column=8, value=example['resp_com']).border = thin_border
        
        # Ajouter une feuille avec les valeurs possibles
        ws_help = wb.create_sheet(title="Valeurs possibles")
        
        # États AO possibles
        ws_help['A1'] = "États AO possibles :"
        ws_help['A1'].font = Font(bold=True)
        
        for i, (code, label) in enumerate(POSTE_TASKS, start=2):
            ws_help[f'A{i}'] = code
        
        # Ajouter des notes
        note_row = len(POSTE_TASKS) + 3
        ws_help[f'A{note_row}'] = "NOTES IMPORTANTES :"
        ws_help[f'A{note_row}'].font = Font(bold=True, color='FF0000')
        
        notes = [
            "1. Conservez les en-têtes de la première ligne",
            "2. Les 3 premières colonnes sont obligatoires",
            "3. Dates acceptées : AAAA-MM-JJ HH:MM ou JJ/MM/AAAA HH:MM",
            "4. intervention_mada : uniquement 'Oui' ou 'Non'",
            "5. Utilisez les usernames exacts pour resp_ca et resp_com",
            "6. Pour l'agence, utilisez le nom exact de l'agence",
            "7. Le num_affaire doit être unique",
            "8. Sauvegardez au format .xlsx"
        ]
        
        for i, note in enumerate(notes, start=1):
            ws_help[f'A{note_row + i}'] = note
        
        # Ajuster les largeurs de colonnes
        for col in range(1, 9):
            col_letter = get_column_letter(col)
            if col == 3:  # etat_ao
                ws.column_dimensions[col_letter].width = 30
            elif col in [4, 5]:  # dates
                ws.column_dimensions[col_letter].width = 20
            else:
                ws.column_dimensions[col_letter].width = 15
        
        # Sauvegarder
        wb.save(file_path)
        
        self.stdout.write(
            self.style.SUCCESS(f'✅ Modèle Excel créé avec succès : {file_path}')
        )
        self.stdout.write(
            self.style.SUCCESS('📋 Vous pouvez maintenant télécharger et utiliser ce modèle pour importer vos appels d\'offre')
        )