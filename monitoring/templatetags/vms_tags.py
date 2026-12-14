from django import template

from monitoring.services import fmt_co2

register = template.Library()
register.filter("co2", fmt_co2)
