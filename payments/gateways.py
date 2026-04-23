"""
BilletiX — Multi-Gateway Payment System
========================================
Supports:
  - Mobile Money: Orange Money (Maroc/BF), Moov Money (Burkina Faso), Wave (Sénégal/CI)
  - Virement bancaire (Maroc — CIH, Attijariwafa, Banque Populaire…)
  - PayPal (international)
  - CMI (Centre Monétique Interbancaire — cartes bancaires Maroc)
"""

import hashlib
import hmac
import base64
import secrets
import requests
from decimal import Decimal
from django.conf import settings


# ─────────────────────────────────────────────────────────────────────────────
#  REGISTRY — each gateway self-registers here
# ─────────────────────────────────────────────────────────────────────────────

GATEWAY_REGISTRY = {}


def register_gateway(name):
    def decorator(cls):
        GATEWAY_REGISTRY[name] = cls
        return cls
    return decorator


def get_gateway(name):
    cls = GATEWAY_REGISTRY.get(name)
    if not cls:
        raise ValueError(f"Gateway '{name}' inconnue. Disponibles: {list(GATEWAY_REGISTRY)}")
    return cls()


# ─────────────────────────────────────────────────────────────────────────────
#  BASE GATEWAY
# ─────────────────────────────────────────────────────────────────────────────

class BaseGateway:
    name = ''
    label = ''
    icon = ''
    currencies = []          # ISO codes accepted
    countries = []           # ISO-2 country codes
    min_amount = Decimal('1')
    max_amount = Decimal('999999')

    def is_available_for(self, country_code=None, currency=None):
        if country_code and self.countries and country_code not in self.countries:
            return False
        if currency and self.currencies and currency not in self.currencies:
            return False
        return True

    def initiate(self, order, **kwargs) -> dict:
        """Start a payment. Returns {'status', 'redirect_url'|'ussd_code'|'instructions', ...}"""
        raise NotImplementedError

    def verify(self, payment_reference) -> dict:
        """Check payment status. Returns {'status': paid|pending|failed, ...}"""
        raise NotImplementedError

    def refund(self, payment_reference, amount) -> dict:
        """Initiate a refund."""
        raise NotImplementedError

    def _txn_id(self):
        return secrets.token_hex(8).upper()


# ─────────────────────────────────────────────────────────────────────────────
#  1. CMI — Cartes bancaires Maroc (Visa/MC via Centre Monétique Interbancaire)
# ─────────────────────────────────────────────────────────────────────────────

@register_gateway('cmi')
class CMIGateway(BaseGateway):
    name = 'cmi'
    label = 'Carte bancaire (CMI)'
    icon = '💳'
    currencies = ['MAD']
    countries = ['MA']

    BASE_URL  = getattr(settings, 'CMI_BASE_URL',   'https://payment.cmi.co.ma/fim/est3Dgate')
    MERCHANT  = getattr(settings, 'CMI_MERCHANT_ID', 'TEST_MERCHANT')
    STORE_KEY = getattr(settings, 'CMI_STORE_KEY',   'TEST_STORE_KEY')
    CURRENCY  = '504'  # ISO 4217 — Dirham marocain

    def initiate(self, order, base_url='https://billetix.ma', **kwargs):
        params = {
            'clientid':   self.MERCHANT,
            'amount':     f'{float(order.total):.2f}',
            'currency':   self.CURRENCY,
            'oid':        str(order.reference),
            'okUrl':      f'{base_url}/payments/{order.pk}/callback/cmi/ok/',
            'failUrl':    f'{base_url}/payments/{order.pk}/callback/cmi/fail/',
            'shopurl':    f'{base_url}/',
            'callbackUrl':f'{base_url}/payments/webhook/cmi/',
            'TranType':   'PreAuth',
            'instalment': '',
            'BillToName': order.buyer_name[:30],
            'BillToAddrCity': 'Casablanca',
            'BillToAddrCountry': 'MA',
            'email':      order.buyer_email,
            'storetype':  '3d_pay_hosting',
            'lang':       'fr',
            'encoding':   'UTF-8',
            'rnd':        self._txn_id(),
        }
        params['hash'] = self._sign(params)
        return {
            'status':      'redirect',
            'gateway_url': self.BASE_URL,
            'form_fields': params,
            'method':      'POST',
        }

    def _sign(self, params):
        fields = ['clientid','oid','amount','okUrl','failUrl','TranType',
                  'instalment','rnd','currency','storetype']
        raw = '|'.join(str(params.get(f, '')) for f in fields)
        raw += '|' + self.STORE_KEY
        digest = hmac.new(self.STORE_KEY.encode(), raw.encode(), hashlib.sha512).digest()
        return base64.b64encode(digest).decode()

    def verify_callback(self, post_data):
        received = post_data.get('HASH', '')
        try:
            computed = self._sign(post_data)
            return hmac.compare_digest(received, computed)
        except Exception:
            return False

    def parse_callback(self, post_data):
        code = post_data.get('ProcReturnCode', '')
        errors = {'01':'Erreur bancaire','05':'Refusé','12':'Transaction invalide',
                  '14':'N° carte invalide','51':'Solde insuffisant','54':'Carte expirée'}
        return {
            'success':       code == '00',
            'reference':     post_data.get('oid',''),
            'amount':        Decimal(post_data.get('amount','0')),
            'auth_code':     post_data.get('AuthCode',''),
            'message':       'Paiement accepté' if code == '00' else errors.get(code, f'Erreur {code}'),
        }

    def verify(self, payment_reference):
        return {'status': 'unknown', 'message': 'Requête CMI nécessite un webhook'}

    def refund(self, payment_reference, amount):
        return {'status': 'manual', 'message': 'Remboursement CMI à effectuer via le portail marchands'}


