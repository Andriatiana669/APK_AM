// Effets visuels sur les cartes personnes
document.addEventListener('DOMContentLoaded', function() {
    const personCards = document.querySelectorAll('.person-card');
    personCards.forEach(card => {
        card.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-5px)';
        });
        card.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0)';
        });
    
    // Animation pour les badges d'agence
    const agencyBadges = document.querySelectorAll('.badge[style*="background-color"]');
    agencyBadges.forEach(badge => {
        badge.addEventListener('mouseenter', function() {
            this.style.opacity = '0.8';
            this.style.transition = 'opacity 0.2s ease';
        });
        badge.addEventListener('mouseleave', function() {
            this.style.opacity = '1';
        });
    });
});