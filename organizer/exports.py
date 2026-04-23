"""
Export views for BilletiX — CSV and Excel downloads
accessible from the organizer dashboard and admin.
"""
import csv
import io
from datetime import datetime
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from events.models import Event, OrganizerProfile
from tickets.models import Order, Ticket


def organizer_required(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        try:
            request.organizer = request.user.organizer_profile
        except OrganizerProfile.DoesNotExist:
            return JsonResponse({'error': 'Organisateur requis'}, status=403)
        return view_func(request, *args, **kwargs)
    return wrapper


def admin_required(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not (request.user.role == 'admin' or request.user.is_superuser):
            return JsonResponse({'error': 'Admin requis'}, status=403)
        return view_func(request, *args, **kwargs)
    return wrapper


# ─── CSV Helpers ──────────────────────────────────────────────

def _csv_response(filename):
    """Create a CSV HttpResponse with proper headers."""
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


def _excel_response(filename):
    """Create an Excel HttpResponse."""
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


# ─── Export: Participants ──────────────────────────────────────

@organizer_required
def export_participants(request, event_pk):
    """Export all participants for an event as CSV."""
    event = get_object_or_404(Event, pk=event_pk, organizer=request.organizer)
    fmt = request.GET.get('format', 'csv')
    filename_base = f"participants_{event.slug}_{datetime.now().strftime('%Y%m%d')}"

    tickets = Ticket.objects.filter(
        ticket_type__event=event
    ).select_related('ticket_type', 'order').order_by('created_at')

    headers = ['Prénom', 'Nom', 'Email', 'Téléphone', 'Type de billet', 'Quantité',
               'Prix unitaire', 'Référence commande', 'Date achat', 'Statut', 'Scanné le']

    rows = []
    for t in tickets:
        name_parts = t.holder_name.split(' ', 1)
        rows.append([
            name_parts[0] if name_parts else '',
            name_parts[1] if len(name_parts) > 1 else '',
            t.holder_email,
            t.order.buyer_phone,
            t.ticket_type.name,
            t.quantity,
            float(t.ticket_type.price),
            t.order.reference,
            t.order.created_at.strftime('%d/%m/%Y %H:%M'),
            t.get_status_display(),
            t.scanned_at.strftime('%d/%m %H:%M') if t.scanned_at else '',
        ])

    if fmt == 'excel':
        return _export_excel(f"{filename_base}.xlsx", headers, rows,
                             f"Participants — {event.title}")

    response = _csv_response(f"{filename_base}.csv")
    writer = csv.writer(response)
    writer.writerow(headers)
    writer.writerows(rows)
    return response


# ─── Export: Orders ───────────────────────────────────────────

@organizer_required
def export_orders(request, event_pk):
    """Export all orders for an event as CSV."""
    event = get_object_or_404(Event, pk=event_pk, organizer=request.organizer)
    fmt = request.GET.get('format', 'csv')
    filename_base = f"commandes_{event.slug}_{datetime.now().strftime('%Y%m%d')}"

    orders = Order.objects.filter(event=event).order_by('-created_at')

    headers = ['Référence', 'Acheteur', 'Email', 'Téléphone',
               'Sous-total (MAD)', 'Frais service (MAD)', 'Réduction (MAD)', 'Total (MAD)',
               'Code promo', 'Date', 'Heure', 'Statut']

    rows = []
    for o in orders:
        rows.append([
            o.reference, o.buyer_name, o.buyer_email, o.buyer_phone,
            float(o.subtotal), float(o.service_fees), float(o.discount), float(o.total),
            o.promo_code or '',
            o.created_at.strftime('%d/%m/%Y'),
            o.created_at.strftime('%H:%M'),
            o.get_status_display(),
        ])

    if fmt == 'excel':
        return _export_excel(f"{filename_base}.xlsx", headers, rows,
                             f"Commandes — {event.title}")

    response = _csv_response(f"{filename_base}.csv")
    writer = csv.writer(response)
    writer.writerow(headers)
    writer.writerows(rows)
    return response


# ─── Export: Scan Logs ────────────────────────────────────────

@organizer_required
def export_scan_logs(request, event_pk):
    """Export scan history for an event."""
    event = get_object_or_404(Event, pk=event_pk, organizer=request.organizer)
    from scanner.models import ScanLog
    logs = ScanLog.objects.filter(event=event).select_related('scanned_by').order_by('-scanned_at')

    filename = f"scans_{event.slug}_{datetime.now().strftime('%Y%m%d')}.csv"
    response = _csv_response(filename)
    writer = csv.writer(response)
    writer.writerow(['ID Billet', 'Résultat', 'Porte', 'Agent', 'Scanné le', 'Heure'])
    for log in logs:
        writer.writerow([
            log.ticket_id[:16] + '…' if len(log.ticket_id) > 16 else log.ticket_id,
            log.get_result_display(),
            log.gate,
            log.scanned_by.get_full_name() if log.scanned_by else '—',
            log.scanned_at.strftime('%d/%m/%Y'),
            log.scanned_at.strftime('%H:%M:%S'),
        ])
    return response


# ─── Admin Exports ────────────────────────────────────────────

@admin_required
def export_all_orders(request):
    """Admin: export all platform orders."""
    from django.db.models import Q
    date_from = request.GET.get('from', '')
    date_to = request.GET.get('to', '')

    orders = Order.objects.select_related('event', 'event__organizer', 'user').order_by('-created_at')
    if date_from:
        orders = orders.filter(created_at__date__gte=date_from)
    if date_to:
        orders = orders.filter(created_at__date__lte=date_to)

    filename = f"all_orders_{datetime.now().strftime('%Y%m%d')}.csv"
    response = _csv_response(filename)
    writer = csv.writer(response)
    writer.writerow(['Référence', 'Acheteur', 'Email', 'Événement', 'Organisateur',
                     'Sous-total', 'Frais', 'Total', 'Date', 'Statut'])
    for o in orders:
        writer.writerow([
            o.reference, o.buyer_name, o.buyer_email,
            o.event.title, o.event.organizer.company_name,
            float(o.subtotal), float(o.service_fees), float(o.total),
            o.created_at.strftime('%d/%m/%Y %H:%M'),
            o.get_status_display(),
        ])
    return response


@admin_required
def export_users(request):
    """Admin: export user list."""
    from accounts.models import User
    users = User.objects.order_by('-date_joined')
    filename = f"users_{datetime.now().strftime('%Y%m%d')}.csv"
    response = _csv_response(filename)
    writer = csv.writer(response)
    writer.writerow(['Username', 'Prénom', 'Nom', 'Email', 'Téléphone', 'Rôle', 'Inscription', 'Actif'])
    for u in users:
        writer.writerow([
            u.username, u.first_name, u.last_name, u.email, u.phone,
            u.get_role_display(), u.date_joined.strftime('%d/%m/%Y'), 'Oui' if u.is_active else 'Non',
        ])
    return response


# ─── Excel Helper ─────────────────────────────────────────────

def _export_excel(filename, headers, rows, sheet_title):
    """Generate an Excel file and return as HttpResponse."""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = sheet_title[:31]

        header_fill = PatternFill(start_color='7C6AFF', end_color='7C6AFF', fill_type='solid')
        alt_fill = PatternFill(start_color='F8F8FF', end_color='F8F8FF', fill_type='solid')

        # Headers
        for col, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=h)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center')

        # Rows
        for row_idx, row in enumerate(rows, 2):
            fill = alt_fill if row_idx % 2 == 0 else None
            for col_idx, val in enumerate(row, 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=val)
                if fill:
                    cell.fill = fill

        # Auto-width
        from openpyxl.utils import get_column_letter
        for col_idx, header in enumerate(headers, 1):
            col_letter = get_column_letter(col_idx)
            max_len = max(len(str(header)), max((len(str(r[col_idx-1])) for r in rows), default=0))
            ws.column_dimensions[col_letter].width = min(max_len + 4, 45)

        ws.freeze_panes = 'A2'

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        response = _excel_response(filename)
        response.write(output.getvalue())
        return response

    except ImportError:
        # Fallback CSV
        csv_filename = filename.replace('.xlsx', '.csv')
        response = _csv_response(csv_filename)
        writer = csv.writer(response)
        writer.writerow(headers)
        writer.writerows(rows)
        return response
