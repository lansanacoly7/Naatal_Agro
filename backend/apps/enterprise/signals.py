"""Supprimer un salaire ou un entretien supprime sa dépense : la comptabilité reste juste, y compris en cascade."""
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import MaintenanceRecord, PayrollPayment, Purchase


@receiver(post_delete, sender=PayrollPayment)
@receiver(post_delete, sender=MaintenanceRecord)
@receiver(post_delete, sender=Purchase)
def delete_linked_expense(sender, instance, **kwargs):
    from apps.finances.models import Transaction
    if instance.transaction_id:
        Transaction.objects.filter(pk=instance.transaction_id).delete()


@receiver(post_delete, sender=Purchase)
def remove_purchased_stock(sender, instance, **kwargs):
    """Un achat supprimé ressort du stock (sans jamais passer sous zéro)."""
    from apps.inventory.models import StockItem
    from apps.inventory.services import change_stock

    item = StockItem.objects.filter(pk=instance.item_id).first() if instance.item_id else None
    if item:
        change_stock(item, item.quantity - instance.quantity, reason='correction', note='Achat supprimé')
