# BilletiX — Plateforme de Billetterie Événementielle Premium

> Stack : Django 5 · Python 3 · DRF · CSS dark premium · SQLite/PostgreSQL

---

## Architecture complète

```
billetix/
│
├── billetix/               ← Config principale Django
│   ├── settings.py         ← Settings (DB, apps, DRF, CORS, email)
│   ├── urls.py             ← Router principal (site + API + admin)
│   └── wsgi.py
│
├── accounts/               ← Authentification & utilisateurs
│   ├── models.py           ← User custom (buyer/organizer/scanner/admin)
│   ├── views.py            ← Login, register, profile, logout
│   ├── forms.py            ← RegisterForm, LoginForm, ProfileForm
│   ├── tests.py            ← Tests unitaires auth
│   └── templates/          ← login.html, register.html, profile.html
│
├── events/                 ← Catalogue événements
│   ├── models.py           ← Category, OrganizerProfile, Event, TicketType
│   ├── views.py            ← home, event_list, event_detail
│   ├── tests.py            ← Tests unitaires + vues
│   ├── management/
│   │   └── commands/
│   │       └── seed_demo.py  ← python manage.py seed_demo
│   └── templates/          ← home.html, list.html, detail.html
│
├── tickets/                ← Achat & gestion billets
│   ├── models.py           ← Order, OrderItem, Ticket (QR signé), PromoCode
│   ├── views.py            ← checkout, process, confirmation, my_tickets
│   ├── tests.py            ← Tests commandes, promo, QR
│   └── templates/          ← checkout.html, confirmation.html, my_tickets.html
│
├── organizer/              ← Espace organisateur
│   ├── models.py           ← KYCDocument, Payout
│   ├── views.py            ← dashboard, event CRUD, scanner_agents
│   ├── forms.py            ← EventForm, OrganizerProfileForm
│   └── templates/          ← dashboard.html, event_form.html, …
│
├── scanner/                ← Contrôle d'accès terrain
│   ├── models.py           ← ScanLog
│   ├── views.py            ← scanner_app, scan_ticket (API), scan_stats
│   └── templates/          ← app.html (mobile-first, simulateur QR)
│
├── payments/               ← Paiements
│   ├── models.py           ← Payment
│   ├── views.py            ← gateway, process_card, refund, webhook
│   └── templates/          ← gateway.html
│
├── api/                    ← REST API v1 (DRF)
│   ├── serializers.py      ← Event, Order, Ticket, User serializers
│   ├── views.py            ← EventViewSet, OrderViewSet, ScanAPI, StatsAPI
│   ├── urls.py             ← /api/v1/…
│   └── tests.py            ← 15 tests API
│
├── dashboard_admin/        ← Back-office administrateur
│   ├── views.py            ← dashboard, users, organizers (KYC), events, orders
│   ├── urls.py             ← /dashboard/…
│   └── templates/          ← dashboard.html, users.html, organizers.html, …
│
├── notifications/          ← Système de notifications
│   ├── models.py           ← Notification, EmailLog
│   ├── views.py            ← list, mark_read, unread_count
│   ├── utils.py            ← send_order_confirmation, send_event_reminder, …
│   └── templates/          ← list.html
│
├── static/
│   ├── css/billetix.css    ← Design system dark premium (variables, composants)
│   └── js/billetix.js      ← JS global (notifs, favoris, navbar, partage)
│
├── templates/
│   └── base/base.html      ← Layout global (nav, footer, messages, scripts)
│
├── media/                  ← Uploads (images événements, QR codes, logos)
├── requirements.txt
├── .env.example
├── .gitignore
├── Procfile
└── README.md
```

---

## Installation rapide

```bash
# 1. Cloner / décompresser le projet
cd billetix

# 2. Créer l'environnement virtuel
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 3. Installer les dépendances
pip install django pillow qrcode djangorestframework django-cors-headers python-decouple whitenoise

# 4. Copier la config
cp .env.example .env

# 5. Migrations
python manage.py makemigrations
python manage.py migrate

# 6. Données de démo (8 événements, 6 comptes, codes promo)
python manage.py seed_demo

# 7. Lancer
python manage.py runserver
```

Ouvrez http://127.0.0.1:8000 🚀

---

## Comptes de démo

| Username     | Password  | Rôle         | Accès direct                      |
|--------------|-----------|--------------|-----------------------------------|
| `admin`      | admin123  | Super-admin  | `/admin/` + `/dashboard/`         |
| `africalive` | org123    | Organisateur | `/organizer/dashboard/`           |
| `soundwave`  | org123    | Organisateur | `/organizer/dashboard/`           |
| `casafest`   | org123    | Organisateur | `/organizer/dashboard/`           |
| `scanner1`   | scan123   | Agent scan   | `/scanner/<event-slug>/`          |
| `buyer1`     | buyer123  | Acheteur     | `/tickets/my-tickets/`            |