# ─────────────────────────────────────────────────────────────────────────────
#  2. ORANGE MONEY — Maroc & Burkina Faso
# ─────────────────────────────────────────────────────────────────────────────

@register_gateway('orange_money')
class OrangeMoneyGateway(BaseGateway):
    name = 'orange_money'
    label = 'Orange Money'
    icon = '🟠'
    currencies = ['MAD', 'XOF']
    countries = ['MA', 'BF', 'SN', 'CI', 'ML', 'CM', 'GN']

    API_URL    = getattr(settings, 'ORANGE_MONEY_API_URL', 'https://api.orange.com/orange-money-webpay/dev/v1')
    CLIENT_ID  = getattr(settings, 'ORANGE_MONEY_CLIENT_ID', '')
    CLIENT_SECRET = getattr(settings, 'ORANGE_MONEY_CLIENT_SECRET', '')
    MERCHANT_KEY  = getattr(settings, 'ORANGE_MONEY_MERCHANT_KEY', '')

    # USSD codes by country
    USSD = {'MA': '*144#', 'BF': '#144#', 'SN': '*144#', 'CI': '*144#'}

    def _get_token(self):
        """Get OAuth2 access token from Orange API."""
        try:
            resp = requests.post(
                'https://api.orange.com/oauth/v3/token',
                data={
                    'grant_type': 'client_credentials',
                    'client_id': self.CLIENT_ID,
                    'client_secret': self.CLIENT_SECRET,
                },
                timeout=10
            )
            return resp.json().get('access_token', '')
        except Exception:
            return ''

    def initiate(self, order, phone=None, country='MA', **kwargs):
        txn_id = f'BLX-OM-{self._txn_id()}'

        # In production: call Orange Money Web Pay API
        # token = self._get_token()
        # resp = requests.post(f'{self.API_URL}/webpayment', ...)

        ussd = self.USSD.get(country, '*144#')
        instructions = [
            f"Composez {ussd} sur votre téléphone Orange",
            "Sélectionnez « Paiement marchand »",
            f"Entrez le code marchand BilletiX",
            f"Montant : {float(order.total):.0f} {'MAD' if country=='MA' else 'XOF'}",
            f"Code de transaction : {txn_id}",
        ]
        return {
            'status': 'pending',
            'transaction_id': txn_id,
            'method': 'ussd',
            'ussd_code': ussd,
            'instructions': instructions,
            'expires_in': 300,
            'phone': phone or '',
            'message': f'Composez {ussd} pour valider votre paiement',
        }

    def verify(self, payment_reference):
        # In production: poll Orange Money API
        return {'status': 'pending', 'transaction_id': payment_reference}

    def refund(self, payment_reference, amount):
        return {'status': 'pending', 'message': 'Remboursement Orange Money initié'}


