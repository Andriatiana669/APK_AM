// Effets visuels sur les cartes d'agence
document.addEventListener('DOMContentLoaded', function() {
    const agencyCards = document.querySelectorAll('.agency-card');
    agencyCards.forEach(card => {
        card.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-5px)';
            this.style.transition = 'transform 0.3s ease, box-shadow 0.3s ease';
        });
        card.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0)';
        });
    });
});