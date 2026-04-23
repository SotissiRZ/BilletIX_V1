"""
Management command to populate the database with demo data.
Usage: python manage.py seed_demo
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
import random


class Command(BaseCommand):
    help = 'Popule la base de données avec des données de démonstration'

    def add_arguments(self, parser):
        parser.add_argument('--clear', action='store_true', help='Supprimer les données existantes avant de peupler')

    def handle(self, *args, **options):
        from accounts.models import User
        from events.models import Category, Event, TicketType, OrganizerProfile
        from tickets.models import Order, OrderItem, Ticket, PromoCode

        if options['clear']:
            self.stdout.write('🗑️  Suppression des données existantes…')
            Ticket.objects.all().delete()
            OrderItem.objects.all().delete()
            Order.objects.all().delete()
            Event.objects.all().delete()
            OrganizerProfile.objects.all().delete()
            Category.objects.all().delete()

        self.stdout.write('🌱 Création des catégories…')
        categories_data = [
            ('Concerts', 'concerts', '🎵', '#7c6aff'),
            ('Festivals', 'festivals', '🎪', '#b8ff3e'),
            ('Sport', 'sport', '⚽', '#22d3a0'),
            ('Cinéma', 'cinema', '🎬', '#ff4757'),
            ('Humour', 'humour', '😄', '#ffa726'),
            ('Conférences', 'conferences', '🎓', '#4d9ef5'),
            ('Théâtre', 'theatre', '🎭', '#ff6b9d'),
            ('Expositions', 'expositions', '🎨', '#f5a623'),
        ]
        cats = {}
        for name, slug, icon, color in categories_data:
            cat, _ = Category.objects.get_or_create(
                slug=slug, defaults={'name': name, 'icon': icon, 'color': color}
            )
            cats[slug] = cat
        self.stdout.write(f'   ✓ {len(cats)} catégories créées')

        self.stdout.write('👤 Création des utilisateurs…')

        # Admin
        if not User.objects.filter(username='admin').exists():
            admin = User.objects.create_superuser(
                'admin', 'admin@billetix.ma', 'admin123',
                first_name='Super', last_name='Admin', role='admin'
            )
            self.stdout.write('   ✓ Admin: admin / admin123')

        # Organisateurs
        organizers_data = [
            ('africalive', 'karim@africalive.ma', 'AfricaLive Events', 'Karim', 'Mansouri'),
            ('soundwave', 'nadia@soundwave.ma', 'SoundWave Productions', 'Nadia', 'Drissi'),
            ('casafest', 'omar@casafest.ma', 'CasaFest Organisation', 'Omar', 'Benali'),
        ]
        orgs = []
        for username, email, company, fname, lname in organizers_data:
            if not User.objects.filter(username=username).exists():
                u = User.objects.create_user(
                    username, email, 'org123',
                    first_name=fname, last_name=lname, role='organizer'
                )
                org = OrganizerProfile.objects.create(
                    user=u, company_name=company,
                    description=f'Organisation événementielle premium — {company}',
                    status='approved', commission_rate=3,
                )
                orgs.append(org)
                self.stdout.write(f'   ✓ Organisateur: {username} / org123')
            else:
                try:
                    orgs.append(User.objects.get(username=username).organizer_profile)
                except Exception:
                    pass

        # Scanner agent
        if not User.objects.filter(username='scanner1').exists():
            User.objects.create_user(
                'scanner1', 'scanner@billetix.ma', 'scan123',
                first_name='Rachid', last_name='Belhaj', role='scanner'
            )
            self.stdout.write('   ✓ Scanner: scanner1 / scan123')

        # Acheteur
        if not User.objects.filter(username='buyer1').exists():
            User.objects.create_user(
                'buyer1', 'salma@gmail.com', 'buyer123',
                first_name='Salma', last_name='Aziz', role='buyer'
            )
            self.stdout.write('   ✓ Acheteur: buyer1 / buyer123')

        if not orgs:
            self.stdout.write(self.style.WARNING('Aucun organisateur disponible pour créer les événements.'))
            return

        self.stdout.write('🎫 Création des événements…')
        events_data = [
            {
                'title': 'Afrobeat Night Summer Festival',
                'slug': 'afrobeat-night-summer-festival',
                'cat': 'concerts',
                'org_idx': 0,
                'venue': 'Stade Mohammed V',
                'city': 'Casablanca',
                'days': 20,
                'capacity': 1500,
                'featured': True,
                'tickets': [
                    ('Standard', 'standard', 250, 1050, 1),
                    ('VIP', 'vip', 650, 150, 2),
                    ('Early Bird', 'early_bird', 180, 300, 3),
                ],
            },
            {
                'title': 'Mawazine Festival 2025',
                'slug': 'mawazine-festival-2025',
                'cat': 'festivals',
                'org_idx': 0,
                'venue': 'Esplanade Bouregreg',
                'city': 'Rabat',
                'days': 35,
                'capacity': 5000,
                'featured': True,
                'tickets': [('Entrée Gratuite', 'free', 0, 5000, 1)],
            },
            {
                'title': 'WAC vs Raja — Classique Casablancais',
                'slug': 'wac-vs-raja-classique-casablancais',
                'cat': 'sport',
                'org_idx': 1 % len(orgs),
                'venue': 'Stade Mohammed V',
                'city': 'Casablanca',
                'days': 12,
                'capacity': 40000,
                'featured': True,
                'tickets': [
                    ('Tribune Nord', 'standard', 100, 15000, 1),
                    ('Tribune Honneur', 'vip', 300, 5000, 2),
                    ('Virage', 'standard', 70, 20000, 3),
                ],
            },
            {
                'title': 'Gad Elmaleh — Retour aux sources',
                'slug': 'gad-elmaleh-retour-aux-sources',
                'cat': 'humour',
                'org_idx': 1 % len(orgs),
                'venue': 'Théâtre Mohammed V',
                'city': 'Rabat',
                'days': 28,
                'capacity': 800,
                'featured': True,
                'tickets': [
                    ('Orchestre', 'standard', 350, 500, 1),
                    ('VIP Golden Circle', 'vip', 750, 100, 2),
                    ('Balcon', 'standard', 200, 200, 3),
                ],
            },
            {
                'title': 'Gnawa World Music Festival',
                'slug': 'gnawa-world-music-festival',
                'cat': 'concerts',
                'org_idx': 2 % len(orgs),
                'venue': 'Place El Hedim',
                'city': 'Meknès',
                'days': 55,
                'capacity': 3000,
                'featured': False,
                'tickets': [
                    ('Standard', 'standard', 200, 2500, 1),
                    ('VIP Lounge', 'vip', 500, 500, 2),
                ],
            },
            {
                'title': 'Ciné en Plein Air — Summer Classics',
                'slug': 'cine-plein-air-summer-classics',
                'cat': 'cinema',
                'org_idx': 0,
                'venue': 'Parc de la Ligue Arabe',
                'city': 'Casablanca',
                'days': 18,
                'capacity': 500,
                'featured': False,
                'tickets': [
                    ('Pelouse', 'standard', 80, 400, 1),
                    ('Transats Premium', 'vip', 180, 100, 2),
                ],
            },
            {
                'title': 'Festival Jazz au Chellah',
                'slug': 'festival-jazz-chellah',
                'cat': 'concerts',
                'org_idx': 2 % len(orgs),
                'venue': 'Site archéologique du Chellah',
                'city': 'Rabat',
                'days': 42,
                'capacity': 1200,
                'featured': False,
                'tickets': [
                    ('Entrée Standard', 'standard', 150, 900, 1),
                    ('Pass VIP', 'vip', 450, 300, 2),
                ],
            },
            {
                'title': 'TedX Casablanca 2025',
                'slug': 'tedx-casablanca-2025',
                'cat': 'conferences',
                'org_idx': 1 % len(orgs),
                'venue': 'ESITH Casablanca',
                'city': 'Casablanca',
                'days': 30,
                'capacity': 400,
                'featured': False,
                'tickets': [
                    ('Early Bird', 'early_bird', 200, 100, 1),
                    ('Standard', 'standard', 350, 300, 2),
                ],
            },
        ]

        created_events = []
        for ed in events_data:
            if Event.objects.filter(slug=ed['slug']).exists():
                created_events.append(Event.objects.get(slug=ed['slug']))
                continue
            org = orgs[ed['org_idx']]
            event = Event.objects.create(
                organizer=org,
                category=cats[ed['cat']],
                title=ed['title'],
                slug=ed['slug'],
                description=f"Un événement exceptionnel — {ed['title']}. Rejoignez-nous pour une expérience inoubliable à {ed['venue']}, {ed['city']}. Places limitées, réservez vite !",
                venue_name=ed['venue'],
                venue_address='Avenue Hassan II',
                city=ed['city'],
                start_datetime=timezone.now() + timedelta(days=ed['days']),
                end_datetime=timezone.now() + timedelta(days=ed['days'], hours=4),
                total_capacity=ed['capacity'],
                status='published',
                is_featured=ed['featured'],
            )
            for tname, ttype, tprice, tqty, tpos in ed['tickets']:
                TicketType.objects.create(
                    event=event, name=tname, type=ttype,
                    price=tprice, quantity=tqty,
                    is_active=True, position=tpos,
                )
            created_events.append(event)

        self.stdout.write(f'   ✓ {len(events_data)} événements créés')

        self.stdout.write('🏷️  Création des codes promo…')
        if orgs:
            PromoCode.objects.get_or_create(
                code='SUMMER10',
                defaults={
                    'organizer': orgs[0],
                    'type': 'percent',
                    'value': 10,
                    'max_uses': 500,
                    'used_count': 0,
                    'valid_from': timezone.now() - timedelta(days=1),
                    'valid_until': timezone.now() + timedelta(days=90),
                    'is_active': True,
                }
            )
            PromoCode.objects.get_or_create(
                code='VIP50',
                defaults={
                    'organizer': orgs[0],
                    'type': 'fixed',
                    'value': 50,
                    'max_uses': 100,
                    'used_count': 0,
                    'valid_from': timezone.now() - timedelta(days=1),
                    'valid_until': timezone.now() + timedelta(days=30),
                    'is_active': True,
                }
            )
        self.stdout.write('   ✓ Codes promo: SUMMER10 (−10%), VIP50 (−50 MAD)')

        self.stdout.write('🛒 Création de commandes de démonstration…')
        try:
            buyer = User.objects.get(username='buyer1')
            if created_events and not Order.objects.filter(user=buyer).exists():
                for event in created_events[:3]:
                    tt = event.ticket_types.filter(is_active=True).first()
                    if not tt or tt.price == 0:
                        continue
                    qty = random.randint(1, 3)
                    subtotal = float(tt.price) * qty
                    fees = round(subtotal * 0.03, 2)
                    order = Order.objects.create(
                        user=buyer, event=event,
                        buyer_name=f"{buyer.first_name} {buyer.last_name}",
                        buyer_email=buyer.email,
                        subtotal=subtotal, service_fees=fees, total=subtotal + fees,
                        status='confirmed', confirmed_at=timezone.now(),
                    )
                    OrderItem.objects.create(
                        order=order, ticket_type=tt, quantity=qty, unit_price=tt.price
                    )
                    ticket = Ticket(
                        order=order, ticket_type=tt, quantity=qty,
                        holder_name=order.buyer_name, holder_email=order.buyer_email,
                    )
                    try:
                        ticket.generate_qr()
                    except Exception:
                        pass
                    ticket.save()
            self.stdout.write('   ✓ 3 commandes demo pour buyer1')
        except User.DoesNotExist:
            pass

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('=' * 55))
        self.stdout.write(self.style.SUCCESS('✅ BilletiX — Données de démonstration créées !'))
        self.stdout.write(self.style.SUCCESS('=' * 55))
        self.stdout.write('')
        self.stdout.write('  Comptes disponibles :')
        self.stdout.write('  ┌──────────────┬──────────────┬─────────────────────────┐')
        self.stdout.write('  │ Username     │ Password     │ Accès                   │')
        self.stdout.write('  ├──────────────┼──────────────┼─────────────────────────┤')
        self.stdout.write('  │ admin        │ admin123     │ /admin/ + /dashboard/   │')
        self.stdout.write('  │ africalive   │ org123       │ /organizer/dashboard/   │')
        self.stdout.write('  │ soundwave    │ org123       │ /organizer/dashboard/   │')
        self.stdout.write('  │ casafest     │ org123       │ /organizer/dashboard/   │')
        self.stdout.write('  │ scanner1     │ scan123      │ /scanner/<slug>/        │')
        self.stdout.write('  │ buyer1       │ buyer123     │ /tickets/my-tickets/    │')
        self.stdout.write('  └──────────────┴──────────────┴─────────────────────────┘')
        self.stdout.write('')
        self.stdout.write('  Codes promo actifs :')
        self.stdout.write('  • SUMMER10  → −10% sur tout')
        self.stdout.write('  • VIP50     → −50 MAD fixe')
        self.stdout.write('')
        self.stdout.write('  Lancer le serveur :')
        self.stdout.write('  $ python manage.py runserver')
        self.stdout.write('')
