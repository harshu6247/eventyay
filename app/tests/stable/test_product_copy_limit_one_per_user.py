from decimal import Decimal

import pytest
from bs4 import BeautifulSoup
from django.test import override_settings
from django.urls import reverse
from django_scopes import scope

from eventyay.base.models import Product, ProductMetaProperty, ProductMetaValue


@pytest.mark.django_db
@override_settings(
    SITE_URL='https://testserver',
    SITE_NETLOC='testserver',
    COMPRESS_ENABLED=False,
    COMPRESS_OFFLINE=False,
)
def test_product_copy_preserves_limit_one_per_user_and_meta_values(organizer_client, event):
    with scope(organizer=event.organizer, event=event):
        source = Product.objects.create(
            event=event,
            name='Gold Ticket',
            default_price=Decimal('100.00'),
            max_per_order=1,
        )
        limit_prop = ProductMetaProperty.objects.create(event=event, name='limit_one_per_user', default='')
        custom_prop = ProductMetaProperty.objects.create(event=event, name='tier', default='')
        ProductMetaValue.objects.create(product=source, property=limit_prop, value='1')
        ProductMetaValue.objects.create(product=source, property=custom_prop, value='gold')

    event_kwargs = {'organizer': event.organizer.slug, 'event': event.slug}
    add_url = reverse('control:event.products.add', kwargs=event_kwargs)
    response = organizer_client.post(
        f'{add_url}?copy_from={source.pk}',
        {
            'name_0': 'Gold Ticket Copy',
            'copy_from': str(source.pk),
            'admission': 'on',
            'default_price': '100.00',
            'quota_option': 'none',
        },
    )
    assert response.status_code == 302

    with scope(organizer=event.organizer, event=event):
        copied = event.products.exclude(pk=source.pk).get()
        assert copied.max_per_order == 1
        meta_by_name = dict(copied.meta_values.values_list('property__name', 'value'))
        assert meta_by_name == {'limit_one_per_user': '1', 'tier': 'gold'}

    edit_url = reverse('control:event.product', kwargs={**event_kwargs, 'product': copied.pk})
    edit_response = organizer_client.get(edit_url)
    assert edit_response.status_code == 200
    page = BeautifulSoup(edit_response.content, 'html.parser')
    checkbox = page.select_one('input[name="limit_one_per_user"]')
    assert checkbox is not None
    assert checkbox.has_attr('checked')


@pytest.mark.django_db
@override_settings(
    SITE_URL='https://testserver',
    SITE_NETLOC='testserver',
    COMPRESS_ENABLED=False,
    COMPRESS_OFFLINE=False,
)
def test_product_copy_without_limit_one_per_user_keeps_it_disabled(organizer_client, event):
    with scope(organizer=event.organizer, event=event):
        source = Product.objects.create(
            event=event,
            name='Regular Ticket',
            default_price=Decimal('25.00'),
        )

    event_kwargs = {'organizer': event.organizer.slug, 'event': event.slug}
    add_url = reverse('control:event.products.add', kwargs=event_kwargs)
    response = organizer_client.post(
        f'{add_url}?copy_from={source.pk}',
        {
            'name_0': 'Regular Ticket Copy',
            'copy_from': str(source.pk),
            'admission': 'on',
            'default_price': '25.00',
            'quota_option': 'none',
        },
    )
    assert response.status_code == 302

    with scope(organizer=event.organizer, event=event):
        copied = event.products.exclude(pk=source.pk).get()
        assert not copied.meta_values.filter(property__name='limit_one_per_user').exists()

    edit_url = reverse('control:event.product', kwargs={**event_kwargs, 'product': copied.pk})
    edit_response = organizer_client.get(edit_url)
    assert edit_response.status_code == 200
    page = BeautifulSoup(edit_response.content, 'html.parser')
    checkbox = page.select_one('input[name="limit_one_per_user"]')
    assert checkbox is not None
    assert not checkbox.has_attr('checked')
