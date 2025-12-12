document.addEventListener('DOMContentLoaded', function () {
    // Auto-dismiss alerts
    setTimeout(function () {
        var alerts = document.querySelectorAll('.alert');
        alerts.forEach(function (alert) {
            var bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);

    // Highlight active sidebar link
    var currentPath = window.location.pathname;
    var navLinks = document.querySelectorAll('.sidebar .nav-link');
    navLinks.forEach(function (link) {
        if (link.getAttribute('href') === currentPath) {
            link.classList.add('active');
        }
    });

    // Add smooth transitions
    var cards = document.querySelectorAll('.card');
    cards.forEach(function (card) {
        card.style.transition = 'all 0.3s ease';
    });
});