# ─────────────────────────────────────────────────────────────────────────────
#  3. MOOV MONEY — Burkina Faso & Afrique de l'Ouest
# ─────────────────────────────────────────────────────────────────────────────

@register_gateway('moov_money')
class MoovMoneyGateway(BaseGateway):
    name = 'moov_money'
    label = 'Moov Money'
    icon = '🔵'
    currencies = ['XOF', 'XAF']
    countries = ['BF', 'BJ', 'TG', 'NE', 'GA', 'CD']

    API_URL = getattr(settings, 'MOOV_MONEY_API_URL', 'https://api.moov-africa.bj/v1')
    API_KEY = getattr(settings, 'MOOV_MONEY_API_KEY', '')

    USSD = {'BF': '#555#', 'BJ': '#777#', 'TG': '#555#'}

    def initiate(self, order, phone=None, country='BF', **kwargs):
        txn_id = f'BLX-MV-{self._txn_id()}'
        ussd = self.USSD.get(country, '#555#')
        return {
            'status': 'pending',
            'transaction_id': txn_id,
            'method': 'ussd',
            'ussd_code': ussd,
            'instructions': [
                f"Composez {ussd} sur votre téléphone Moov",
                "Sélectionnez « Paiements »",
                "Entrez le code marchand BilletiX",
                f"Montant : {float(order.total):.0f} XOF",
                f"Réf : {txn_id}",
            ],
            'expires_in': 300,
            'message': f'Composez {ussd} pour confirmer',
        }

    def verify(self, payment_reference):
        return {'status': 'pending', 'transaction_id': payment_reference}

    def refund(self, payment_reference, amount):
        return {'status': 'pending', 'message': 'Remboursement Moov Money initié'}


# ─────────────────────────────────────────────────────────────────────────────
#  4. WAVE — Sénégal, Côte d'Ivoire, Mali, Ouganda
# ─────────────────────────────────────────────────────────────────────────────

@register_gateway('wave')
class WaveGateway(BaseGateway):
    name = 'wave'
    label = 'Wave'
    icon = '🌊'
    currencies = ['XOF', 'UGX']
    countries = ['SN', 'CI', 'ML', 'BF', 'UG', 'TZ']

    API_URL    = getattr(settings, 'WAVE_API_URL', 'https://api.wave.com/v1')
    API_KEY    = getattr(settings, 'WAVE_API_KEY', '')
    BUSINESS_ID = getattr(settings, 'WAVE_BUSINESS_ID', '')

    def initiate(self, order, currency='XOF', country='SN', **kwargs):
        txn_id = f'BLX-WV-{self._txn_id()}'

        # In production: create Wave checkout session
        # resp = requests.post(f'{self.API_URL}/checkout/sessions', ...)
        # wave_url = resp.json().get('wave_launch_url')

        # Mock checkout URL for dev
        wave_url = f'https://pay.wave.com/m/BilletiX/?amount={float(order.total):.0f}&ref={txn_id}'

        return {
            'status': 'redirect',
            'transaction_id': txn_id,
            'redirect_url': wave_url,
            'method': 'app_redirect',
            'instructions': [
                "Vous allez être redirigé vers Wave",
                "Confirmez le paiement dans l'application Wave",
                "Vous serez automatiquement redirigé après confirmation",
            ],
            'message': 'Redirection vers Wave en cours…',
            'expires_in': 600,
        }

    def verify(self, payment_reference):
        # In production: GET /checkout/sessions/{id}
        return {'status': 'pending', 'transaction_id': payment_reference}

    def refund(self, payment_reference, amount):
        return {'status': 'pending', 'message': 'Remboursement Wave initié'}


# ─────────────────────────────────────────────────────────────────────────────
#  5. PAYPAL — International
# ─────────────────────────────────────────────────────────────────────────────

