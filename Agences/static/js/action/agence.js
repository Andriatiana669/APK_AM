// Petit helper JavaScript pour les statistiques si besoin
document.addEventListener('DOMContentLoaded', function() {
    // Ajout d'effets visuels sur les cartes d'agence
    const agencyCards = document.querySelectorAll('.card');
    agencyCards.forEach(card => {
        card.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-5px)';
            this.style.transition = 'transform 0.3s ease';
        });
        card.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0)';
        });
    });
});