"""Supprimer un salaire ou un entretien supprime sa dépense : la comptabilité reste juste, y compris en cascade."""
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import MaintenanceRecord, PayrollPayment


@receiver(post_delete, sender=PayrollPayment)
@receiver(post_delete, sender=MaintenanceRecord)
def delete_linked_expense(sender, instance, **kwargs):
    from apps.finances.models import Transaction
    if instance.transaction_id:
        Transaction.objects.filter(pk=instance.transaction_id).delete()
