from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    # Main gateway selection page
    path('<uuid:order_id>/',                       views.payment_gateway,       name='gateway'),
    path('<uuid:order_id>/pay/<str:method>/',      views.initiate_payment,      name='initiate'),
    path('<uuid:order_id>/status/',                views.check_payment_status,  name='status'),
    # Card (dev/simple)
    path('<uuid:order_id>/card/',                  views.process_card,          name='process_card'),
    # CMI callbacks
    path('<uuid:order_id>/callback/cmi/ok/',       views.cmi_callback_ok,       name='cmi_ok'),
    path('<uuid:order_id>/callback/cmi/fail/',     views.cmi_callback_fail,     name='cmi_fail'),
    # PayPal callbacks
    path('<uuid:order_id>/paypal/return/',         views.paypal_return,         name='paypal_return'),
    path('<uuid:order_id>/paypal/cancel/',         views.paypal_cancel,         name='paypal_cancel'),
    # Manual confirmation (admin/webhook)
    path('<uuid:order_id>/confirm/',               views.confirm_mobile_payment, name='confirm'),
    # Refund
    path('<uuid:order_id>/refund/',                views.refund_order,          name='refund'),
    # Webhooks (one URL per provider)
    path('webhook/<str:provider>/',                views.webhook,               name='webhook'),
    path('webhook/',                               views.webhook,               name='webhook_generic'),
]
