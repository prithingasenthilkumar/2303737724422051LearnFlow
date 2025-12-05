// Navbar scroll effect
window.addEventListener('scroll', () => {
    const navbar = document.querySelector('.navbar');
    if (window.scrollY > 50) {
        navbar.classList.add('scrolled');
    } else {
        navbar.classList.remove('scrolled');
    }
});

// Smooth scroll for anchor links
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        document.querySelector(this.getAttribute('href')).scrollIntoView({
            behavior: 'smooth'
        });
    });
});

// Add loading states to buttons
document.querySelectorAll('.btn').forEach(btn => {
    btn.addEventListener('click', function() {
        if (this.type === 'submit' && this.dataset.disableAutoLoading !== 'true') {
            this.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Loading...';
            this.disabled = true;
        }
    });
});

document.addEventListener('DOMContentLoaded', () => {
    const loginLink = document.getElementById('loginNavLink');
    const registerLink = document.getElementById('registerNavLink');
    const logoutLink = document.getElementById('logoutNavLink');
    const profileAvatarContainer = document.getElementById('profileAvatarContainer');
    const token = localStorage.getItem('authToken');
    const normalizedPath = window.location.pathname.replace(/\/+$/, '');
    const currentPath = normalizedPath || '/';
    const restrictedPaths = ['/summarizer', '/question-generator', '/generate-questions'];
    
    if (!token && restrictedPaths.includes(currentPath)) {
        const nextDestination = window.location.pathname + window.location.search;
        window.location.href = `/login?next=${encodeURIComponent(nextDestination)}`;
        return;
    }
    
    const showAuthLinks = !token;
    if (loginLink) {
        loginLink.style.display = showAuthLinks ? 'inline-block' : 'none';
    }
    if (registerLink) {
        registerLink.style.display = showAuthLinks ? 'inline-block' : 'none';
    }
    if (logoutLink) {
        logoutLink.style.display = showAuthLinks ? 'none' : 'inline-block';
        logoutLink.addEventListener('click', event => {
            event.preventDefault();
            localStorage.removeItem('authToken');
            localStorage.removeItem('userName');
            const redirect = logoutLink.dataset.redirect || '/';
            window.location.href = redirect;
        });
    }
    
    if (profileAvatarContainer && token) {
        profileAvatarContainer.style.display = 'block';
        loadProfilePicture();
    }
});

function loadProfilePicture() {
    const token = localStorage.getItem('authToken');
    if (!token) return;
    
    fetch('/api/profile', {
        headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
        }
    })
    .then(response => response.json())
    .then(data => {
        updateGlobalAvatar(data.profile_picture);
    })
    .catch(() => {
        updateGlobalAvatar(null);
    });
}

function updateGlobalAvatar(profilePicture) {
    const globalProfileImage = document.getElementById('globalProfileImage');
    const globalDefaultAvatar = document.getElementById('globalDefaultAvatar');
    
    if (globalProfileImage && globalDefaultAvatar) {
        if (profilePicture) {
            globalProfileImage.src = profilePicture;
            globalProfileImage.style.display = 'block';
            globalDefaultAvatar.style.display = 'none';
        } else {
            globalProfileImage.style.display = 'none';
            globalDefaultAvatar.style.display = 'block';
        }
    }
}

// Make loadProfilePicture globally accessible for profile page updates
window.loadProfilePicture = loadProfilePicture;
window.updateGlobalAvatar = updateGlobalAvatar;
window.refreshProfileStats = function() {
    if (typeof loadProfileData === 'function') {
        loadProfileData();
    }
};