**Codes promo actifs :** `SUMMER10` (−10%) · `VIP50` (−50 MAD)

---

## URLs complètes

### Site public
| URL | Description |
|-----|-------------|
| `/` | Homepage dark premium |
| `/events/` | Catalogue avec recherche et filtres |
| `/events/<slug>/` | Détail événement + sélecteur billets |
| `/tickets/<slug>/checkout/` | Tunnel d'achat 3 étapes |
| `/tickets/my-tickets/` | Mes billets |
| `/accounts/login/` | Connexion |
| `/accounts/register/` | Inscription |
| `/accounts/profile/` | Mon profil |
| `/notifications/` | Mes notifications |

### Espace organisateur
| URL | Description |
|-----|-------------|
| `/organizer/setup/` | Créer un compte organisateur |
| `/organizer/dashboard/` | Dashboard analytics |
| `/organizer/events/` | Liste mes événements |
| `/organizer/events/create/` | Créer un événement |
| `/organizer/events/<id>/` | Détail + commandes |
| `/organizer/scanner/` | Lancer l'app scan |

### Administration
| URL | Description | 
|-----|-------------|
| `/dashboard/` | Back-office admin |
| `/dashboard/users/` | Gestion utilisateurs |
| `/dashboard/organizers/` | KYC + validation |
| `/dashboard/events/` | Modération événements |
| `/dashboard/orders/` | Toutes les commandes |
| `/admin/` | Django Admin natif |

### Scanner mobile
| URL | Description |
|-----|-------------|
| `/scanner/<event-slug>/` | App scan mobile |

### API REST v1
| URL | Description |
|-----|-------------|
| `GET /api/v1/events/` | Liste événements paginée |
| `GET /api/v1/events/<slug>/` | Détail + ticket types |
| `GET /api/v1/events/featured/` | Événements à la une |
| `GET /api/v1/events/upcoming/` | Prochains événements |
| `GET /api/v1/categories/` | Toutes les catégories |
| `GET /api/v1/stats/` | Stats publiques plateforme |
| `GET /api/v1/me/` | Mon profil (auth) |
| `GET /api/v1/orders/` | Mes commandes (auth) |
| `POST /api/v1/orders/` | Créer une commande (auth) |
| `GET /api/v1/tickets/` | Mes billets (auth) |
| `POST /api/v1/promos/validate/` | Valider un code promo |
| `POST /api/v1/scanner/scan/` | Scanner un QR code (auth) |
| `GET /api/v1/scanner/stats/<slug>/` | Stats scan temps réel |
| `GET /api/v1/organizer/dashboard/` | Stats organisateur (auth) |

---

## Tests

```bash
# Tous les tests (46 tests)
python manage.py test accounts events tickets api

# Par app
python manage.py test accounts
python manage.py test events
python manage.py test tickets
python manage.py test api

# Avec couverture
coverage run manage.py test
coverage report
coverage html   # → htmlcov/index.html
```

---

## Déploiement production

### Variables d'environnement requises
```bash
SECRET_KEY=<clé-secrète-forte>
DEBUG=False
ALLOWED_HOSTS=billetix.ma,www.billetix.ma
DB_ENGINE=django.db.backends.postgresql
DB_NAME=billetix_db
DB_USER=billetix_user
DB_PASSWORD=<mot-de-passe>
DB_HOST=localhost
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.sendgrid.net
EMAIL_HOST_USER=apikey
EMAIL_HOST_PASSWORD=<sendgrid-api-key>
```

### Railway / Heroku
```bash
git init && git add . && git commit -m "Initial commit"
railway up
# ou
heroku create billetix && git push heroku main
```

### Serveur VPS (Ubuntu)
```bash
gunicorn billetix.wsgi --bind 0.0.0.0:8000 --workers 3
# + Nginx en reverse proxy
# + Certbot pour SSL
```

---

## Fonctionnalités implémentées ✅

| Module | Fonctionnalité |
|--------|----------------|
| 🔐 Auth | Inscription, connexion, profils, rôles (4 niveaux) |
| 🎫 Événements | Catalogue, recherche, filtres, catégories, SEO slugs |
| 🛒 Achat | Tunnel 3 étapes, QR signés, codes promo, frais auto |
| 📊 Organisateur | Dashboard analytics, CRUD événements, types billets |
| 📡 Scanner | App mobile, validation temps réel, mode hors-ligne |
| 💰 Paiements | Gateway, remboursements, webhook |
| 🔔 Notifications | In-app + email transactionnel |
| 🛡️ Admin | KYC, modération, users, commandes, stats globales |
| 🔌 API REST | 14 endpoints DRF, auth, pagination, CORS |
| ✅ Tests | 46 tests unitaires et d'intégration |
| ⚙️ Config | .env, requirements.txt, Procfile, seed_demo |
