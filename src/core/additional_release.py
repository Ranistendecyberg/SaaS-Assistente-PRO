"""Textos de apresentação; preços e autorizações são calculados pelo servidor."""
from decimal import Decimal, InvalidOperation


def money(value):
    amount = Decimal(str(value))
    if not amount.is_finite() or amount < 0:
        raise ValueError('Valor inválido')
    return f'R$ {amount:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def invoice_proration_text(invoice):
    try:
        amount = Decimal(str(invoice.get('proration_amount') or 0))
        if not amount.is_finite() or amount <= 0:
            return ''
        items = invoice.get('proration_items') or []
        days = sum(int(row['days']) for row in items)
        return f'\nProporcional de adicionais: {money(amount)} ({days} dias somados; base de 30 dias).'
    except (InvalidOperation, ValueError, TypeError, KeyError):
        return ''


def release_quote_text(quote):
    from datetime import datetime
    expiry = datetime.fromisoformat(quote['expires_at'].replace('Z', '+00:00')).astimezone()
    days = int(quote['days'])
    if days < 1:
        raise ValueError('Prazo inválido')
    value = money(quote['amount'])
    price = money(quote['monthly_price'])
    return (f'Liberação até {expiry:%d/%m/%Y %H:%M}.\n'
            f'{days} dias iniciados · mensalidade do adicional: {price}.\n'
            + (f'Próxima renovação: {price} ÷ 30 × {days} = {value} de proporcional.'
               if quote['charge_prorated'] else 'Sem cobrança proporcional nesta liberação.'))