@register_gateway('paypal')
class PayPalGateway(BaseGateway):
    name = 'paypal'
    label = 'PayPal'
    icon = '🅿️'
    currencies = ['USD', 'EUR', 'GBP', 'MAD']
    countries = []  # Available worldwide

    CLIENT_ID     = getattr(settings, 'PAYPAL_CLIENT_ID', '')
    CLIENT_SECRET = getattr(settings, 'PAYPAL_CLIENT_SECRET', '')
    SANDBOX       = getattr(settings, 'PAYPAL_SANDBOX', True)

    @property
    def base_url(self):
        return 'https://api-m.sandbox.paypal.com' if self.SANDBOX else 'https://api-m.paypal.com'

    def _get_token(self):
        try:
            resp = requests.post(
                f'{self.base_url}/v1/oauth2/token',
                auth=(self.CLIENT_ID, self.CLIENT_SECRET),
                data={'grant_type': 'client_credentials'},
                timeout=10
            )
            return resp.json().get('access_token', '')
        except Exception:
            return ''

    def initiate(self, order, currency='USD', base_url='https://billetix.ma', **kwargs):
        txn_id = f'BLX-PP-{self._txn_id()}'

        # Convert MAD → USD (1 USD ≈ 10 MAD) for PayPal
        amount_usd = float(order.total) / 10.0
        currency_code = currency if currency != 'MAD' else 'USD'

        # In production: create PayPal order
        # token = self._get_token()
        # payload = { "intent": "CAPTURE", "purchase_units": [...] }
        # resp = requests.post(f'{self.base_url}/v2/checkout/orders', ...)
        # approve_url = next(l['href'] for l in resp.json()['links'] if l['rel']=='approve')

        # Mock redirect for dev
        approve_url = (
            f'https://www.{'sandbox.' if self.SANDBOX else ''}paypal.com/checkoutnow'
            f'?token=MOCK_{txn_id}'
        )

        return {
            'status':         'redirect',
            'transaction_id': txn_id,
            'redirect_url':   approve_url,
            'method':         'paypal_redirect',
            'amount_converted': f'{amount_usd:.2f}',
            'currency_used':  currency_code,
            'instructions': [
                "Vous allez être redirigé vers PayPal",
                "Connectez-vous à votre compte PayPal",
                "Confirmez le paiement",
            ],
            'message': 'Redirection vers PayPal…',
        }

    def capture_order(self, paypal_order_id):
        """Capture an approved PayPal order."""
        # In production: POST /v2/checkout/orders/{id}/capture
        return {'status': 'paid', 'transaction_id': paypal_order_id}

    def verify(self, payment_reference):
        return {'status': 'pending', 'transaction_id': payment_reference}

    def refund(self, payment_reference, amount):
        # In production: POST /v2/payments/captures/{id}/refund
        return {'status': 'pending', 'message': 'Remboursement PayPal initié (2-5 jours ouvrables)'}


# ─────────────────────────────────────────────────────────────────────────────
#  6. VIREMENT BANCAIRE — Maroc
# ─────────────────────────────────────────────────────────────────────────────

@register_gateway('bank_transfer')
class BankTransferGateway(BaseGateway):
    name = 'bank_transfer'
    label = 'Virement bancaire'
    icon = '🏦'
    currencies = ['MAD']
    countries = ['MA']

    BANK_DETAILS = {
        'rib':        getattr(settings, 'BANK_RIB', '320 780 0000123456789012'),
        'iban':       getattr(settings, 'BANK_IBAN', 'MA64 3207 8000 0012 3456 7890 12'),
        'swift':      getattr(settings, 'BANK_SWIFT', 'BCMAMAMC'),
        'bank_name':  getattr(settings, 'BANK_NAME', 'Banque Centrale Populaire'),
        'account_name': getattr(settings, 'BANK_ACCOUNT_NAME', 'BilletiX SARL'),
        'agency':     getattr(settings, 'BANK_AGENCY', 'Casablanca Centre'),
    }

    def initiate(self, order, **kwargs):
        ref = f'BLX-VIR-{order.reference}'
        bd = self.BANK_DETAILS
        return {
            'status': 'pending_manual',
            'transaction_id': ref,
            'method': 'bank_transfer',
            'bank_details': bd,
            'reference': ref,
            'amount': float(order.total),
            'currency': 'MAD',
            'instructions': [
                f"Effectuez un virement de {float(order.total):.2f} MAD",
                f"Bénéficiaire : {bd['account_name']}",
                f"Banque : {bd['bank_name']}",
                f"RIB : {bd['rib']}",
                f"IBAN : {bd['iban']}",
                f"SWIFT/BIC : {bd['swift']}",
                f"Référence OBLIGATOIRE : {ref}",
                "Votre commande sera confirmée sous 24-48h après réception",
            ],
            'message': 'Effectuez le virement avec la référence indiquée',
            'confirmation_delay': '24-48 heures ouvrables',
        }

    def verify(self, payment_reference):
        return {'status': 'pending_manual', 'message': 'Virement en attente de confirmation'}

    def refund(self, payment_reference, amount):
        return {'status': 'manual', 'message': 'Remboursement par virement sous 5 jours ouvrables'}


