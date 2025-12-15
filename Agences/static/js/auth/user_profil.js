document.addEventListener('DOMContentLoaded', function() {
    // Animation pour les badges
    const badges = document.querySelectorAll('.badge');
    badges.forEach(badge => {
        badge.addEventListener('mouseenter', function() {
            this.style.transform = 'scale(1.05)';
            this.style.transition = 'transform 0.2s ease';
        });
        badge.addEventListener('mouseleave', function() {
            this.style.transform = 'scale(1)';
        });
    });
    
    // Message pour les champs en lecture seule
    const readonlyFields = document.querySelectorAll('input[readonly], textarea[readonly]');
    readonlyFields.forEach(field => {
        field.addEventListener('click', function() {
            if (this.hasAttribute('readonly')) {
                const toast = document.createElement('div');
                toast.className = 'position-fixed bottom-0 end-0 p-3';
                toast.innerHTML = `
                    <div class="toast show" role="alert">
                        <div class="toast-header bg-info text-white">
                            <i class="fas fa-info-circle me-2"></i>
                            <strong class="me-auto">Mode consultation</strong>
                            <button type="button" class="btn-close btn-close-white" data-bs-dismiss="toast"></button>
                        </div>
                        <div class="toast-body">
                            Ce profil est en mode lecture seule.
                        </div>
                    </div>
                `;
                document.body.appendChild(toast);
                setTimeout(() => toast.remove(), 3000);
            }
        });
    });
});