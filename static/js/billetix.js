/* =====================================================
   BilletiX — Global JS
   ===================================================== */

'use strict';

// ─── Notification unread count ──────────────────────
(function initNotifBadge() {
  const links = document.querySelectorAll('a[href*="notifications"]');
  if (!links.length) return;
  fetch('/notifications/unread-count/', { credentials: 'same-origin' })
    .then(r => r.json())
    .then(data => {
      if (data.count > 0) {
        links.forEach(link => {
          const badge = document.createElement('span');
          badge.className = 'notif-badge';
          badge.textContent = data.count;
          badge.style.cssText = 'background:var(--red);color:#fff;font-size:.6rem;font-weight:700;padding:.1rem .35rem;border-radius:999px;margin-left:.3rem;vertical-align:middle';
          link.appendChild(badge);
        });
      }
    }).catch(() => {});
})();

// ─── Toast auto-dismiss ─────────────────────────────
document.querySelectorAll('[data-toast]').forEach(el => {
  setTimeout(() => {
    el.style.transition = 'opacity .5s';
    el.style.opacity = '0';
    setTimeout(() => el.remove(), 500);
  }, 4500);
});

// ─── Navbar scroll effect ───────────────────────────
(function initNavScroll() {
  const nav = document.querySelector('.navbar');
  if (!nav) return;
  window.addEventListener('scroll', () => {
    nav.style.background = window.scrollY > 20
      ? 'rgba(5,5,10,.95)'
      : 'rgba(5,5,10,.7)';
  }, { passive: true });
})();

// ─── Favorite toggle with localStorage ──────────────
(function initFavorites() {
  const STORAGE_KEY = 'billetix_favorites';
  const getFavs = () => JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
  const saveFavs = (favs) => localStorage.setItem(STORAGE_KEY, JSON.stringify(favs));

  document.querySelectorAll('.event-card-fav').forEach(btn => {
    const card = btn.closest('[data-event-id]');
    if (!card) return;
    const id = card.dataset.eventId;
    const favs = getFavs();
    if (favs.includes(id)) {
      btn.textContent = '♥';
      btn.classList.add('active');
    }
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      const favs = getFavs();
      const idx = favs.indexOf(id);
      if (idx === -1) {
        favs.push(id);
        btn.textContent = '♥';
        btn.classList.add('active');
      } else {
        favs.splice(idx, 1);
        btn.textContent = '♡';
        btn.classList.remove('active');
      }
      saveFavs(favs);
    });
  });
})();

// ─── Smooth category filter ──────────────────────────
(function initCategoryFilter() {
  document.querySelectorAll('.cat-pill[data-filter]').forEach(pill => {
    pill.addEventListener('click', (e) => {
      if (pill.tagName === 'BUTTON') {
        e.preventDefault();
        const filter = pill.dataset.filter;
        document.querySelectorAll('.cat-pill').forEach(p => p.classList.remove('active'));
        pill.classList.add('active');
        document.querySelectorAll('[data-category]').forEach(card => {
          card.style.display = (!filter || filter === 'all' || card.dataset.category === filter)
            ? '' : 'none';
        });
      }
    });
  });
})();

// ─── Image lazy loading fallback ────────────────────
document.querySelectorAll('img[loading="lazy"]').forEach(img => {
  img.addEventListener('error', () => {
    img.style.display = 'none';
  });
});

// ─── Form loading state ─────────────────────────────
document.querySelectorAll('form[data-loading]').forEach(form => {
  form.addEventListener('submit', () => {
    const btn = form.querySelector('[type=submit]');
    if (btn) {
      btn.disabled = true;
      btn.dataset.originalText = btn.innerHTML;
      btn.innerHTML = '⏳ Traitement…';
    }
  });
});

// ─── Copy to clipboard utility ──────────────────────
window.copyToClipboard = function(text, btn) {
  navigator.clipboard.writeText(text).then(() => {
    if (btn) {
      const orig = btn.textContent;
      btn.textContent = '✓ Copié !';
      setTimeout(() => { btn.textContent = orig; }, 2000);
    }
  });
};

// ─── Share event ────────────────────────────────────
window.shareEvent = function(title, url) {
  if (navigator.share) {
    navigator.share({ title, url }).catch(() => {});
  } else {
    copyToClipboard(url);
  }
};

// ─── Format price ────────────────────────────────────
window.formatMAD = function(amount) {
  return new Intl.NumberFormat('fr-MA', { style: 'decimal', minimumFractionDigits: 0 }).format(amount) + ' MAD';
};
