"""
Export command and views for BilletiX data.
Supports CSV and Excel export for orders, tickets, participants.

Usage:
  python manage.py export_event <event_slug> --format csv
  python manage.py export_event <event_slug> --format excel
"""
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Exporte les données d\'un événement (CSV/Excel)'

    def add_arguments(self, parser):
        parser.add_argument('event_slug', type=str)
        parser.add_argument('--format', choices=['csv', 'excel'], default='csv')
        parser.add_argument('--output', type=str, default='', help='Output file path')
        parser.add_argument('--type', choices=['orders', 'tickets', 'participants'], default='participants')

    def handle(self, *args, **options):
        from events.models import Event
        from tickets.models import Order, Ticket

        try:
            event = Event.objects.get(slug=options['event_slug'])
        except Event.DoesNotExist:
            raise CommandError(f"Événement '{options['event_slug']}' introuvable.")

        export_type = options['type']
        fmt = options['format']
        output = options['output'] or f"{event.slug}_{export_type}.{fmt}"

        self.stdout.write(f"📊 Export {export_type} pour : {event.title}")

        if export_type == 'participants':
            data = self._get_participants(event)
            headers = ['Prénom', 'Nom', 'Email', 'Téléphone', 'Type billet', 'Quantité', 'Référence', 'Date achat', 'Statut']
        elif export_type == 'orders':
            data = self._get_orders(event)
            headers = ['Référence', 'Acheteur', 'Email', 'Téléphone', 'Sous-total', 'Frais', 'Réduction', 'Total', 'Code promo', 'Date', 'Statut']
        else:
            data = self._get_tickets(event)
            headers = ['ID billet', 'Titulaire', 'Email', 'Type', 'Quantité', 'Statut QR', 'Scanné le', 'Commande']

        if fmt == 'csv':
            self._export_csv(output, headers, data)
        else:
            self._export_excel(output, headers, data, event.title)

        self.stdout.write(self.style.SUCCESS(f'✓ Export créé : {output} ({len(data)} lignes)'))

    def _get_participants(self, event):
        from tickets.models import Ticket
        rows = []
        for t in Ticket.objects.filter(ticket_type__event=event).select_related('ticket_type', 'order'):
            name_parts = t.holder_name.split(' ', 1)
            rows.append([
                name_parts[0] if name_parts else '',
                name_parts[1] if len(name_parts) > 1 else '',
                t.holder_email,
                t.order.buyer_phone,
                t.ticket_type.name,
                t.quantity,
                t.order.reference,
                t.order.created_at.strftime('%d/%m/%Y %H:%M'),
                t.get_status_display(),
            ])
        return rows

    def _get_orders(self, event):
        from tickets.models import Order
        rows = []
        for o in Order.objects.filter(event=event).order_by('-created_at'):
            rows.append([
                o.reference, o.buyer_name, o.buyer_email, o.buyer_phone,
                float(o.subtotal), float(o.service_fees), float(o.discount), float(o.total),
                o.promo_code or '—',
                o.created_at.strftime('%d/%m/%Y %H:%M'),
                o.get_status_display(),
            ])
        return rows

    def _get_tickets(self, event):
        from tickets.models import Ticket
        rows = []
        for t in Ticket.objects.filter(ticket_type__event=event).select_related('ticket_type', 'order', 'scanned_by'):
            rows.append([
                str(t.id)[:8] + '…',
                t.holder_name, t.holder_email,
                t.ticket_type.name, t.quantity,
                t.get_status_display(),
                t.scanned_at.strftime('%H:%M') if t.scanned_at else '—',
                t.order.reference,
            ])
        return rows

    def _export_csv(self, filename, headers, rows):
        import csv
        with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)

    def _export_excel(self, filename, headers, rows, title):
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils import get_column_letter

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = title[:31]

            # Theme colors
            dark_fill = PatternFill(start_color='050508', end_color='050508', fill_type='solid')
            accent_fill = PatternFill(start_color='7C6AFF', end_color='7C6AFF', fill_type='solid')
            alt_fill = PatternFill(start_color='0F0F1A', end_color='0F0F1A', fill_type='solid')

            # Title row
            ws.merge_cells(f'A1:{get_column_letter(len(headers))}1')
            title_cell = ws['A1']
            title_cell.value = f'BilletiX — {title}'
            title_cell.font = Font(name='Calibri', bold=True, size=14, color='C8F23E')
            title_cell.fill = dark_fill
            title_cell.alignment = Alignment(horizontal='center', vertical='center')
            ws.row_dimensions[1].height = 32

            # Header row
            for col_idx, header in enumerate(headers, 1):
                cell = ws.cell(row=2, column=col_idx, value=header)
                cell.font = Font(name='Calibri', bold=True, color='FFFFFF', size=10)
                cell.fill = accent_fill
                cell.alignment = Alignment(horizontal='center', vertical='center')
            ws.row_dimensions[2].height = 20

            # Data rows
            for row_idx, row in enumerate(rows, 3):
                fill = alt_fill if row_idx % 2 == 0 else dark_fill
                for col_idx, value in enumerate(row, 1):
                    cell = ws.cell(row=row_idx, column=col_idx, value=value)
                    cell.fill = fill
                    cell.font = Font(name='Calibri', color='F0EFEC', size=10)
                    cell.alignment = Alignment(vertical='center')
                ws.row_dimensions[row_idx].height = 18

            # Auto-fit column widths
            for col_idx, header in enumerate(headers, 1):
                col_letter = get_column_letter(col_idx)
                max_len = max(
                    len(str(header)),
                    max((len(str(row[col_idx-1])) for row in rows), default=0)
                )
                ws.column_dimensions[col_letter].width = min(max_len + 4, 40)

            # Freeze header rows
            ws.freeze_panes = 'A3'

            wb.save(filename)

        except ImportError:
            # Fallback to CSV if openpyxl not available
            self.stdout.write(self.style.WARNING('openpyxl non disponible, export CSV à la place.'))
            self._export_csv(filename.replace('.excel', '.csv'), headers, rows)
