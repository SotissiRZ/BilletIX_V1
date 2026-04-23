from django import forms
from django.forms import inlineformset_factory
from events.models import Event, TicketType, OrganizerProfile

class OrganizerProfileForm(forms.ModelForm):
    class Meta:
        model = OrganizerProfile
        fields = ('company_name','description','logo','website','phone')

class EventForm(forms.ModelForm):
    class Meta:
        model = Event
        fields = ('title','category','description','cover_image','venue_name','venue_address','city','start_datetime','end_datetime','total_capacity','min_age','format')
        widgets = {
            'start_datetime': forms.DateTimeInput(attrs={'type':'datetime-local'}),
            'end_datetime': forms.DateTimeInput(attrs={'type':'datetime-local'}),
        }

class TicketTypeForm(forms.ModelForm):
    class Meta:
        model = TicketType
        fields = ('name','type','description','price','quantity','max_per_order','is_active')

TicketTypeFormSet = inlineformset_factory(Event, TicketType, form=TicketTypeForm, extra=2, can_delete=True)