# ─────────────────────────────────────────────────────────────────────────────
#  HELPER: available gateways for a context
# ─────────────────────────────────────────────────────────────────────────────

def get_available_gateways(country_code=None, currency='MAD'):
    """Return list of available payment methods for a given country/currency."""
    result = []
    for name, cls in GATEWAY_REGISTRY.items():
        gw = cls()
        if gw.is_available_for(country_code, currency):
            result.append({
                'name':     gw.name,
                'label':    gw.label,
                'icon':     gw.icon,
                'gateway':  gw,
            })
    return result


PAYMENT_METHOD_GROUPS = {
    'MA': {
        'label': 'Maroc',
        'methods': [
            {'name': 'cmi',           'label': 'Carte bancaire (Visa/MC)',  'icon': '💳', 'desc': 'Visa, Mastercard, CB — paiement sécurisé CMI'},
            {'name': 'orange_money',  'label': 'Orange Money',              'icon': '🟠', 'desc': 'Paiement mobile Orange Maroc'},
            {'name': 'bank_transfer', 'label': 'Virement bancaire',         'icon': '🏦', 'desc': 'Virement CIH, Attijariwafa, BCP…'},
            {'name': 'paypal',        'label': 'PayPal',                    'icon': '🅿️', 'desc': 'Compte PayPal international'},
        ]
    },
    'BF': {
        'label': 'Burkina Faso',
        'methods': [
            {'name': 'orange_money', 'label': 'Orange Money',  'icon': '🟠', 'desc': 'Paiement mobile Orange BF'},
            {'name': 'moov_money',   'label': 'Moov Money',   'icon': '🔵', 'desc': 'Paiement mobile Moov BF'},
            {'name': 'wave',         'label': 'Wave',          'icon': '🌊', 'desc': 'Paiement Wave (app)'},
            {'name': 'paypal',       'label': 'PayPal',        'icon': '🅿️', 'desc': 'Compte PayPal'},
        ]
    },
    'SN': {
        'label': 'Sénégal',
        'methods': [
            {'name': 'wave',        'label': 'Wave',         'icon': '🌊', 'desc': 'Wave — leader au Sénégal'},
            {'name': 'orange_money','label': 'Orange Money', 'icon': '🟠', 'desc': 'Orange Money SN'},
            {'name': 'paypal',      'label': 'PayPal',       'icon': '🅿️', 'desc': 'PayPal international'},
        ]
    },
    'CI': {
        'label': "Côte d'Ivoire",
        'methods': [
            {'name': 'orange_money', 'label': 'Orange Money CI', 'icon': '🟠', 'desc': 'Orange CI'},
            {'name': 'wave',         'label': 'Wave CI',         'icon': '🌊', 'desc': 'Wave Côte d\'Ivoire'},
            {'name': 'moov_money',   'label': 'Moov Money',      'icon': '🔵', 'desc': 'Moov CI'},
            {'name': 'paypal',       'label': 'PayPal',          'icon': '🅿️', 'desc': 'PayPal'},
        ]
    },
    'INTL': {
        'label': 'International',
        'methods': [
            {'name': 'paypal',        'label': 'PayPal',           'icon': '🅿️', 'desc': 'PayPal — 200+ pays'},
            {'name': 'cmi',           'label': 'Carte bancaire',   'icon': '💳', 'desc': 'Visa / Mastercard'},
        ]
    },
}

DEFAULT_METHODS = PAYMENT_METHOD_GROUPS['MA']['methods']
