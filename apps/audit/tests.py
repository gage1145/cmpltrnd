import pytest

from apps.audit.exceptions import ImmutableRecordError, SignatureError
from apps.audit.models import ESignature, SignatureMeaning
from conftest import PASSWORD

pytestmark = pytest.mark.django_db


def test_sign_records_signer_and_target(author, product):
    sig = ESignature.sign(author, PASSWORD, product, SignatureMeaning.REVIEWED, reason='ok')
    assert sig.signer_name == 'Ada Author'
    assert sig.content_object == product
    assert list(ESignature.for_object(product)) == [sig]


def test_wrong_password_is_rejected(author, product):
    with pytest.raises(SignatureError):
        ESignature.sign(author, 'wrong', product, SignatureMeaning.REVIEWED)
    assert not ESignature.objects.exists()


def test_inactive_user_cannot_sign(author, product):
    author.is_active = False
    author.save()
    with pytest.raises(SignatureError):
        ESignature.sign(author, PASSWORD, product, SignatureMeaning.REVIEWED)


def test_signatures_are_immutable(author, product):
    sig = ESignature.sign(author, PASSWORD, product, SignatureMeaning.REVIEWED)
    sig.reason = 'changed'
    with pytest.raises(ImmutableRecordError):
        sig.save()
    with pytest.raises(ImmutableRecordError):
        sig.delete()
